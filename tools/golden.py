"""Reference answers: catch every change in what the engine answers.

    python3 tools/golden.py check              # compare with tests/golden.json; exit status 1 on any change
    python3 tools/golden.py update             # record the current answers (after checking the changes are wanted)
    python3 tools/golden.py add fr 'query' ... # add queries to the reference set
    python3 tools/golden.py check --readme     # also the checks of tools/check_readme.py, on the same answers
    python3 tools/golden.py check --shift-days 200   # as if today were 200 days (and 7 h 13 min) later
    python3 tools/golden.py check --shard 1/2  # one query in two (the second half): CI jobs share the work


The reference set holds the queries of tests/golden.json, plus every example of the web interface
(static/i18n.js) and of the READMEs: a new example without a reference answer fails the check. Each answer
is kept as a digest: the error, or the title of each panel and the text of its first items, with long
decimals rounded to 8 significant digits. Answers that depend on today's date are only checked for errors.
--shift-days moves the engine's clock: an answer that then changes without being marked as depending on today
(res.volatile) would also go stale in the server's cache.
A panel cut short by the time limit, on either side, is left out of the comparison.
"""

import json
import multiprocessing
import multiprocessing.connection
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


def _answer_one(lang, q, readme):
    """(digest, problems) for one query."""
    try:
        from symbolic.engine import answer
        out = answer(q, lang)
    except Exception as e:              # noqa: BLE001 - recorded as the answer
        return {"error": f"exception {type(e).__name__}", "pods": []}, [f"{q!r}: exception {e!r}"]
    if readme:
        from check_readme import problems
        return digest(out), problems(lang, q, out)
    return digest(out), []


def _worker(conn):
    """Answer the queries sent on ``conn`` one after the other, in the same process: SymPy's caches stay warm (a fresh
    process per query took twice as long)."""
    warnings.simplefilter("ignore")
    while True:
        try:
            task = conn.recv()
        except EOFError:
            return
        if task is None:
            return
        conn.send(_answer_one(*task))


SHIFT_HOURS = 7.22               # with --shift-days: the clock moves this much more, so the time of day changes too


def shift_clock(days):
    """Make datetime.date.today() and datetime.datetime.now() answer ``days`` days (and SHIFT_HOURS hours) later. The
    handlers import the datetime module and look these up when called: patching the module is enough."""
    import datetime
    real_date, real_datetime = datetime.date, datetime.datetime
    delta = datetime.timedelta(days=days, hours=SHIFT_HOURS)

    class ShiftedDateTime(real_datetime):
        @classmethod
        def now(cls, tz=None):
            t = real_datetime.now(datetime.timezone.utc) + delta
            t = t.astimezone(tz) if tz is not None else t.astimezone().replace(tzinfo=None)
            return cls(t.year, t.month, t.day, t.hour, t.minute, t.second, t.microsecond, t.tzinfo)

        @classmethod
        def today(cls):
            return cls.now()

        @classmethod
        def utcnow(cls):
            return cls.now(datetime.timezone.utc).replace(tzinfo=None)

    class ShiftedDate(real_date):
        @classmethod
        def today(cls):
            t = ShiftedDateTime.now()
            return cls(t.year, t.month, t.day)

    datetime.date, datetime.datetime = ShiftedDate, ShiftedDateTime


RECYCLE = 150                   # queries per worker before a fresh one (bounds memory and any state a query leaves)


def compute(queries, readme=(), problems=None):
    """{"lang|query": digest}, answered by ``width`` worker processes forked once the engine is imported. A worker that
    crashes, or takes more than TIMEOUT seconds on a query, is killed and replaced; the query is recorded as a crash or a
    timeout. For the queries in ``readme``, the problems found by tools/check_readme.py go to ``problems``
    ({(lang, query): [lines]})."""
    from symbolic import engine         # noqa: F401 - imported once, before forking
    ctx = multiprocessing.get_context("fork")
    width = min(8, os.cpu_count() or 1)
    out, todo = {}, list(queries)

    def spawn():
        a, b = ctx.Pipe()
        p = ctx.Process(target=_worker, args=(b,), daemon=True)
        p.start()
        b.close()
        return {"p": p, "conn": a, "task": None, "t0": 0.0, "done": 0}

    def retire(w):
        try:
            w["conn"].send(None)
        except (BrokenPipeError, OSError):
            pass
        w["conn"].close()
        w["p"].join(2)
        if w["p"].is_alive():
            w["p"].kill()
            w["p"].join()

    def record(lq, digest_, found):
        out[f"{lq[0]}|{lq[1]}"] = digest_
        if found and problems is not None:
            problems[lq] = found

    workers = [spawn() for _ in range(min(width, len(todo)) or 1)]
    while todo or any(w["task"] for w in workers):
        for k, w in enumerate(workers):
            if w["task"] is None and todo:
                if w["done"] >= RECYCLE:
                    retire(w)
                    w = workers[k] = spawn()
                lq = todo.pop(0)
                w["task"], w["t0"] = lq, time.monotonic()
                w["conn"].send((lq[0], lq[1], lq in readme))
        busy = [w["conn"] for w in workers if w["task"]]
        if not busy:
            break
        multiprocessing.connection.wait(busy, timeout=0.5)
        for k, w in enumerate(workers):
            lq = w["task"]
            if lq is None:
                continue
            failed = None
            if w["conn"].poll():
                try:
                    record(lq, *w["conn"].recv())
                    w["task"], w["done"] = None, w["done"] + 1
                    continue
                except (EOFError, OSError):
                    failed = "crash"
            elif not w["p"].is_alive():
                failed = "crash"
            elif time.monotonic() - w["t0"] > TIMEOUT:
                failed = "timeout"
            else:
                continue
            record(lq, {"error": failed, "pods": []}, [f"{lq[1]!r}: {failed}"] if lq in readme else [])
            w["p"].kill()
            w["p"].join()
            w["conn"].close()
            workers[k] = spawn()
    for w in workers:
        retire(w)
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
    args = argv[1:]
    shift = None
    if "--shift-days" in args:
        k = args.index("--shift-days")
        try:
            shift = float(args[k + 1])
        except (IndexError, ValueError):
            sys.exit(__doc__)
        del args[k:k + 2]
        if command != "check":
            sys.exit("--shift-days: only with check (the references are recorded at the real date)")
        shift_clock(shift)
    shard = None
    if "--shard" in args:
        k = args.index("--shard")
        try:
            i, n = (int(v) for v in args[k + 1].split("/"))
        except (IndexError, ValueError):
            sys.exit(__doc__)
        if command != "check" or not 0 <= i < n:
            sys.exit("--shard I/N (0 ≤ I < N): only with check")
        shard = (i, n)
        del args[k:k + 2]
    with_readme = "--readme" in args
    if command not in ("check", "update") or any(a != "--readme" for a in args):
        sys.exit(__doc__)
    keys = [tuple(k.split("|", 1)) for k in golden]
    queries = list(dict.fromkeys(keys + examples()))
    if shard:
        queries = sorted(queries)[shard[0]::shard[1]]
    readme, problems = [], {}
    if with_readme:
        from check_readme import SECTIONS
        from check_readme import examples as readme_examples
        readme = [e for name in SECTIONS for e in readme_examples(ROOT / name)]
        if shard:
            mine = set(queries)
            readme = [e for e in readme if e in mine]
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
    if changed and shift is not None:
        print("These answers depend on today's date: mark them with res.volatile = True")
        return 1
    if changed or missing:
        print("If these changes are wanted: python3 tools/golden.py update")
        return 1
    return bad_readme


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
