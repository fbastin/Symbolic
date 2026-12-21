"""Numeric sampling of expressions for the browser-side plots."""

from __future__ import annotations

import math
import warnings

import numpy as np
import sympy
from sympy import lambdify

TRIG = (sympy.sin, sympy.cos, sympy.tan, sympy.cot, sympy.sec, sympy.csc)


def _vectorize(var_list, expr):
    try:
        f = lambdify(var_list, expr, modules=["numpy"])
        return lambda *a: np.asarray(f(*a), dtype=complex) * np.ones_like(a[0], dtype=complex)
    except Exception:
        pass
    g = lambdify(var_list, expr, modules=["mpmath"])

    def safe(*vals):
        try:
            return complex(g(*vals))
        except Exception:
            return complex("nan")

    return np.vectorize(safe, otypes=[complex])


def _real(values):
    values = np.asarray(values, dtype=complex)
    out = values.real.copy()
    bad = (np.abs(values.imag) > 1e-9 * np.maximum(1, np.abs(values.real))) | ~np.isfinite(values)
    out[bad] = np.nan
    return out


def evaluate(var, expr, xs):
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        try:
            ys = _vectorize([var], expr)(xs)
        except Exception:
            f = lambdify([var], expr, modules=["mpmath"])
            ys = np.array([_safe_call(f, x) for x in xs], dtype=complex)
    return _real(ys)


def _safe_call(f, x):
    try:
        return complex(f(x))
    except Exception:
        return complex("nan")


def default_xrange(var, exprs, hints=()):
    """Pick a sensible x window: around real roots/hints, wider for trig functions."""
    if any(e.has(*TRIG) for e in exprs):
        return -2 * math.pi, 2 * math.pi
    pts = [float(h) for h in hints if h is not None and math.isfinite(float(h)) and abs(float(h)) < 1e6]
    if pts:
        lo, hi = min(pts), max(pts)
        span = max(hi - lo, 2.0)
        return lo - 0.6 * span, hi + 0.6 * span
    if any(e.has(*TRIG) for e in exprs):
        return -2 * math.pi, 2 * math.pi
    if any(e.has(sympy.exp) or e.has(sympy.log) for e in exprs):
        return -3.0, 5.0
    return -10.0, 10.0


def _robust_range(arrays):
    vals = np.concatenate([a[np.isfinite(a)] for a in arrays]) if arrays else np.array([])
    if vals.size == 0:
        return None
    lo, hi = float(vals.min()), float(vals.max())
    p_lo, p_hi = (float(v) for v in np.percentile(vals, [4, 96]))
    if hi - lo > 8 * max(p_hi - p_lo, 1e-12):
        lo, hi = p_lo, p_hi
        pad = 0.35 * (hi - lo or 1)
    else:
        pad = 0.08 * (hi - lo or 1)
    if hi - lo < 1e-12:
        lo, hi, pad = lo - 1, hi + 1, 0
    return [lo - pad, hi + pad]


def _break_jumps(ys, yrange):
    """Insert gaps where the curve jumps across the window (poles of tan, 1/x ...)."""
    if yrange is None:
        return ys
    lo, hi = yrange
    span, mid = hi - lo, (hi + lo) / 2
    ys = ys.copy()
    for k in range(len(ys) - 1):
        a, b = ys[k], ys[k + 1]
        if np.isfinite(a) and np.isfinite(b) and abs(b - a) > 1.5 * span and (a - mid) * (b - mid) < 0:
            ys[k] = np.nan
    return ys


def _clean(arr):
    return [None if not math.isfinite(v) else round(float(v), 10) for v in arr]


def line_plot(var, series, xrange=None, fill=None, points=None, n=700, yrange=None):
    """series: list of (label_latex, expr). fill: (a, b) shades area under the first series.
    yrange: a fixed vertical window (the curves are clipped to it)."""
    exprs = [e for _, e in series]
    if xrange is None:
        xrange = default_xrange(var, exprs)
    a, b = float(xrange[0]), float(xrange[1])
    if not (math.isfinite(a) and math.isfinite(b)) or a >= b:
        raise ValueError("bad range")
    xs = np.linspace(a, b, n)
    ys_list = [evaluate(var, e, xs) for e in exprs]
    if not any(np.isfinite(y).any() for y in ys_list):
        return None
    yrange = [float(yrange[0]), float(yrange[1])] if yrange else _robust_range(ys_list)
    if fill:
        yrange = [min(yrange[0], 0), max(yrange[1], 0)]
    out = {
        "type": "line",
        "xlabel": sympy.latex(var),
        "xrange": [a, b],
        "yrange": yrange,
        "x": _clean(xs),
        "series": [{"label": label, "y": _clean(_break_jumps(y, yrange))} for (label, _), y in zip(series, ys_list)],
    }
    if fill:
        out["fill"] = [float(fill[0]), float(fill[1])]
    if points:
        out["points"] = [{"x": float(px), "y": float(py), "label": lbl} for px, py, lbl in points
                         if math.isfinite(px) and math.isfinite(py)]
    return out


def curve_plot(tvar, curves, trange, n=1500):
    """Parametric curves (x(t), y(t)), drawn in an equal-aspect window.

    curves: list of (label_latex, x_expr, y_expr)."""
    a, b = float(trange[0]), float(trange[1])
    if not (math.isfinite(a) and math.isfinite(b)) or a >= b:
        raise ValueError("bad range")
    ts = np.linspace(a, b, n)
    sampled = []
    for label, xe, ye in curves:
        xs, ys = evaluate(tvar, xe, ts), evaluate(tvar, ye, ts)
        if (np.isfinite(xs) & np.isfinite(ys)).sum() < 2:
            continue
        sampled.append({"label": label, "t": ts, "x": xs, "y": ys})
    out = curves_from_arrays(sympy.latex(tvar), sampled)
    if out:
        out["t"] = _clean(ts)
        for c in out["curves"]:
            c.pop("t", None)
    return out


def curves_from_arrays(tlabel, curves, xlabel="x", ylabel="y"):
    """curves: list of {"label", "t", "x", "y"[, "color"]} with numpy arrays -> a "curve" plot."""
    curves = [c for c in curves if (np.isfinite(c["x"]) & np.isfinite(c["y"])).sum() >= 2]
    if not curves:
        return None
    xr = _robust_range([c["x"] for c in curves])
    yr = _robust_range([c["y"] for c in curves])
    half = max(xr[1] - xr[0], yr[1] - yr[0]) / 2
    cx, cy = (xr[0] + xr[1]) / 2, (yr[0] + yr[1]) / 2
    out_curves = []
    for c in curves:
        xs, ys = np.array(c["x"], dtype=float), np.array(c["y"], dtype=float)
        # break the pen on jumps (asymptotes): a step longer than half the window
        jump = np.hypot(np.diff(xs), np.diff(ys)) > half
        xs[1:][jump] = np.nan
        entry = {"label": c.get("label", ""), "t": _clean(np.asarray(c["t"], dtype=float)), "x": _clean(xs), "y": _clean(ys)}
        if "color" in c:
            entry["color"] = c["color"]
        out_curves.append(entry)
    return {
        "type": "curve",
        "xlabel": xlabel, "ylabel": ylabel, "tlabel": tlabel,
        "xrange": [cx - half, cx + half],
        "yrange": [cy - half, cy + half],
        "curves": out_curves,
    }


def arrays_line_plot(xlabel, xs, series):
    """A line plot of sampled data: series = [(label, ys)]."""
    xs = np.asarray(xs, dtype=float)
    ys_list = [np.asarray(y, dtype=float) for _, y in series]
    yrange = _robust_range(ys_list)
    return {
        "type": "line",
        "xlabel": xlabel,
        "xrange": [float(xs[0]), float(xs[-1])],
        "yrange": yrange,
        "x": _clean(xs),
        "series": [{"label": label, "y": _clean(y)} for (label, _), y in zip(series, ys_list)],
    }


def surface_plot(xvar, yvar, expr, xrange=(-4, 4), yrange=(-4, 4), n=41):
    """z = f(x, y) sampled on an n × n grid, for the 3D view."""
    xs = np.linspace(float(xrange[0]), float(xrange[1]), n)
    ys = np.linspace(float(yrange[0]), float(yrange[1]), n)
    X, Y = np.meshgrid(xs, ys)
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        Z = _real(_vectorize([xvar, yvar], expr)(X, Y))
    finite = Z[np.isfinite(Z)]
    if finite.size < 4:
        return None
    lo, hi = float(np.percentile(finite, 1)), float(np.percentile(finite, 99))
    if hi - lo < 1e-12:
        lo, hi = lo - 1, hi + 1
    return {
        "type": "surface",
        "xlabel": sympy.latex(xvar), "ylabel": sympy.latex(yvar),
        "x": _clean(xs), "y": _clean(ys),
        "z": _clean(Z.ravel()),           # row j (fixed y) after row j − 1
        "zrange": [lo, hi],
    }


def parametric_surface(uvar, vvar, comps, urange, vrange, n=41):
    """(x(u, v), y(u, v), z(u, v)) sampled on an n × n grid: a mesh for the 3D view (equal aspect)."""
    us = np.linspace(float(urange[0]), float(urange[1]), n)
    vs = np.linspace(float(vrange[0]), float(vrange[1]), n)
    U, V = np.meshgrid(us, vs)
    arrays = []
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore")
        for c in comps:
            arrays.append(_real(_vectorize([uvar, vvar], c)(U, V)) * np.ones_like(U))
    Xa, Ya, Za = arrays
    ok = np.isfinite(Xa) & np.isfinite(Ya) & np.isfinite(Za)
    if ok.sum() < 4:
        return None
    rng = [[float(np.nanmin(a[ok])), float(np.nanmax(a[ok]))] for a in arrays]
    for r in rng:
        if r[1] - r[0] < 1e-12:
            r[0], r[1] = r[0] - 1, r[1] + 1
    for a in arrays:
        a[~ok] = np.nan
    return {
        "type": "surface", "mesh": True, "nu": n, "nv": n,
        "xlabel": "x", "ylabel": "y",
        "X": _clean(Xa.ravel()), "Y": _clean(Ya.ravel()), "z": _clean(Za.ravel()),
        "xrange": rng[0], "yrange": rng[1], "zrange": rng[2],
        "ulabel": sympy.latex(uvar), "vlabel": sympy.latex(vvar),
    }


def _round_levels(lo, hi, count=8):
    """About ``count`` round values strictly between lo and hi (steps of 1, 2, 2.5 or 5 times a power of ten)."""
    if not (math.isfinite(lo) and math.isfinite(hi)) or hi <= lo:
        return []
    raw = (hi - lo) / count
    p = 10 ** math.floor(math.log10(raw))
    step = next(m * p for m in (1, 2, 2.5, 5, 10) if m * p >= raw)
    first = math.floor(lo / step) + 1
    return [round(k * step, 12) for k in range(first, first + count + 2) if lo < k * step < hi]


def grid_plot(xvar, yvar, exprs, kind="density", xrange=(-4, 4), yrange=(-4, 4), n=110):
    """Sample f(x, y) on a grid.

    kind='density': one expression, colour map of its values.
    kind='implicit': one or more expressions whose zero contour is drawn.
    kind='region': one or more expressions; the region where all are positive is shaded (their minimum is sent).
    kind='contour': one expression; its level curves at round values ("levels") are drawn.
    """
    if not isinstance(exprs, (list, tuple)):
        exprs = [("", exprs)]
    xs = np.linspace(xrange[0], xrange[1], n)
    ys = np.linspace(yrange[0], yrange[1], n)
    X, Y = np.meshgrid(xs, ys)
    layers = []
    for label, expr in exprs:
        with warnings.catch_warnings(), np.errstate(all="ignore"):
            warnings.simplefilter("ignore")
            Z = _real(_vectorize([xvar, yvar], expr)(X, Y))
        finite = Z[np.isfinite(Z)]
        if finite.size == 0:
            continue
        layers.append({
            "label": label,
            "z": _clean(Z.ravel()),
            "zrange": [float(np.percentile(finite, 2)), float(np.percentile(finite, 98))],
        })
    if not layers:
        return None
    extra = {}
    if kind == "region" and len(layers) > 1:
        zs = [np.array([np.nan if v is None else v for v in layer["z"]], dtype=float) for layer in layers]
        Z = np.minimum.reduce(zs)
        finite = Z[np.isfinite(Z)]
        layers = [{"label": r",\quad ".join(layer["label"] for layer in layers), "z": _clean(Z),
                   "zrange": [float(np.percentile(finite, 2)), float(np.percentile(finite, 98))] if finite.size else [0.0, 1.0]}]
    if kind == "contour":
        lo, hi = layers[0]["zrange"]
        extra["levels"] = _round_levels(lo, hi)
    return {**extra,
        "type": kind,
        "xlabel": sympy.latex(xvar),
        "ylabel": sympy.latex(yvar),
        "xrange": [float(xrange[0]), float(xrange[1])],
        "yrange": [float(yrange[0]), float(yrange[1])],
        "nx": n, "ny": n,
        "layers": layers,
    }
