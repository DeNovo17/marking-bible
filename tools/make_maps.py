#!/usr/bin/env python3
"""Build the app's Bible maps.

  python3 tools/make_maps.py <Bible-Geocoding-Data checkout> <folder with Natural Earth GeoJSON>

Places: OpenBible.info's Bible Geocoding Data (CC BY 4.0), https://github.com/openbibleinfo/Bible-Geocoding-Data
Base map: Natural Earth (public domain): ne_10m_land, ne_10m_lakes, ne_10m_rivers_lake_centerlines, ne_50m_admin_0_boundary_lines_land

Writes web/data/maps/base.json   {"w", "h", "lon0", "lat0", "k", "land", "lakes", "rivers", "borders"}  (SVG path data, map units)
   and web/data/maps/places.json {"p": [[name, x, y, type, conf, note], ...], "v": {"<verse key>": [place index, ...]}}
Map units: x = (lon - LON0) * cos(32°) * K, y = (LAT0 - lat) * K (a plain projection that keeps shapes right around Israel).
"""
import json, math, os, re, sys

LON0, LON1, LAT0, LAT1 = -10.0, 62.0, 47.0, 8.0     # west, east, north, south
K = 100.0                                            # map units per degree of latitude
CX = math.cos(math.radians(32))
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web", "data", "maps")
OSIS = ("Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan "
        "Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess "
        "1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev").split()


def proj(lon, lat):
    return ((lon - LON0) * CX * K, (LAT0 - lat) * K)


def clip(ring, closed):
    """Sutherland–Hodgman against the map's box (for polygons); lines are cut where they leave it."""
    if not closed:
        out, cur = [], []
        for p in ring:
            if LON0 <= p[0] <= LON1 and LAT1 <= p[1] <= LAT0: cur.append(p)
            elif cur: out.append(cur); cur = []
        if cur: out.append(cur)
        return out
    def cut(pts, inside, inter):
        res = []
        for i, p in enumerate(pts):
            q = pts[i - 1]
            if inside(p):
                if not inside(q): res.append(inter(q, p))
                res.append(p)
            elif inside(q): res.append(inter(q, p))
        return res
    def ix(q, p, x): t = (x - q[0]) / (p[0] - q[0]); return [x, q[1] + t * (p[1] - q[1])]
    def iy(q, p, y): t = (y - q[1]) / (p[1] - q[1]); return [q[0] + t * (p[0] - q[0]), y]
    pts = ring
    for inside, inter in ((lambda p: p[0] >= LON0, lambda q, p: ix(q, p, LON0)), (lambda p: p[0] <= LON1, lambda q, p: ix(q, p, LON1)),
                          (lambda p: p[1] >= LAT1, lambda q, p: iy(q, p, LAT1)), (lambda p: p[1] <= LAT0, lambda q, p: iy(q, p, LAT0))):
        if not pts: break
        pts = cut(pts, inside, inter)
    return [pts] if len(pts) >= 3 else []


def simplify(pts, tol):
    """Douglas–Peucker. A closed ring (first point = last) is split at its farthest point first."""
    if len(pts) < 3: return pts
    if pts[0] == pts[-1]:
        m = max(range(len(pts)), key=lambda i: math.hypot(pts[i][0] - pts[0][0], pts[i][1] - pts[0][1]))
        if 0 < m < len(pts) - 1: return simplify(pts[:m + 1], tol)[:-1] + simplify(pts[m:], tol)
    keep = [False] * len(pts); keep[0] = keep[-1] = True; stack = [(0, len(pts) - 1)]
    while stack:
        a, b = stack.pop(); (x1, y1), (x2, y2) = pts[a], pts[b]; dx, dy = x2 - x1, y2 - y1; n = math.hypot(dx, dy) or 1e-9
        best, bi = 0, -1
        for i in range(a + 1, b):
            d = abs(dy * pts[i][0] - dx * pts[i][1] + x2 * y1 - y2 * x1) / n
            if d > best: best, bi = d, i
        if best > tol: keep[bi] = True; stack += [(a, bi), (bi, b)]
    return [p for p, k in zip(pts, keep) if k]


def path(rings, closed, tol):
    d = []
    for ring in rings:
        for part in clip(ring, closed):
            pts = simplify([proj(*p[:2]) for p in part], tol)
            pts = [(round(x), round(y)) for x, y in pts]
            pts = [p for i, p in enumerate(pts) if i == 0 or p != pts[i - 1]]
            if len(pts) < (3 if closed else 2): continue
            s = f"M{pts[0][0]} {pts[0][1]}" + "".join(f"l{x - px} {y - py}" for (px, py), (x, y) in zip(pts, pts[1:]))
            d.append(s + ("z" if closed else ""))
    return "".join(d)


def rings_of(geom):
    t, c = geom["type"], geom["coordinates"]
    if t == "Polygon": return c
    if t == "MultiPolygon": return [r for poly in c for r in poly]
    if t == "LineString": return [c]
    if t == "MultiLineString": return c
    return []


def layer(fn, closed, tol, keep=lambda f: True):
    d = json.load(open(fn))
    return path([r for f in d["features"] if f.get("geometry") and keep(f) for r in rings_of(f["geometry"])], closed, tol)


def strip(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def build(geo, ne):
    os.makedirs(OUT, exist_ok=True)
    w, h = proj(LON1, LAT1)
    base = {"w": round(w), "h": round(h), "lon0": LON0, "lat0": LAT0, "k": K, "cx": round(CX, 6),
            "land": layer(os.path.join(ne, "ne_10m_land.geojson"), True, 1.2),
            "lakes": layer(os.path.join(ne, "ne_10m_lakes.geojson"), True, .6, lambda f: (f["properties"].get("scalerank") or 0) <= 9),
            "rivers": layer(os.path.join(ne, "ne_10m_rivers_lake_centerlines.geojson"), False, .8, lambda f: (f["properties"].get("scalerank") or 0) <= 10),
            "borders": layer(os.path.join(ne, "ne_50m_admin_0_boundary_lines_land.geojson"), False, 1.5)}
    json.dump(base, open(os.path.join(OUT, "base.json"), "w"), separators=(",", ":"))
    print("base", {k: len(v) for k, v in base.items() if isinstance(v, str)})

    places, verses = [], {}
    for line in open(os.path.join(geo, "data", "ancient.jsonl")):
        r = json.loads(line)
        best = None
        for idn in r.get("identifications") or []:
            sc = (idn.get("score") or {}).get("time_total", 0)
            res = next((x for x in idn.get("resolutions") or [] if x.get("lonlat")), None)
            if res and (best is None or sc > best[0]): best = (sc, idn, res)
        if not best: continue
        sc, idn, res = best
        lon, lat = map(float, res["lonlat"].split(","))
        if not (LON0 <= lon <= LON1 and LAT1 <= lat <= LAT0): continue
        conf = 3 if sc >= 700 else 2 if sc >= 400 else 1 if sc >= 200 else 0     # certain, likely, possible, uncertain
        typ = (r.get("types") or ["place"])[0]
        note = strip(idn.get("description"))
        mod = idn.get("modifier")
        if mod == "near": note = "near " + note
        elif mod == "along": note = "along " + note
        x, y = proj(lon, lat)
        i = len(places)
        places.append([r["friendly_id"], round(x, 1), round(y, 1), typ, conf, note if note and note != r["friendly_id"] else ""])
        for v in r.get("verses") or []:
            m = re.match(r"([1-3]?[A-Za-z]+)\.(\d+)\.(\d+)", v.get("osis", ""))
            if m and m[1] in OSIS:
                k = (OSIS.index(m[1]) + 1) * 1000000 + int(m[2]) * 1000 + int(m[3])
                verses.setdefault(str(k), []).append(i)
    json.dump({"p": places, "v": verses}, open(os.path.join(OUT, "places.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(places), "places,", len(verses), "verses", os.path.getsize(os.path.join(OUT, "places.json")) // 1000, "KB;",
          "base", os.path.getsize(os.path.join(OUT, "base.json")) // 1000, "KB")


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
