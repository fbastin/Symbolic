"""Tiny HTTP server: serves the web UI and ``/api/query?i=...``.

Each query runs in a separate worker process (forked from a pre-warmed
"forkserver" that already imported SymPy), with a hard wall-clock timeout
and a memory cap, so a pathological input cannot freeze the server. On Linux
the worker also confines itself before reading the query (``sandbox.py``:
Landlock + seccomp), and sends its answer back as JSON, never as a pickle, so
that a compromised worker cannot run code in the server.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import sys
import threading
import webbrowser
from collections import OrderedDict
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from symbolic import i18n
from symbolic.i18n import T

STATIC = Path(__file__).parent / "static"
HARD_TIMEOUT = 30.0
MEMORY_LIMIT = 2 * 1024**3  # bytes
MAX_RESULT = 32 * 1024**2  # bytes of JSON accepted from a worker
MAX_QUERY = 1000
QUEUE_WAIT = 10.0  # seconds a request may wait for a free worker

_ctx = mp.get_context("forkserver" if sys.platform != "win32" else "spawn")
_slots = threading.BoundedSemaphore(max(2, (os.cpu_count() or 2)))
_sandbox_mode = "auto"  # auto | required | off
_cache: OrderedDict[str, dict] = OrderedDict()
_cache_lock = threading.Lock()


def _worker(query: str, conn, sandbox_mode: str = "auto", lang: str = "fr") -> None:
    i18n.set_lang(lang)

    def send(obj):
        conn.send_bytes(json.dumps(obj, ensure_ascii=False).encode())

    try:
        try:
            import resource

            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT, MEMORY_LIMIT))
        except Exception:
            pass
        if sandbox_mode != "off":
            from symbolic import sandbox

            try:
                sandbox.apply(keep_fds={conn.fileno()}, cpu_seconds=int(HARD_TIMEOUT) + 10,
                              required=(sandbox_mode == "required"))
            except Exception as exc:
                send({"query": query, "pods": [], "error": T("Confinement impossible : %(e)s", e=exc)})
                return
        from symbolic.engine import answer

        send(answer(query, lang))
    except MemoryError:
        send({"query": query, "pods": [], "error": T("Mémoire insuffisante pour ce calcul.")})
    except Exception as exc:  # pragma: no cover
        send({"query": query, "pods": [], "error": T("Erreur interne : %(e)s", e=type(exc).__name__)})
    finally:
        conn.close()


def run_query(query: str, lang: str = "fr") -> dict:
    query = query.strip()[:MAX_QUERY]
    lang = i18n.normalize(lang)
    key = (lang, query)
    with _cache_lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    if not _slots.acquire(timeout=QUEUE_WAIT):
        with i18n.using(lang):
            return {"query": query, "pods": [], "busy": True,
                    "error": T("Le serveur est occupé : réessayez dans un instant.")}
    try:
        parent, child = _ctx.Pipe(duplex=False)
        proc = _ctx.Process(target=_worker, args=(query, child, _sandbox_mode, lang), daemon=True)
        proc.start()
        child.close()
        result = None
        if parent.poll(HARD_TIMEOUT):
            try:
                result = json.loads(parent.recv_bytes(MAX_RESULT))
            except (EOFError, OSError, ValueError):
                result = None
        if proc.is_alive():
            proc.kill()
        proc.join(1)
        parent.close()
    finally:
        _slots.release()
    if not isinstance(result, dict) or not isinstance(result.get("pods"), list):
        with i18n.using(lang):
            result = {"query": query, "pods": [],
                      "error": T("Le calcul a dépassé le temps ou la mémoire autorisés.")}
    elif not result.get("error") and not result.get("volatile"):
        with _cache_lock:
            _cache[key] = result
            while len(_cache) > 256:
                _cache.popitem(last=False)
    return result


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(STATIC), **kwargs)

    def log_message(self, fmt, *args):
        if os.environ.get("SYMBOLIC_LOG"):
            super().log_message(fmt, *args)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/query":
            params = parse_qs(url.query)
            result = run_query(params.get("i", [""])[0], params.get("lang", ["fr"])[0])
            body = json.dumps(result, ensure_ascii=False).encode()
            self.send_response(503 if result.get("busy") else 200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if url.path not in ("/", "/index.html") and not (STATIC / url.path.lstrip("/")).is_file():
            self.path = "/index.html"
        return super().do_GET()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Symbolic — moteur de calcul formel local")
    parser.add_argument("--host", default="127.0.0.1",
                        help="adresse d'écoute (défaut : 127.0.0.1, accès local uniquement)")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open", action="store_true", help="ouvrir le navigateur au démarrage")
    parser.add_argument("--workers", type=int, default=0,
                        help="calculs simultanés (défaut : nombre de cœurs)")
    parser.add_argument("--sandbox", choices=("auto", "required", "off"), default="auto",
                        help="confinement des calculs (Landlock + seccomp) : auto = si le noyau le permet, "
                             "required = refuser de calculer sans lui (pour un service public)")
    args = parser.parse_args(argv)

    global _slots, _sandbox_mode
    if args.workers > 0:
        _slots = threading.BoundedSemaphore(args.workers)
    _sandbox_mode = args.sandbox

    if _ctx.get_start_method() == "forkserver":
        _ctx.set_forkserver_preload(["symbolic.preload"])

    if args.sandbox != "off":
        from symbolic import sandbox

        print(f"Confinement : {sandbox.status()}")
        probe = run_query("1+1")
        if probe.get("error"):
            print(f"Le calcul d'essai a échoué : {probe['error']}", file=sys.stderr)
            if args.sandbox == "required":
                sys.exit(1)
        with _cache_lock:
            _cache.clear()

    server = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}/"
    print(f"Symbolic : {url}  (Ctrl+C pour arrêter)", flush=True)
    if args.open:
        threading.Timer(0.5, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nArrêt.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
