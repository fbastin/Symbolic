"""Reference answers: catch every change in what the engine answers.

    python3 tools/golden.py check              # compare with tests/golden.json; exit status 1 on any change
    python3 tools/golden.py update             # record the current answers (after checking the changes are wanted)
    python3 tools/golden.py add fr 'query' ... # add queries to the reference set
    python3 tools/golden.py check --readme     # also the checks of tools/check_readme.py, on the same answers


The reference set holds the queries of tests/golden.json, plus every example of the web interface
(static/i18n.js) and of the READMEs: a new example without a reference answer fails the check. Each answer
is kept as a digest: the error, or the title of each panel and the text of its first items, with long
decimals rounded to 8 significant digits. Answers that depend on today's date are only checked for errors.
A panel cut short by the time limit, on either side, is left out of the comparison.
"""

import json
import multiprocessing
import os
import pathlib
import re
import sys
import time
import warnings

ROOT = pathlib.Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "tests" / "golden.json"
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]
TIMEOUT = 60                    # seconds per query; the engine stops itself well before
_LONG = re.compile(r"-?\d+\.\d{8,}(?:e[+-]?\d+)?")


def examples():
    """(lang, query) of the interface and README examples."""
    from check_readme import SECTIONS
    from check_readme import examples as readme_examples
    from test_i18n import examples as ui_examples
    found = [(lang, q) for lang in ("fr", "en") for q in ui_examples(lang)]
    found += [e for name in SECTIONS for e in readme_examples(ROOT / name)]
    return list(dict.fromkeys(found))


def digest(out):
    def text(it):
        s = it.get("text") or it.get("plain") or it.get("latex") or ""
        return _LONG.sub(lambda m: f"{float(m.group(0)):.8g}", s)[:160]
    if out.get("volatile"):
        return {"error": out.get("error"), "volatile": True}
    d = {"error": out.get("error"), "pods": [[p["title"], [text(it) for it in p.get("items", [])[:4]]] for p in out.get("pods", [])]}
    if out.get("timed_out"):
        d["timed_out"] = sorted(out["timed_out"])
    return d


def _run(lang, q, conn, readme=False):
    warnings.simplefilter("ignore")
    try:
        from symbolic.engine import answer
        out = answer(q, lang)
    except Exception as e:              # noqa: BLE001 - recorded as the answer
        conn.send(({"error": f"exception {type(e).__name__}", "pods": []}, [f"{q!r}: exception {e!r}"]))
        return
    if readme:
        from check_readme import problems
        conn.send((digest(out), problems(lang, q, out)))
    else:
        conn.send((digest(out), []))


def compute(queries, readme=(), problems=None):
    """{"lang|query": digest}, each query in its own forked process (a crash or a hang stays there). For the queries
    in ``readme``, the problems found by tools/check_readme.py go to ``problems`` ({(lang, query): [lines]})."""
    from symbolic import engine         # noqa: F401 - imported once, before forking
    ctx = multiprocessing.get_context("fork")
    out, running, todo = {}, [], list(queries)
    width = min(8, os.cpu_count() or 1)
    while todo or running:
        while todo and len(running) < width:
            lang, q = todo.pop(0)
            a, b = ctx.Pipe(False)
            p = ctx.Process(target=_run, args=(lang, q, b, (lang, q) in readme))
            p.start()
            b.close()
            running.append(((lang, q), p, a, time.monotonic()))
        time.sleep(0.02)
        still = []
        for lq, p, a, t0 in running:
            key, failed = f"{lq[0]}|{lq[1]}", None
            if a.poll():
                try:
                    out[key], found = a.recv()
                    if found and problems is not None:
                        problems[lq] = found
                except EOFError:
                    failed = "crash"
            elif not p.is_alive():
                failed = "crash"
            elif time.monotonic() - t0 > TIMEOUT:
                p.kill()
                failed = "timeout"
            else:
                still.append((lq, p, a, t0))
                continue
            if failed:
                out[key] = {"error": failed, "pods": []}
                if lq in readme and problems is not None:
                    problems[lq] = [f"{lq[1]!r}: {failed}"]
            p.join(1)
            if p.is_alive():
                p.kill()
        running = still
    return out


def _comparable(d, cut):
    return [pod for pod in d.get("pods", []) if pod[0] not in cut]


def differences(old, new):
    """Lines describing what changed from ``old`` to ``new`` (digests by key)."""
    lines = []
    for key in sorted(old.keys() & new.keys()):
        a, b = old[key], new[key]
        if a.get("volatile") or b.get("volatile"):
            if bool(a.get("error")) != bool(b.get("error")):
                lines.append(f"{key}\n    before: {a.get('error')}\n    after:  {b.get('error')}")
            continue
        cut = set(a.get("timed_out", [])) | set(b.get("timed_out", []))
        if a.get("error") == b.get("error") and _comparable(a, cut) == _comparable(b, cut):
            continue
        if a.get("error") or b.get("error"):
            lines.append(f"{key}\n    before: {a.get('error') or 'answered'}\n    after:  {b.get('error') or 'answered'}")
            continue
        pa, pb = _comparable(a, cut), _comparable(b, cut)
        i = next(k for k in range(max(len(pa), len(pb))) if k >= len(pa) or k >= len(pb) or pa[k] != pb[k])
        show = lambda pods: json.dumps(pods[i], ensure_ascii=False)[:300] if i < len(pods) else "(no panel)"
        lines.append(f"{key}\n    before: {show(pa)}\n    after:  {show(pb)}")
    return lines


def load():
    return json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}


def save(data):
    """One query per line, sorted: a change shows as a one-line diff."""
    body = ",\n".join(f"{json.dumps(k, ensure_ascii=False)}: {json.dumps(data[k], ensure_ascii=False)}" for k in sorted(data))
    GOLDEN.write_text("{\n" + body + "\n}\n")


def main(argv):
    command = argv[0] if argv else "check"
    golden = load()
    if command == "add":
        if len(argv) < 3 or argv[1] not in ("fr", "en"):
            sys.exit("usage: golden.py add fr|en 'query' ...")
        new = compute([(argv[1], q) for q in argv[2:]])
        for key, d in new.items():
            print(("✗ " if d.get("error") else "✓ ") + key + (f": {d['error']}" if d.get("error") else ""))
        save({**golden, **new})
        return 0
    with_readme = "--readme" in argv[1:]
    if command not in ("check", "update") or any(a != "--readme" for a in argv[1:]):
        sys.exit(__doc__)
    keys = [tuple(k.split("|", 1)) for k in golden]
    queries = list(dict.fromkeys(keys + examples()))
    readme, problems = [], {}
    if with_readme:
        from check_readme import SECTIONS
        from check_readme import examples as readme_examples
        readme = [e for name in SECTIONS for e in readme_examples(ROOT / name)]
    t0 = time.monotonic()
    current = compute(queries, set(readme), problems)
    changed = differences(golden, current)
    missing = [k for k in current if k not in golden]
    for line in changed:
        print("≠", line)
    for key in missing:
        print("+", key, "(no reference answer)")
    print(f"{len(current)} queries in {time.monotonic() - t0:.0f} s: {len(changed)} changed, {len(missing)} without reference")
    bad_readme = 0
    if with_readme:
        from check_readme import report
        print(f"README examples: {len(readme)}")
        bad_readme = report(readme, [problems.get(e, []) for e in readme])
    if command == "update":
        save(current)
        print(f"{GOLDEN.relative_to(ROOT)} updated")
        return 0
    if changed or missing:
        print("If these changes are wanted: python3 tools/golden.py update")
        return 1
    return bad_readme


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
