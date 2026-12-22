"""Reproject full, unclipped geometries onto neat integer MVT coordinates at z15.
Features retain one owning tile to avoid guard-band seams in the camera renderer.
"""

import pickle
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import monotonic

import numpy as np
import shapely as sh

from associations import load

TILE = 8192
ZOOM = 15
L = TILE * 2**ZOOM


def project(co):
    lon, lat = co.T
    return np.column_stack(
        (
            (lon + 180) * (L / 360.0),
            (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) * (0.5 * L),
        )
    )


def store(path):
    out = defaultdict(list)
    _group, hidden, special = load(Path("stage/grouping.pkl"))
    road = path.name.startswith("r")
    records = load(path)
    if not road:
        records = [
            (i, special.get(i, w), t)
            for i, w, t in records
            if i not in hidden and t.get("building") != "no"
        ]
    geom = sh.transform(sh.from_wkb([w for i, w, t in records]), project)
    if not road:
        invalid = ~sh.is_valid(geom)
        geom[invalid] = sh.make_valid(geom[invalid])
        geom = sh.set_precision(geom, grid_size=1)
        geom = sh.orient_polygons(geom, exterior_cw=False)
    else:
        geom = sh.set_precision(geom, grid_size=1)
    coords, _ix = sh.get_coordinates(geom, return_index=True)
    coords = coords.astype(np.int32)
    singles = sh.get_num_geometries(geom) == 1
    starts = np.r_[0, np.cumsum(sh.get_num_coordinates(geom))]
    # A building consisting of one simple outer ring can go straight into an MVT.
    if not road:
        simple = (
            singles
            & (sh.get_num_interior_rings(sh.get_geometry(geom, 0)) == 0)
            & (sh.get_type_id(geom) != 7)
        )

    def add(i, t, rr):
        if not rr or not rr[0]:
            return
        x, y = rr[0][len(rr[0]) // 2]
        x //= TILE
        y //= TILE
        out[(x // 8, y // 8)].append((x, y, i, rr, t))

    xy = coords.tolist()
    for j, (oid, _, tags) in enumerate(records):
        pts = xy[starts[j] : starts[j + 1]]
        if len(pts) < 2:
            continue
        if road:
            # Break very long roads into independently streamable spans.
            p = pts[:1]
            for pt in pts[1:]:
                x, y = p[-1]
                dx = pt[0] - x
                dy = pt[1] - y
                n = max(abs(dx), abs(dy)) // 6000 + 1
                for m in range(1, n + 1):
                    q = [round(x + dx * m / n), round(y + dy * m / n)] if m < n else pt
                    if (
                        max(abs(q[0] - p[0][0]), abs(q[1] - p[0][1])) >= TILE
                        and len(p) > 1
                    ):
                        add(oid, tags, [p])
                        p = p[-1:]
                    p.append(q)
            if len(p) > 1:
                add(oid, tags, [p])
        elif simple[j]:
            add(oid, tags, [pts[:-1]])
        else:
            rr = []
            for polygon in sh.get_parts(sh.get_parts(geom[j])):
                if polygon.geom_type != "Polygon":
                    continue
                for ring in sh.get_rings(polygon):
                    rr.append(sh.get_coordinates(ring).astype(np.int32).tolist()[:-1])
            add(oid, tags, rr)
    for (x, y), rows in out.items():
        d = Path("parts") / f"{x}_{y}"
        d.mkdir(parents=True, exist_ok=True)
        (d / path.name).write_bytes(pickle.dumps(rows, protocol=5))
    return path.name, len(records)


if __name__ == "__main__":
    t = monotonic()
    with ProcessPoolExecutor(4) as pool:
        for i in pool.map(store, sorted(Path("stage").glob("[br][0-9]*.pkl"))):
            print(i, round(monotonic() - t, 1), flush=True)
