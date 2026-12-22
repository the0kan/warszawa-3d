"""Transfer the CityGML surface graph onto current, compatible OSM boundaries."""

import hashlib
import json
import math
import sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import shapely as sh
from match import METER, OUTPUT, PM, SCRATCH, SURVEY, pack, unpack


class Mismatch(Exception):
    """The current footprint cannot be substituted without changing the survey topology."""


def pairs(seq):
    return zip(seq, seq[1:] + seq[:1])


def signed(poly):
    return sum(a[0] * b[1] - a[1] * b[0] for a, b in pairs(poly))


def fractions(ring):
    a = np.asarray(ring)
    lengths = np.linalg.norm(np.roll(a, -1, axis=0) - a, axis=1)
    if np.min(lengths) < 0.01:
        raise Mismatch("degenerate perimeter")
    return np.r_[0, np.cumsum(lengths)]


def interpolate(a, b, f):
    return tuple(round(u + (v - u) * f, 3) for u, v in zip(a, b))


def register(footprint, current, faces):
    # Shared 3D face edges retain a single pair of horizontal coordinates,
    # even where two roof terraces have different heights.
    counts = Counter()
    for face in faces:
        for a, b in pairs(face):
            u, v = tuple(a[:2]), tuple(b[:2])
            counts[(u, v) if u < v else (v, u)] += 1
    rim = defaultdict(list)
    for (u, v), n in counts.items():
        if n > 2:
            raise Mismatch("non-manifold edge")
        if n == 1:
            rim[u].append(v)
            rim[v].append(u)
    if not rim or any(len(adj) != 2 for adj in rim.values()):
        raise Mismatch("irregular rim")
    source = [next(iter(rim))]
    while len(source) <= len(rim):
        a, b = rim[source[-1]]
        nxt = b if len(source) > 1 and a == source[-2] else a
        if nxt == source[0]:
            break
        source.append(nxt)
    if len(source) != len(rim):
        raise Mismatch("separate rims")
    if signed(source) < 0:
        source.reverse()
    target = list(map(tuple, current))
    if signed(target) < 0:
        target.reverse()
    m, n = len(source), len(target)
    # Match mutually closest old and new corners. Breaks in the edge graph
    # (gables, hips, dormers) are mapped along the matched exterior edges.
    base_vertices = {tuple(p) for p in footprint}
    anchor_indices = [i for i, p in enumerate(source) if p in base_vertices]
    if len(anchor_indices) < 3:
        raise Mismatch("no reference corners")
    a = np.asarray(source)
    c = np.asarray(target, dtype=float)
    shift = np.array(sh.Polygon(c).centroid.coords[0]) - np.array(
        sh.Polygon(a).centroid.coords[0]
    )
    diff = a[anchor_indices, None, :] + shift - c[None, :, :]
    d2 = (diff * diff).sum(axis=2)
    back = d2.argmin(axis=0)
    anchors = [
        (anchor_indices[k], int(t))
        for k, t in enumerate(d2.argmin(axis=1))
        if back[t] == k and d2[k, t] < (1.6 / METER) ** 2
    ]
    if len(anchors) < 3:
        raise Mismatch("corner mismatch")
    if sum((q[1] - p[1]) % n for p, q in pairs(anchors)) != n:
        raise Mismatch("inverted corners")
    s, t = anchors[0]
    source = source[s:] + source[:s]
    target = target[t:] + target[:t]
    anchors = [(i - s, (j - t) % n) for i, j in anchors] + [(m, n)]
    src_len = fractions(source)
    dst_len = fractions(target)
    ii, jj = zip(*anchors)
    mapped = np.interp(src_len, src_len[list(ii)], dst_len[list(jj)])
    # Insert any additional current footprint vertices in the respective survey edge.
    xy = {}
    splits = {}
    for i, (u, v) in enumerate(pairs(source)):
        s0, s1 = mapped[i : i + 2]
        j = int(np.searchsorted(dst_len, s0, side="right")) - 1
        f = (s0 - dst_len[j]) / (dst_len[j + 1] - dst_len[j])
        xy[u] = interpolate(target[j], target[(j + 1) % n], f)
        if math.dist(xy[u], u) > 2.25 / METER:
            raise Mismatch("corner moved too far")
        extra = []
        for k in range(j + 1, n):
            if dst_len[k] >= s1:
                break
            extra.append((target[k], (dst_len[k] - s0) / (s1 - s0)))
        if extra:
            splits[u, v] = extra
            splits[v, u] = [(p, 1 - f) for p, f in reversed(extra)]
    src_pts = np.array(source)
    uv_delta = np.array([xy[u] for u in source]) - src_pts
    altered = []
    for f in faces:
        updated = []
        for a, b in pairs(f):
            p, q = tuple(a[:2]), tuple(b[:2])
            if p not in xy:
                # Carry nearby seams with the walls while sharing the same ridge node.
                d = src_pts - p
                w = 1 / np.maximum((d * d).sum(axis=1), 0.01)
                xy[p] = tuple(np.round(p + (w @ uv_delta) / w.sum(), 3).tolist())
            updated.append((xy[p], int(a[2])))
            for pos, frac in splits.get((p, q), ()):
                updated.append((pos, round(a[2] + (b[2] - a[2]) * frac)))
        altered.append(updated)
    return altered


def quant(v):
    return int(v) if int(v) == v else v


def transform(entry):
    tgt = entry[5]
    rise, base, faces = entry[-3:]
    faces = register(base, tgt, faces)
    # Reject folds, slivers, self intersections and surfaces that lose adjacency.
    polys = [sh.Polygon([u for u, z in f]) for f in faces]
    if not sh.is_valid(polys).all():
        raise Mismatch("invalid face")
    if sh.area(polys).min() < 0.08:
        raise Mismatch("sliver")
    if not sh.coverage_is_valid(polys):
        raise Mismatch("overlap after registration")
    footprint = sh.Polygon(tgt)
    total = sh.coverage_union_all(polys)
    if not total.is_valid or total.geom_type != "Polygon":
        raise Mismatch("disconnected faces")
    if sh.symmetric_difference(total, footprint).area > footprint.area * 0.00012:
        raise Mismatch("footprint deviation")
    edges = defaultdict(list)
    roof = []
    walls = []
    for f, poly in zip(faces, polys):
        drop = dict(f)
        if len(drop) != len(f):
            raise Mismatch("collapsed edge")
        for (u, zu), (v, zv) in pairs(f):
            if u > v:
                u, v, zu, zv = v, u, zv, zu
            edges[u, v].append((zu, zv))
        # GEOS constrained triangulation retains the eave breaks of concave faces.
        triangles = sh.constrained_delaunay_triangles(poly)
        for pts in sh.get_coordinates(triangles).reshape(-1, 4, 2):
            a, b, c = map(tuple, pts[:3].tolist())
            area = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
            if abs(area) < 0.001:
                raise Mismatch("collapsed triangle")
            if area > 0:
                b, c = c, b
            for p in (a, b, c):
                roof.extend((quant(p[0]), quant(p[1]), drop[p]))

    def add_strip(u, v, top, bottom):
        a, b = top
        c, d = bottom
        u = tuple(map(quant, u))
        v = tuple(map(quant, v))
        if a != c:
            walls.extend([*u, a, *v, b, *u, c])
        if b != d:
            walls.extend([*u, c, *v, b, *v, d])

    for (u, v), profiles in edges.items():
        if len(profiles) > 2:
            raise Mismatch("duplicate edge")
        a, b = profiles[0]
        c, d = profiles[1] if len(profiles) > 1 else (rise, rise)
        if a == c and b == d:
            continue
        if (a - c) * (b - d) < 0:
            # Crossing profile endpoints imply a local height reversal.
            k = (c - a) / (b - a - d + c)
            w = interpolate(u, v, k)
            if w == u or w == v:
                raise Mismatch("collapsed crossing")
            z = round(a + (b - a) * k)
            add_strip(u, w, (a, z), (c, z))
            add_strip(w, v, (z, b), (z, d))
        else:
            add_strip(u, v, (a, b), (c, d))
    if not roof or not walls:
        raise Mismatch("incomplete mesh")
    return [rise, roof, walls]


def bake(path):
    counts = Counter()
    tiles = defaultdict(dict)
    for entry in unpack(path):
        i, j, oid, _, src, _, yr, typ = entry[:8]
        try:
            mesh = transform(entry)
        except Mismatch as e:
            counts[str(e)] += 1
            continue
        except sh.errors.GEOSException:
            counts["GEOS error"] += 1
            continue
        tiles[i, j][oid] = mesh
        counts[typ] += 1
        counts[src] += 1
        counts["accepted"] += 1
        counts["year" + str(yr)] += 1
        counts["roof triangles"] += len(mesh[1]) // 9
        counts["fascia triangles"] += len(mesh[2]) // 9
    return counts, tiles


def run():
    rows = Counter()
    merged = defaultdict(dict)
    sheets = sorted((SCRATCH / "candidates").glob("*.json.gz"))
    if "--sample" in sys.argv:
        sheets = sheets[::12]
    if not sheets:
        raise ValueError("Run scripts/roofmesh/match.py first.")
    with ProcessPoolExecutor(4) as pool:
        for n, (counts, tiles) in enumerate(pool.map(bake, sheets)):
            for tile, meshes in tiles.items():
                duplicates = meshes.keys() & merged[tile].keys()
                if duplicates:
                    raise ValueError("Ambiguous building associations")
                merged[tile].update(meshes)
            rows.update(counts)
            if n % 20 == 0:
                print(n + 1, len(sheets), rows["accepted"], flush=True)
    print(rows, flush=True)
    if "--sample" in sys.argv:
        return
    keys = []
    for (i, j), meshes in sorted(merged.items()):
        keys.append(f"{i}/{j}")
        pack(OUTPUT / str(i) / f"{j}.json.gz", meshes)
    manifest = {
        "tiles": keys,
        "buildings": rows["accepted"],
        "roofTriangles": rows["roof triangles"],
        "fasciaTriangles": rows["fascia triangles"],
        "source": "GUGiK Warsaw LoD2, 2017 release",
        "survey": 2012,
        "footprints": "© OpenStreetMap contributors, Geofabrik 2026-12-21",
        "license": "ODbL-1.0",
        "zoom": 15,
        "extent": 8192,
        "sourceSha256": hashlib.sha256(SURVEY.read_bytes()).hexdigest(),
        "archiveSha256": hashlib.sha256(PM.read_bytes()).hexdigest(),
    }
    assert rows["year2012"] == rows["accepted"]
    (OUTPUT / "index.json").write_text(
        json.dumps(manifest, separators=(",", ":"), ensure_ascii=False) + "\n"
    )
    print(len(keys), "tiles")


if __name__ == "__main__":
    run()
