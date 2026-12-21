"""The server's worker process: sandbox and result channel."""

import ctypes
import errno
import json
import multiprocessing as mp
import os
import resource
import socket
import struct
import threading
import unittest
import warnings

warnings.filterwarnings("ignore")

from symbolic import sandbox, server

SUPPORTED = sandbox.status()["landlock_abi"] >= 1 and sandbox.status()["seccomp"]


# Refusals: Landlock answers EACCES, seccomp EPERM. Any other error (ENOENT, EINVAL...) means
# the call went through to the kernel, so it does not count as blocked.
BLOCKED = {"EACCES", "EPERM"}


def _syscall(nr, *args):
    libc = ctypes.CDLL(None, use_errno=True)
    libc.syscall.restype = ctypes.c_long
    if libc.syscall(ctypes.c_long(nr), *args) < 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err))


def _fork():
    pid = os.fork()
    if pid == 0:
        os._exit(0)
    os.waitpid(pid, 0)


def _thread():
    t = threading.Thread(target=lambda: None)
    t.start()
    t.join()


def _escape_attempts(conn):
    sandbox.apply(keep_fds={conn.fileno()}, required=True)
    other = os.getppid()  # another process of the same user
    # Signal 0, read-only queries, values set to what they already are: if the filter lets one
    # of these through, nothing happens to that process; only the verdict tells.
    siginfo = ctypes.create_string_buffer(struct.pack("=iii", 0, 0, -1).ljust(128, b"\0"), 128)  # SI_QUEUE
    results = {}
    for name, fn in {
        "home": lambda: open(os.path.expanduser("~/.bashrc")).read(1),
        "write": lambda: open("/tmp/symbolic-sandbox-test", "w").write("x"),
        "socket": lambda: socket.socket(),
        "exec": lambda: os.execv("/bin/true", ["true"]),
        "kill": lambda: os.kill(other, 0),
        "sigqueue": lambda: _syscall(129, ctypes.c_int(other), ctypes.c_int(0), siginfo),
        "tgsigqueue": lambda: _syscall(297, ctypes.c_int(other), ctypes.c_int(other), ctypes.c_int(0), siginfo),
        "prlimit": lambda: resource.prlimit(other, resource.RLIMIT_NOFILE),
        "renice": lambda: os.setpriority(os.PRIO_PROCESS, other, os.getpriority(os.PRIO_PROCESS, other)),
        "affinity": lambda: os.sched_setaffinity(other, os.sched_getaffinity(other)),
        "fork": _fork,
        "sysv_shm": lambda: _syscall(31, ctypes.c_int(0), ctypes.c_int(14), ctypes.create_string_buffer(256)),
        # What the worker must still be able to do.
        "own_limits": lambda: resource.prlimit(0, resource.RLIMIT_NOFILE),
        "thread": _thread,
    }.items():
        try:
            fn()
            results[name] = "allowed"
        except OSError as exc:
            results[name] = errno.errorcode.get(exc.errno, str(exc.errno))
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
        for name in ("home", "write", "socket", "exec", "kill", "sigqueue", "tgsigqueue", "prlimit",
                     "renice", "affinity", "fork", "sysv_shm"):
            self.assertIn(res[name], BLOCKED, name)
        for name in ("own_limits", "thread"):
            self.assertEqual(res[name], "allowed", name)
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
