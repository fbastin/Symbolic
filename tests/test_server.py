"""The server's worker process: sandbox and result channel."""

import json
import multiprocessing as mp
import os
import socket
import unittest
import warnings

warnings.filterwarnings("ignore")

from symbolic import sandbox, server

SUPPORTED = sandbox.status()["landlock_abi"] >= 1 and sandbox.status()["seccomp"]


def _escape_attempts(conn):
    sandbox.apply(keep_fds={conn.fileno()}, required=True)
    results = {}
    for name, fn in {
        "home": lambda: open(os.path.expanduser("~/.bashrc")).read(1),
        "write": lambda: open("/tmp/symbolic-sandbox-test", "w").write("x"),
        "socket": lambda: socket.socket(),
        "exec": lambda: os.execv("/bin/true", ["true"]),
        "kill": lambda: os.kill(os.getppid(), 0),
    }.items():
        try:
            fn()
            results[name] = "allowed"
        except OSError:
            results[name] = "blocked"
    import sympy
    results["sympy"] = str(sympy.integrate(sympy.Symbol("x") ** 2))
    conn.send_bytes(json.dumps(results).encode())


@unittest.skipUnless(SUPPORTED, "Landlock or seccomp unavailable")
class SandboxTests(unittest.TestCase):
    def test_escape_attempts_are_blocked(self):
        ctx = mp.get_context("forkserver")
        parent, child = ctx.Pipe(duplex=False)
        proc = ctx.Process(target=_escape_attempts, args=(child,))
        proc.start()
        child.close()
        self.assertTrue(parent.poll(60))
        res = json.loads(parent.recv_bytes())
        proc.join(5)
        for name in ("home", "write", "socket", "exec", "kill"):
            self.assertEqual(res[name], "blocked", name)
        self.assertEqual(res["sympy"], "x**3/3")
        self.assertFalse(os.path.exists("/tmp/symbolic-sandbox-test"))

    def test_query_through_confined_worker(self):
        old = server._sandbox_mode
        server._sandbox_mode = "required"
        try:
            server._cache.clear()
            out = server.run_query("intégrale de x e^x dx étapes")
        finally:
            server._sandbox_mode = old
        self.assertNotIn("error", out)
        self.assertTrue(any(p.get("steps") for p in out["pods"]))


if __name__ == "__main__":
    unittest.main()
