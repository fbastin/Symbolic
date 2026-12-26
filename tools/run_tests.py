"""The unit tests on every core: one process per test class, the longest classes first.

    python3 tools/run_tests.py                    # tests.test_engine, tests.test_server, tests.test_i18n
    python3 tools/run_tests.py tests.test_i18n    # some modules only

Same tests as ``python3 -m unittest``, in a fraction of the time: each class runs in its own forked process
(setUpClass and the classes' state stay separate, as in a sequential run). The engine's time limits are wall-clock
ones, which parallel classes would exceed: they are tripled (SYMBOLIC_TIME_SCALE=3, unless already set). A class that
still fails is run again alone; only a failure there counts. Prints the
failures and the usual summary; exit status 1 on any failure or error.
"""

import io
import json
import multiprocessing
import multiprocessing.connection
import os
import pathlib
import sys
import time
import unittest
import warnings

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
MODULES = ["tests.test_engine", "tests.test_server", "tests.test_i18n"]
TIMES = pathlib.Path(os.environ.get("XDG_CACHE_HOME", pathlib.Path.home() / ".cache")) / "symbolic-test-times.json"


def classes(modules):
    """[(id, suite)] for each test class of ``modules``."""
    out = []
    loader = unittest.TestLoader()
    for name in modules:
        for suite in loader.loadTestsFromName(name):
            tests = list(suite)
            if tests:
                cls = type(tests[0])
                out.append((f"{cls.__module__}.{cls.__qualname__}", suite))
    return out


def _run(item, conn):
    key, suite = item
    warnings.simplefilter("ignore")
    stream = io.StringIO()
    t0 = time.monotonic()
    result = unittest.TextTestRunner(stream=stream, verbosity=0).run(suite)
    fails = [f"{kind}: {test.id()}\n{trace}" for kind, pairs in (("FAIL", result.failures), ("ERROR", result.errors))
             for test, trace in pairs]
    conn.send((result.testsRun, len(result.skipped), fails, time.monotonic() - t0))


def run_all(found, width):
    """Yield (id, tests run, skipped, failures, seconds) per class, ``width`` classes at a time. Plain processes, not
    a Pool: a Pool's workers are daemons, which may not start processes (the sandbox tests do)."""
    ctx = multiprocessing.get_context("fork")
    todo, running = list(found), []
    while todo or running:
        while todo and len(running) < width:
            key, suite = todo.pop(0)
            a, b = ctx.Pipe(False)
            p = ctx.Process(target=_run, args=((key, suite), b))
            p.start()
            b.close()
            running.append((key, p, a))
        multiprocessing.connection.wait([a for _, _, a in running])
        still = []
        for key, p, a in running:
            if not a.poll():
                still.append((key, p, a))
                continue
            try:
                yield (key, *a.recv())
            except EOFError:
                yield key, 0, 0, [f"ERROR: {key}\nthe test process died"], 0.0
            p.join()
        running = still


def main(modules):
    found = classes(modules)
    try:
        known = json.loads(TIMES.read_text())
    except (OSError, ValueError):
        known = {}
    found.sort(key=lambda kv: -known.get(kv[0], 1e9))     # longest first (unknown: first), for an even spread
    # the time limits are wall-clock ones: classes running side by side slow each other down (unless set by the caller)
    os.environ.setdefault("SYMBOLIC_TIME_SCALE", "3")
    import symbolic.engine                                # noqa: F401 - imported once, before forking
    t0 = time.monotonic()
    ran = skipped = 0
    failures = []
    retry = []
    for key, n, s, fails, seconds in run_all(found, os.cpu_count() or 1):
        if fails:
            retry.append(key)
            continue
        ran, skipped = ran + n, skipped + s
        known[key] = round(seconds, 1)
    if retry:
        # a step-by-step method has a time limit: on a loaded machine, a class may fail only because the others slow it
        # down. A class that fails is run again alone; only a failure there counts.
        print(f"{len(retry)} class(es) failed in parallel, run again alone: {', '.join(retry)}")
        suites = dict(found)
        for key, n, s, fails, seconds in run_all([(k, suites[k]) for k in retry], 1):
            ran, skipped = ran + n, skipped + s
            failures += fails
    try:
        TIMES.parent.mkdir(parents=True, exist_ok=True)
        TIMES.write_text(json.dumps(known, indent=0, sort_keys=True))
    except OSError:
        pass
    for f in failures:
        print("=" * 70 + "\n" + f)
    print("-" * 70)
    print(f"Ran {ran} tests in {time.monotonic() - t0:.3f}s ({len(found)} classes on {os.cpu_count()} cores)\n")
    print(f"FAILED (failures/errors={len(failures)})" if failures else "OK" + (f" (skipped={skipped})" if skipped else ""))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] or MODULES))
