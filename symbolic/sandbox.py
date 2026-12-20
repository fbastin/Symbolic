"""Confinement of the worker process that evaluates a query (Linux only).

SymPy's parser ends in ``eval``. ``parsing.check_safe`` and the restricted
globals make code execution unlikely; this module limits what such code could
do if it happened anyway. It is applied in the worker process, after the
fork and before the query is read, and cannot be undone by the process:

* every inherited file descriptor is closed except the result pipe and
  stdout/stderr; stdin becomes /dev/null;
* resource limits: CPU time, open files, no file writes, no core dumps;
* Landlock (kernel 5.13+): the file system becomes read-only and limited to
  /usr, the Python import paths and the package itself (no home directory,
  no web root, no /proc); TCP bind and connect are denied (ABI 4, kernel 6.7+);
* seccomp: no sockets at all (so no D-Bus, no local services, no network),
  no exec, no ptrace, no signals to other processes, no io_uring, no
  keyrings, no namespaces.

Everything here works without privileges: a systemd *user* service cannot use
ProtectHome= & co. when unprivileged user namespaces are restricted (Ubuntu
24.04+), but Landlock and seccomp need nothing but ``no_new_privs``.
"""

from __future__ import annotations

import ctypes
import errno
import os
import platform
import resource
import struct
import sys
from pathlib import Path

__all__ = ["apply", "SandboxError", "status"]


class SandboxError(RuntimeError):
    pass


_libc = ctypes.CDLL(None, use_errno=True)
_libc.syscall.restype = ctypes.c_long
_libc.prctl.restype = ctypes.c_int

PR_SET_NO_NEW_PRIVS = 38
PR_SET_SECCOMP = 22
SECCOMP_MODE_FILTER = 2

# --------------------------------------------------------------------- landlock
SYS_landlock_create_ruleset = 444      # same number on every architecture
SYS_landlock_add_rule = 445
SYS_landlock_restrict_self = 446
LANDLOCK_CREATE_RULESET_VERSION = 1
LANDLOCK_RULE_PATH_BENEATH = 1

FS_EXECUTE = 1 << 0
FS_WRITE_FILE = 1 << 1
FS_READ_FILE = 1 << 2
FS_READ_DIR = 1 << 3
FS_ALL_V1 = (1 << 13) - 1          # execute .. make_sym
FS_REFER = 1 << 13                  # ABI 2
FS_TRUNCATE = 1 << 14               # ABI 3
FS_IOCTL_DEV = 1 << 15              # ABI 5
NET_BIND_TCP = 1 << 0               # ABI 4
NET_CONNECT_TCP = 1 << 1


def landlock_abi() -> int:
    abi = _libc.syscall(SYS_landlock_create_ruleset, None, ctypes.c_size_t(0),
                        ctypes.c_uint32(LANDLOCK_CREATE_RULESET_VERSION))
    return max(0, abi)


def _read_paths() -> list[tuple[str, int]]:
    """(path, allowed access) pairs: everything the evaluation may need to read."""
    import symbolic

    read_tree = FS_READ_FILE | FS_READ_DIR
    paths: dict[str, int] = {}

    def add(p, access):
        try:
            real = os.path.realpath(p)
        except (OSError, ValueError):
            return
        if os.path.exists(real):
            paths[real] = paths.get(real, 0) | access

    add("/usr", read_tree)                        # interpreter, stdlib, shared libraries
    for p in sys.path:                            # dist-packages, site-packages, user site
        if p and os.path.isdir(p):
            add(p, read_tree)
    add(Path(symbolic.__file__).resolve().parent, read_tree)
    for f in ("/etc/ld.so.cache", "/etc/localtime"):   # dlopen of a lazily imported extension
        add(f, FS_READ_FILE)
    add("/dev/null", FS_READ_FILE | FS_WRITE_FILE)
    return sorted(paths.items())


def _landlock(abi: int) -> None:
    handled_fs = FS_ALL_V1
    if abi >= 2:
        handled_fs |= FS_REFER
    if abi >= 3:
        handled_fs |= FS_TRUNCATE
    if abi >= 5:
        handled_fs |= FS_IOCTL_DEV
    handled_net = NET_BIND_TCP | NET_CONNECT_TCP if abi >= 4 else 0
    attr = struct.pack("=QQ", handled_fs, handled_net) if abi >= 4 else struct.pack("=Q", handled_fs)
    buf = ctypes.create_string_buffer(attr, len(attr))
    ruleset = _libc.syscall(SYS_landlock_create_ruleset, buf, ctypes.c_size_t(len(attr)), ctypes.c_uint32(0))
    if ruleset < 0:
        raise SandboxError(f"landlock_create_ruleset: {os.strerror(ctypes.get_errno())}")
    try:
        file_rights = FS_EXECUTE | FS_WRITE_FILE | FS_READ_FILE | FS_TRUNCATE | FS_IOCTL_DEV
        for path, access in _read_paths():
            if not os.path.isdir(path):
                access &= file_rights
            access &= handled_fs
            fd = os.open(path, os.O_PATH | os.O_CLOEXEC)
            try:
                rule = ctypes.create_string_buffer(struct.pack("=Qi", access, fd), 12)
                if _libc.syscall(SYS_landlock_add_rule, ctypes.c_int(ruleset),
                                 ctypes.c_int(LANDLOCK_RULE_PATH_BENEATH), rule, ctypes.c_uint32(0)) < 0:
                    raise SandboxError(f"landlock_add_rule {path}: {os.strerror(ctypes.get_errno())}")
            finally:
                os.close(fd)
        if _libc.syscall(SYS_landlock_restrict_self, ctypes.c_int(ruleset), ctypes.c_uint32(0)) < 0:
            raise SandboxError(f"landlock_restrict_self: {os.strerror(ctypes.get_errno())}")
    finally:
        os.close(ruleset)


# ---------------------------------------------------------------------- seccomp
AUDIT_ARCH_X86_64 = 0xC000003E
SECCOMP_RET_KILL_PROCESS = 0x80000000
SECCOMP_RET_ERRNO = 0x00050000
SECCOMP_RET_ALLOW = 0x7FFF0000
X32_SYSCALL_BIT = 0x40000000

# x86_64 numbers of the denied system calls.
_DENIED_X86_64 = {
    "socket": 41, "connect": 42, "accept": 43, "sendto": 44, "recvfrom": 45, "sendmsg": 46,
    "recvmsg": 47, "shutdown": 48, "bind": 49, "listen": 50, "socketpair": 53,
    "fork": 57, "vfork": 58, "execve": 59, "kill": 62, "ptrace": 101,
    "tkill": 200, "tgkill": 234, "add_key": 248, "request_key": 249, "keyctl": 250,
    "unshare": 272, "accept4": 288, "perf_event_open": 298, "recvmmsg": 299,
    "sendmmsg": 307, "setns": 308, "process_vm_readv": 310, "process_vm_writev": 311,
    "bpf": 321, "execveat": 322, "userfaultfd": 323, "pidfd_send_signal": 424,
    "io_uring_setup": 425, "io_uring_enter": 426, "io_uring_register": 427,
    "pidfd_open": 434, "pidfd_getfd": 438,
}


def _bpf(code, jt, jf, k):
    return struct.pack("=HBBI", code, jt, jf, k)


def _seccomp() -> None:
    LD_ABS_W, JEQ, JGE, RET = 0x20, 0x15, 0x35, 0x06
    denied = sorted(_DENIED_X86_64.values())
    prog = [
        _bpf(LD_ABS_W, 0, 0, 4),                         # arch
        _bpf(JEQ, 1, 0, AUDIT_ARCH_X86_64),
        _bpf(RET, 0, 0, SECCOMP_RET_KILL_PROCESS),
        _bpf(LD_ABS_W, 0, 0, 0),                         # syscall number
    ]
    deny_at = len(prog) + 1 + len(denied) + 1            # index of the "deny" return
    prog.append(_bpf(JGE, deny_at - (len(prog) + 1), 0, X32_SYSCALL_BIT))
    for nr in denied:
        prog.append(_bpf(JEQ, deny_at - (len(prog) + 1), 0, nr))
    prog.append(_bpf(RET, 0, 0, SECCOMP_RET_ALLOW))
    prog.append(_bpf(RET, 0, 0, SECCOMP_RET_ERRNO | errno.EPERM))
    assert len(prog) == deny_at + 1
    code = b"".join(prog)
    filt = ctypes.create_string_buffer(code, len(code))

    class SockFprog(ctypes.Structure):
        _fields_ = [("len", ctypes.c_ushort), ("filter", ctypes.c_void_p)]

    fprog = SockFprog(len(prog), ctypes.cast(filt, ctypes.c_void_p))
    if _libc.prctl(PR_SET_SECCOMP, SECCOMP_MODE_FILTER, ctypes.byref(fprog), 0, 0) != 0:
        raise SandboxError(f"seccomp: {os.strerror(ctypes.get_errno())}")


# ------------------------------------------------------------------------- apply
def _close_fds(keep: set[int]) -> None:
    devnull = os.open("/dev/null", os.O_RDONLY)
    os.dup2(devnull, 0)
    os.close(devnull)
    keep = keep | {0, 1, 2}
    for name in os.listdir("/proc/self/fd"):
        fd = int(name)
        if fd not in keep:
            try:
                os.close(fd)
            except OSError:
                pass


def _limits(cpu_seconds: int) -> None:
    for lim, val in ((resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5)),
                     (resource.RLIMIT_NOFILE, (64, 64)),
                     (resource.RLIMIT_FSIZE, (0, 0)),
                     (resource.RLIMIT_CORE, (0, 0))):
        try:
            resource.setrlimit(lim, val)
        except (ValueError, OSError):
            pass


def status() -> dict:
    """What this machine supports."""
    linux = sys.platform.startswith("linux")
    return {
        "landlock_abi": landlock_abi() if linux else 0,
        "seccomp": linux and platform.machine() == "x86_64",
    }


def apply(keep_fds=(), cpu_seconds: int = 40, required: bool = False) -> list[str]:
    """Confine the current process. Returns the layers that are active.

    With ``required``, raise ``SandboxError`` unless the file system (Landlock)
    and the system calls (seccomp) could both be restricted.
    """
    active = []
    if not sys.platform.startswith("linux"):
        if required:
            raise SandboxError("Confinement disponible sous Linux seulement.")
        return active
    _close_fds(set(keep_fds))
    _limits(cpu_seconds)
    active.append("rlimits")
    if _libc.prctl(PR_SET_NO_NEW_PRIVS, 1, 0, 0, 0) != 0:
        raise SandboxError("no_new_privs refusé")
    abi = landlock_abi()
    if abi >= 1:
        _landlock(abi)
        active.append(f"landlock-v{abi}")
    elif required:
        raise SandboxError("Landlock indisponible sur ce noyau.")
    if platform.machine() == "x86_64":
        _seccomp()
        active.append("seccomp")
    elif required:
        raise SandboxError("Filtre seccomp prévu pour x86_64 seulement.")
    return active
