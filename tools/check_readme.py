"""Run every example query of the READMEs' capability tables through the engine.

    python3 tools/check_readme.py                 # README.md (French) and README.en.md (English)
    python3 tools/check_readme.py README.en.md    # one file

An example fails when the engine gives an error, no result, a computation cut short, no steps although the
query asks for them, or text in the other language (the leak detectors of tests/test_i18n.py). An example cut
short is tried again alone before it counts: on a busy or slow machine (GitHub's), the parallel runs slow each other
down. Spans with « … » are placeholders and are skipped. Exit status 1 when an example fails.
"""

import multiprocessing
import os
import pathlib
import re
import sys
import warnings

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

SECTIONS = {"README.md": ("fr", "## Ce qu'il sait faire"), "README.en.md": ("en", "## What it can do")}
STEPS = re.compile(r"step by step|show steps|[ée]tape par [ée]tape|pas à pas|^[ée]tapes\s*:", re.I)


def examples(path):
    """(lang, query) for each backticked span of the capability table of ``path``."""
    lang, start = SECTIONS[path.name]
    text = path.read_text()
    text = text[text.index(start):]
    text = text[:text.index("\n#", 1)]
    found = []
    for line in text.splitlines():
        if line.startswith("|") and not line.startswith("|---"):
            for q in re.findall(r"`((?:[^`\\]|\\.)+)`", line):
                q = q.replace("\\|", "|")
                if "…" not in q and (lang, q) not in found:
                    found.append((lang, q))
    return found


def check(example):
    lang, q = example
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        from symbolic.engine import answer
        from test_i18n import _NAMES, english_in, french_in, prose_texts
        try:
            out = answer(q, lang)
        except Exception as e:          # noqa: BLE001 - report it, whatever it is
            return [f"{q!r}: exception {e!r}"]
    if out.get("error"):
        return [f"{q!r}: {out['error']}"]
    problems = []
    pods = out.get("pods", [])
    if len(pods) < 2:
        problems.append(f"{q!r}: no result")
    if out.get("timed_out"):
        problems.append(f"{q!r}: cut short ({', '.join(out['timed_out'])})")
    if out.get("warning"):
        problems.append(f"{q!r}: {out['warning']}")
    if STEPS.search(q) and not any(p.get("steps") for p in pods):
        problems.append(f"{q!r}: no steps")
    leak = (lambda t: french_in(t, _NAMES)) if lang == "en" else (lambda t: english_in(t, q))
    for text in prose_texts(out):
        word = text and leak(text)
        if word:
            problems.append(f"{q!r}: {word!r} in {text.strip()[:80]!r}")
            break
    return problems


def main(paths):
    queries = [e for p in paths for e in examples(p)]
    print(f"{len(queries)} examples in {', '.join(p.name for p in paths)}")
    with multiprocessing.get_context("fork").Pool(min(6, os.cpu_count() or 1)) as pool:
        results = list(pool.imap(check, queries, chunksize=2))
    again = [i for i, lines in enumerate(results) if any(": cut short (" in line for line in lines)]
    if again:
        print(f"{len(again)} example(s) cut short, tried again alone")
        for i in again:
            results[i] = check(queries[i])
    found = [line for lines in results for line in lines]
    for line in found:
        print("✗", line)
    print(f"{len(found)} problem(s)")
    return 1 if found else 0


if __name__ == "__main__":
    args = [pathlib.Path(a).resolve() for a in sys.argv[1:]] or [ROOT / name for name in SECTIONS]
    sys.exit(main(args))
