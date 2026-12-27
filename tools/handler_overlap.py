"""Which handlers claim a query: find answers shadowed by an earlier handler, and errors that hide a later answer.

The engine runs the handlers of ``HANDLERS`` in order and stops at the first one that answers or raises an error
(a ParseError ends the search too). This tool runs every handler on each query, separately, and reports:

- shadowed: several handlers answer; only the first one is seen. Usually harmless (a specific handler before a
  general one), but a new handler placed too early takes over queries another one already answered;
- blocked: a handler raises an error although a later handler would answer: the query fails for nothing.

    python3 tools/handler_overlap.py                       # golden set and README examples, summary
    python3 tools/handler_overlap.py --blocked             # list every blocked query
    python3 tools/handler_overlap.py --shadowed            # list every shadowed query
    python3 tools/handler_overlap.py --claims handle_home  # queries a handler answers, and who answers them first
    python3 tools/handler_overlap.py --disagree            # shadowed queries whose competing answers differ (first number)
    python3 tools/handler_overlap.py --query fr 'pourboire 15 % sur 64 €' [--query en '…']
    python3 tools/handler_overlap.py --file queries.tsv    # lines "lang<TAB>query" (or "lang|query")

Each handler gets a time limit of its own (--limit, seconds); the textbook rewriting of the engine is not tried.
"""

import argparse
import json
import multiprocessing
import os
import pathlib
import sys
import warnings
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests"), str(ROOT / "tools")]

_LIMIT = 5


def _queries(args):
    if args.query:
        return [tuple(q) for q in args.query]
    if args.file:
        out = []
        for line in pathlib.Path(args.file).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            lang, _, q = line.partition("\t") if "\t" in line else line.partition("|")
            out.append((lang.strip(), q.strip()))
        return out
    from golden import GOLDEN, examples
    found = [tuple(k.split("|", 1)) for k in json.loads(GOLDEN.read_text(encoding="utf-8"))]
    return list(dict.fromkeys(found + examples()))


def _init():
    warnings.filterwarnings("ignore")
    os.environ.setdefault("SYMBOLIC_TIME_SCALE", "1")


def _primary(res):
    pods = [p for p in res.pods if p.get("items")]
    main = next((p for p in pods if p.get("primary")), None) or (pods[1] if len(pods) > 1 else pods[0] if pods else None)
    if not main:
        return ""
    it = main["items"][0]
    return str(it.get("text") or it.get("plain") or "")


_NUMBER = None


def _first_number(text):
    """First number of a result, read the way it is shown (1 234,5 / 1,234.5 / ≈ 3.2e-5); None if there is none."""
    import re
    global _NUMBER
    if _NUMBER is None:
        _NUMBER = re.compile(r"-?\d(?:[\d\u202f\u00a0 ,.]*\d)?(?:e[+-]?\d+)?")
    t = text.split("=")[-1] if "=" in text else text
    m = _NUMBER.search(t)
    if not m:
        return None
    s = re.sub(r"[\u202f\u00a0 ]", "", m.group(0))
    if "," in s and "." in s:                       # 1,234.5
        s = s.replace(",", "")
    elif s.count(",") == 1 and len(s.split(",")[1].split("e")[0]) != 3:   # 3 992,71 (decimal comma)
        s = s.replace(",", ".")
    else:                                           # 1,234 or 1,234,567
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _probe(job):
    """(lang, query, [(handler name, outcome, primary text)]) where outcome is "answer", "error" or "timeout" (handlers that
    decline are left out); the primary text is the first item of the first non-interpretation panel marked primary."""
    lang, query, limit = job
    from symbolic import engine, i18n
    from symbolic.handlers.common import HANDLERS, Result, Timeout, clean_query, time_limit
    from symbolic.parsing import ParseError
    out = []
    with i18n.using(lang):
        q = clean_query(query)
        q, _ = engine.split_steps_request(q)
        q, numeric = engine.split_numeric_request(q)
        q = engine._suffix_command(clean_query(q))
        for handler in HANDLERS:
            res = Result()
            res.numeric = numeric
            try:
                with time_limit(limit):
                    if handler(q, res):
                        out.append((handler.__name__, "answer", _primary(res)))
            except ParseError:
                out.append((handler.__name__, "error", ""))
            except Timeout:
                out.append((handler.__name__, "timeout", ""))
            except Exception:                       # an internal error stops the engine just like a ParseError
                out.append((handler.__name__, "error", ""))
    return lang, query, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--query", nargs=2, action="append", metavar=("LANG", "QUERY"))
    ap.add_argument("--file")
    ap.add_argument("--claims", metavar="HANDLER")
    ap.add_argument("--blocked", action="store_true")
    ap.add_argument("--shadowed", action="store_true")
    ap.add_argument("--disagree", action="store_true")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--limit", type=float, default=_LIMIT)
    args = ap.parse_args(argv)
    jobs = [(lang, q, args.limit) for lang, q in _queries(args)]
    with multiprocessing.Pool(args.workers, initializer=_init) as pool:
        results = pool.map(_probe, jobs, chunksize=4)

    blocked, shadowed, pairs, claims, disagree = [], [], Counter(), [], []
    for lang, q, out in results:
        if not out:
            continue
        first_name, first_kind, first_text = out[0]
        later = [n for n, kind, _ in out[1:] if kind == "answer"]
        if first_kind == "answer" and later:
            a = _first_number(first_text)
            for n, kind, text in out[1:]:
                b = _first_number(text) if kind == "answer" else None
                if a is not None and b is not None and abs(a - b) > 1e-6 * max(1.0, abs(a), abs(b)):
                    disagree.append((lang, q, first_name, first_text, n, text))
        if args.claims and any(n == args.claims and kind == "answer" for n, kind, _ in out):
            claims.append((lang, q, first_name, first_kind))
        if first_kind != "answer" and later:
            blocked.append((lang, q, first_name, first_kind, later[0]))
        elif first_kind == "answer" and later:
            shadowed.append((lang, q, first_name, later))
            for n in later:
                pairs[(first_name, n)] += 1

    if args.query:
        for lang, q, out in results:
            print(f"[{lang}] {q}")
            for n, kind, text in out:
                print(f"    {kind:8s} {n}" + (f"  ->  {text[:100]}" if text else ""))
            if not out:
                print("    (no handler)")
        return 0
    if args.claims:
        for lang, q, first, kind in claims:
            who = "itself" if first == args.claims else f"{first} ({kind}) first"
            print(f"[{lang}] {q}  ->  {who}")
        taken = sum(1 for c in claims if c[2] != args.claims)
        print(f"{len(claims)} queries answered by {args.claims}; {taken} of them go to an earlier handler")
        return 0
    if args.disagree:
        for lang, q, a, ta, b, tb in disagree:
            print(f"[{lang}] {q}\n    {a}: {ta[:110]}\n    {b}: {tb[:110]}")
        print(f"{len(disagree)} disagreements")
        return 0
    if args.blocked:
        for lang, q, first, kind, nxt in blocked:
            print(f"[{lang}] {q}  ->  {first} ({kind}) hides {nxt}")
    if args.shadowed:
        for lang, q, first, later in shadowed:
            print(f"[{lang}] {q}  ->  {first} before {', '.join(later)}")
    print(f"{len(results)} queries: {len(shadowed)} shadowed, {len(blocked)} blocked (an error or time-out hides a later answer)")
    if pairs and not args.shadowed:
        print("Most frequent pairs (first handler, shadowed handler):")
        for (a, b), n in pairs.most_common(15):
            print(f"  {n:4d}  {a} > {b}")
    if blocked and not args.blocked:
        print("Blocking handlers:")
        for name, n in Counter(b[2] for b in blocked).most_common(15):
            print(f"  {n:4d}  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
