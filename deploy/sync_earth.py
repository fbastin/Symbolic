#!/usr/bin/env python3
"""Synchronise les données géographiques de Symbolic avec le projet Earth.

Earth (https://github.com/fbastin/Earth) est la source unique : pays, villes et capitales (Natural Earth,
GeoNames), population 1950-2050 et PIB par habitant (projet pib-mondial : ONU, Banque mondiale, FMI, OCDE),
indicateurs (Our World in Data), traits de côte et frontières. Ce script recopie ce dont Symbolic a besoin :

    symbolic/data/earth/population.json    copie exacte de data/population.json d'Earth
    symbolic/data/earth/indicateurs.json   copie exacte de data/indicateurs.json
    symbolic/data/earth/places.json        pays, et villes d'au moins 15 000 habitants (et capitales, y compris
                                           celles des territoires que liste symbolic/geo.py)
    symbolic/data/earth/meta.json          version d'Earth et empreinte de chaque fichier source
    symbolic/static/world.json             côtes et frontières simplifiées, pour la carte de l'interface

Usage :
    python3 deploy/sync_earth.py [DOSSIER_EARTH]           recopie (défaut : $EARTH_DIR, sinon ~/Earth)
    python3 deploy/sync_earth.py --check [DOSSIER_EARTH]   dit seulement si la copie est à jour (code 1 sinon)
"""

import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from symbolic.geo import CAPITALS, fold   # noqa: E402  (the capitals Symbolic needs, whatever their size)
OUT = os.path.join(ROOT, "symbolic", "data", "earth")
WORLD = os.path.join(ROOT, "symbolic", "static", "world.json")
SOURCES = ("pays.json", "places.json", "population.json", "indicateurs.json", "lines.json")
MIN_POP_K = 15            # villes gardées : au moins 15 000 habitants, plus toutes les capitales


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def earth_version(earth):
    """Commit et date du dépôt Earth (vides si ce n'est pas un dépôt git)."""
    try:
        out = subprocess.run(["git", "-C", earth, "log", "-1", "--format=%H %cI"], capture_output=True, text=True,
                             check=True, timeout=20).stdout.split()
        return {"commit": out[0], "date": out[1]}
    except (OSError, subprocess.SubprocessError, IndexError):
        return {"commit": "", "date": ""}


def simplify(line, tol):
    """Douglas-Peucker sur une liste plate [x0, y0, x1, y1, …] (entiers)."""
    pts = list(zip(line[0::2], line[1::2]))
    if len(pts) < 3:
        return pts
    keep = [False] * len(pts)
    keep[0] = keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop()
        (xa, ya), (xb, yb) = pts[a], pts[b]
        dx, dy = xb - xa, yb - ya
        norm = (dx * dx + dy * dy) ** 0.5
        best, idx = -1.0, -1
        for i in range(a + 1, b):
            x, y = pts[i]
            d = abs(dy * (x - xa) - dx * (y - ya)) / norm if norm else ((x - xa) ** 2 + (y - ya) ** 2) ** 0.5
            if d > best:
                best, idx = d, i
        if idx > 0 and best > tol:
            keep[idx] = True
            stack += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, keep) if k]


def world_lines(lines):
    """Côtes et frontières en dixièmes de degré, simplifiées à 0,08° près ; les très petites îles sont omises."""
    out = {}
    for key, tol, min_pts in (("coast", 8, 4), ("borders", 8, 2)):
        res = []
        for line in lines[key]:
            pts = simplify(line, tol)
            if len(pts) < min_pts:
                continue
            xs = [p[0] for p in pts]
            ys = [p[1] for p in pts]
            if key == "coast" and max(xs) - min(xs) < 20 and max(ys) - min(ys) < 20:
                continue                                   # moins de 0,2° : invisible sur la carte
            flat = []
            for x, y in pts:
                flat += [round(x / 10), round(y / 10)]
            res.append(flat)
        out[key] = res
    return out


def places(earth):
    pays = json.load(open(os.path.join(earth, "data", "pays.json"), encoding="utf-8"))
    pl = json.load(open(os.path.join(earth, "data", "places.json"), encoding="utf-8"))
    if len(pays) != len(pl["countries"]) or any(a[1] != b[0] for a, b in zip(pays, pl["countries"])):
        raise SystemExit("pays.json et places.json d'Earth ne sont plus alignés : à revoir.")
    # [code ISO, nom fr, nom en, latitude, longitude, taille en degrés]
    countries = [[p[0], p[1], p[2], p[3], p[4], p[5]] for p in pays]
    keep = {(iso, fold(name)) for iso, caps in CAPITALS.items() for name, _role in caps}
    cities, used = [], {}
    for c in pl["cities"]:
        fr, en, country, lat, lon, pop, _rank, cap, adm = c
        if pop < MIN_POP_K and not cap and (pays[country][0], fold(fr)) not in keep:
            continue
        if adm >= 0 and adm not in used:
            used[adm] = len(used)
        # [nom fr, nom en si différent, indice du pays, latitude, longitude, population (milliers), capitale, indice de la région]
        cities.append([fr, en, country, lat, lon, pop, cap, used.get(adm, -1)])
    admins = [None] * len(used)
    for old, new in used.items():
        admins[new] = pl["admins"][old]
    return {"countries": countries, "admins": admins, "cities": cities}


def main(argv):
    check = "--check" in argv
    args = [a for a in argv if a != "--check"]
    earth = os.path.abspath(os.path.expanduser(args[0] if args else os.environ.get("EARTH_DIR", "~/Earth")))
    data = os.path.join(earth, "data")
    missing = [f for f in SOURCES if not os.path.exists(os.path.join(data, f))]
    if missing:
        print(f"Earth introuvable ou incomplet dans {earth} (manque : {', '.join(missing)}).", file=sys.stderr)
        return 2
    sums = {f: sha256(os.path.join(data, f)) for f in SOURCES}
    meta_path = os.path.join(OUT, "meta.json")
    if check:
        try:
            meta = json.load(open(meta_path, encoding="utf-8"))
        except OSError:
            print("Aucune copie des données d'Earth : lancer deploy/sync_earth.py.")
            return 1
        stale = [f for f in SOURCES if meta.get("files", {}).get(f) != sums[f]]
        if stale:
            print("Données d'Earth modifiées depuis la dernière synchronisation : " + ", ".join(stale)
                  + ". Lancer deploy/sync_earth.py.")
            return 1
        print(f"Données d'Earth à jour (commit {meta.get('earth', {}).get('commit', '?')[:7]}).")
        return 0

    os.makedirs(OUT, exist_ok=True)
    for f in ("population.json", "indicateurs.json"):
        shutil.copyfile(os.path.join(data, f), os.path.join(OUT, f))
    with open(os.path.join(OUT, "places.json"), "w", encoding="utf-8") as f:
        json.dump(places(earth), f, ensure_ascii=False, separators=(",", ":"))
    lines = json.load(open(os.path.join(data, "lines.json"), encoding="utf-8"))
    with open(WORLD, "w", encoding="utf-8") as f:
        json.dump(world_lines(lines), f, separators=(",", ":"))
    meta = {"earth": earth_version(earth), "files": sums, "min_city_population": MIN_POP_K * 1000,
            "synchronised": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    sizes = {p: os.path.getsize(p) for p in [os.path.join(OUT, n) for n in sorted(os.listdir(OUT))] + [WORLD]}
    for p, s in sizes.items():
        print(f"  {os.path.relpath(p, ROOT):40s} {s / 1024:8.0f} Ko")
    print(f"Synchronisé avec Earth {meta['earth']['commit'][:7]} ({meta['earth']['date']}).")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
