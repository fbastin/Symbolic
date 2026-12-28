"""Run the tests and the reference answers once per version of the files.

    python3 tools/verify.py            # tools/run_tests.py, then tools/golden.py check --readme
    python3 tools/verify.py --force    # even if this exact version already passed

When both pass, the fingerprint of the files (every file git tracks or would track, path and contents) is recorded
in ~/.cache/symbolic-verified/. A later run on the same files, within MAX_AGE, says so and stops there: the deployment
script calls this, so a version checked in a working copy is not checked a second time when it is published. Any
change to any file, a newer Python or SymPy, or SYMBOLIC_FORCE_CHECKS=1 in the environment, runs everything again.
Exit status: 0 when the version passed (now or before), 1 otherwise.
"""

import hashlib
import os
import pathlib
import platform
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
CACHE = pathlib.Path(os.environ.get("XDG_CACHE_HOME", pathlib.Path.home() / ".cache")) / "symbolic-verified"
MAX_AGE = 24 * 3600


def fingerprint(root=ROOT):
    """SHA-256 of the file list and contents, with the versions of Python and of the libraries the engine uses."""
    names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root,
                           capture_output=True, check=True).stdout.split(b"\0")
    h = hashlib.sha256()
    for name in sorted(n for n in names if n):
        path = root / name.decode()
        if path.is_file():
            h.update(name + b"\0" + path.read_bytes() + b"\0")
    versions = [platform.python_version()]
    for module in ("sympy", "numpy", "scipy", "mpmath"):
        try:
            versions.append(f"{module} {__import__(module).__version__}")
        except ImportError:
            versions.append(f"{module} -")
    h.update(" ".join(versions).encode())
    return h.hexdigest()


def passed_before(key):
    stamp = CACHE / key
    return stamp.exists() and time.time() - stamp.stat().st_mtime < MAX_AGE


def main(argv):
    force = "--force" in argv or os.environ.get("SYMBOLIC_FORCE_CHECKS") == "1"
    key = fingerprint()
    if not force and passed_before(key):
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime((CACHE / key).stat().st_mtime))
        print(f"Cette version exacte des fichiers a passé les tests et les réponses de référence le {when} "
              f"(empreinte {key[:12]}) : pas de nouveau calcul. SYMBOLIC_FORCE_CHECKS=1 pour les relancer.")
        return 0
    py = sys.executable
    for title, cmd in (("Tests", [py, "-W", "ignore", "tools/run_tests.py"]),
                       ("Réponses de référence (tests/golden.json) et exemples", [py, "-W", "ignore", "tools/golden.py",
                                                                                  "check", "--readme"])):
        print(f"=== {title} ===", flush=True)
        done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        lines = (done.stdout + done.stderr).rstrip("\n").splitlines()
        print("\n".join(lines[-60:]), flush=True)
        if done.returncode:
            return 1
    if fingerprint() != key:                      # a file changed while the checks ran: record nothing
        print("Des fichiers ont changé pendant les contrôles : rien n'est enregistré.")
        return 1
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / key).write_text(time.strftime("%Y-%m-%d %H:%M:%S") + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
