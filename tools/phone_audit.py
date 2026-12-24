"""Show every example at phone width and report what does not fit.

    python3 tools/phone_audit.py                       # every interface and README example, 360 px wide
    python3 tools/phone_audit.py --width 320           # the narrowest phones
    python3 tools/phone_audit.py --query fr 'tableau de variations de (x^2-1)/(x-2)' --shots /tmp/shots

Needs Playwright and its Chromium (pip install playwright; python3 -m playwright install chromium), so it is not
run on GitHub: run it by hand after changing the interface (symbolic/static/). It starts the server of this
working tree on a free local port, opens each example in a phone-sized browser, opens every step-by-step panel
and measures:

  page    the page scrolls sideways;
  cut     something sticks out of its panel and is clipped by it: hidden, and cannot be scrolled to;
  error   a script error, or a page that never shows its result;
  wide    a formula still wider than its box after line breaking: it scrolls sideways, with a shadow on the side
          where there is more. Only counted: a wide table or matrix has nowhere to break.

Exit status 1 when a page scrolls, something is cut or a page fails. KaTeX's fonts come from the CDN: a first run
needs the network.
"""

import argparse
import asyncio
import contextlib
import os
import pathlib
import socket
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]

MEASURE = r"""() => {
  const out = { page: document.documentElement.scrollWidth - window.innerWidth, cut: [], wide: [] };
  const scrolls = (el) => ['auto', 'scroll'].includes(getComputedStyle(el).overflowX);
  for (const pod of document.querySelectorAll('.pod')) {
    const title = pod.querySelector('h2')?.textContent || '';
    const pr = pod.getBoundingClientRect();
    const found = [];
    for (const el of pod.querySelectorAll('*')) {
      if (el.closest('[hidden]') || el.getClientRects().length === 0) continue;
      if (el.ownerSVGElement) continue;                     // inside a plot: clipped by its own clip path
      if (el.closest('.katex-mathml')) continue;            // KaTeX's copy for screen readers, never shown
      const r = el.getBoundingClientRect();
      if (r.width === 0) continue;
      const over = Math.max(r.right - pr.right, pr.left - r.left);
      if (over <= 1) continue;
      let a = el.parentElement, inScroller = false;        // inside a box that scrolls sideways: readable
      while (a && a !== pod) {
        if (scrolls(a) && a.getBoundingClientRect().right <= pr.right + 1) { inScroller = true; break; }
        a = a.parentElement;
      }
      if (inScroller || found.some((f) => f.contains(el))) continue;
      found.push(el);
      const cls = typeof el.className === 'string' && el.className ? el.className : el.tagName.toLowerCase();
      out.cut.push(`${title}: ${cls} sticks out by ${Math.round(over)} px`);
    }
    for (const m of pod.querySelectorAll('.math')) {
      if (m.closest('[hidden]') || !m.clientWidth) continue;
      const extra = m.scrollWidth - m.clientWidth;
      if (extra > 1) out.wide.push(`${title}: ${extra} px more${m.closest('.step') ? ' (in the steps)' : ''}`);
    }
  }
  return out;
}"""


def examples():
    import golden
    return golden.examples()


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@contextlib.contextmanager
def server():
    """The server of this working tree, on a free port, without its sandbox (a local check)."""
    port = free_port()
    proc = subprocess.Popen([sys.executable, "-m", "symbolic.server", "--port", str(port), "--sandbox", "off"],
                            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{port}/"
    try:
        for _ in range(120):
            try:
                urllib.request.urlopen(base + "api/query?i=1", timeout=5)
                break
            except OSError:
                if proc.poll() is not None:
                    sys.exit("the server did not start")
                time.sleep(0.5)
        yield base
    finally:
        proc.terminate()
        proc.wait(10)


async def audit(base, queries, width, workers, shots):
    from playwright.async_api import async_playwright

    todo = asyncio.Queue()
    for k, q in enumerate(queries):
        todo.put_nowait((k, q))
    results = [None] * len(queries)

    async def worker(browser):
        ctx = await browser.new_context(viewport={"width": width, "height": 780}, device_scale_factor=2,
                                        is_mobile=True, has_touch=True)
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        while not todo.empty():
            k, (lang, q) = todo.get_nowait()
            errors.clear()
            try:
                await page.goto(base + "?" + urllib.parse.urlencode({"lang": lang, "i": q}))
                await page.wait_for_function(
                    "document.querySelectorAll('.pod').length > 1 || document.querySelector('.message')", timeout=60000)
                await page.evaluate("document.querySelectorAll('.pod').forEach((s) => s.openSteps && s.openSteps())")
                await page.evaluate("document.fonts.ready.then(() => 1)")
                await page.wait_for_timeout(600)                # formulas are fitted on the next frames
                m = await page.evaluate(MEASURE)
                if shots:
                    await page.screenshot(path=str(pathlib.Path(shots) / f"{k:04d}-{lang}.png"), full_page=True)
            except Exception as e:      # noqa: BLE001 - a page that fails is reported, whatever the reason
                m = {"page": 0, "cut": [], "wide": [], "failed": str(e).splitlines()[0][:160]}
            m["errors"] = list(errors)
            results[k] = m
        await ctx.close()

    async with async_playwright() as p:
        browser = await p.chromium.launch()
        await asyncio.gather(*(worker(browser) for _ in range(workers)))
        await browser.close()
    return results


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--width", type=int, default=360, help="viewport width in CSS pixels (default 360)")
    ap.add_argument("--workers", type=int, default=min(5, os.cpu_count() or 1), help="pages open at once")
    ap.add_argument("--query", nargs=2, action="append", metavar=("LANG", "QUERY"),
                    help="check this query instead of the examples (repeatable)")
    ap.add_argument("--shots", metavar="DIR", help="also save a full-page screenshot of each page in DIR")
    ap.add_argument("--wide", action="store_true", help="list the formulas that still scroll sideways")
    args = ap.parse_args()
    queries = [tuple(q) for q in args.query] if args.query else examples()
    if args.shots:
        pathlib.Path(args.shots).mkdir(parents=True, exist_ok=True)
    start = time.monotonic()
    with server() as base:
        results = asyncio.run(audit(base, queries, args.width, args.workers, args.shots))
    bad = 0
    for (lang, q), m in zip(queries, results):
        problems = ([f"the page scrolls sideways by {m['page']} px"] if m["page"] > 1 else []) + m["cut"]
        problems += [f"script error: {e}" for e in m["errors"]] + ([f"failed: {m['failed']}"] if m.get("failed") else [])
        if problems:
            bad += 1
            print(f"✗ [{lang}] {q!r}: " + "; ".join(problems))
        if args.wide and m["wide"]:
            print(f"  [{lang}] {q!r}: " + "; ".join(m["wide"]))
    wide = sum(len(m["wide"]) for m in results)
    print(f"{len(queries)} pages at {args.width} px in {time.monotonic() - start:.0f} s: {bad} with a problem; "
          f"{wide} formula(s) on {sum(bool(m['wide']) for m in results)} page(s) still scroll sideways")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
