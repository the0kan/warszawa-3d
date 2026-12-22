"""Conservatively transfer measuredHeight from 2024 GUGiK BDOT10k / ALS.
Only use matches close in position and area. Never transfer to isolated tower
parts, never override explicit OSM heights, never create stale structures.
"""

import pickle
import re
import sys
import time
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyproj
import shapely as sh

from associations import load
from fetch import districts
from partition import TILE, ZOOM

M_TO_PIXEL = (1 << ZOOM) * TILE / 40075016.68557849


def to_pixels(co):
    x, y = co.T
    return np.column_stack(
        (
            x * M_TO_PIXEL + TILE * (1 << ZOOM) / 2,
            -y * M_TO_PIXEL + TILE * (1 << ZOOM) / 2,
        )
    )


def convert(i):
    path = Path(f"gugik/{i}.zip")
    out = Path(f"survey/{i}.pkl")
    if out.exists():
        return (i, "cached")
    if not zipfile.is_zipfile(path):
        return (i, "unavailable")
    trans = pyproj.Transformer.from_crs(2180, 3857, always_xy=True).transform

    def proj(co):
        return to_pixels(np.column_stack(trans(*co.T)))

    with zipfile.ZipFile(path) as z:
        heights = []
        polygons = []
        years = []
        for fname in z.namelist():
            if not fname.endswith(".gml"):
                continue
            members = z.read(fname).split(b"<bldg:Building ")[1:]
            for text in members:
                if b"<bldg:measuredHeight" not in text:
                    continue
                h = float(
                    text.split(b"<bldg:measuredHeight", 1)[1]
                    .split(b">", 1)[1]
                    .split(b"<", 1)[0]
                )
                if not 1.5 <= h < 279:
                    continue
                year = re.search(
                    rb'aktZrodla">\s*<gen:value>([12][0-9]{3})', text[:1200]
                )
                first = text.split(b"<gml:posList>", 1)[1].split(b"</gml:posList>", 1)[
                    0
                ]
                coords = np.fromstring(first, sep=" ").reshape(-1, 3)
                if len(coords) < 4 or np.ptp(coords[:, 2]) > 0.01:
                    continue
                heights.append(h)
                years.append(int(year[1]) if year else 0)
                polygons.append(coords[:, :2])
        lens = np.array([len(p) for p in polygons])
        loc = np.concatenate(polygons)
        index = np.repeat(np.arange(len(polygons)), lens)
        pol = sh.polygons(sh.linearrings(proj(loc), indices=index))
        valid = sh.is_valid(pol)
        out.write_bytes(
            pickle.dumps(
                (
                    sh.to_wkb(pol[valid]),
                    np.array(heights)[valid],
                    np.array(years)[valid],
                ),
                protocol=5,
            )
        )
    return (i, len(pol), int(valid.sum()), Counter(years).most_common(3))


def ingest():
    survey = sorted(Path("survey").glob("14*.pkl"))
    if not survey:
        raise RuntimeError("No GUGiK records")
    raw, h, years = map(np.concatenate, zip(*[load(f) for f in survey]))
    footprint = sh.from_wkb(raw)
    pts = sh.centroid(footprint)
    xy = sh.get_coordinates(pts)
    clusters = np.floor_divide(xy.astype(np.int64), TILE * 8)
    block = clusters[:, 0] * 10000 + clusters[:, 1]
    order = np.argsort(block)
    lookup = {
        int(b): a
        for b, a in zip(
            np.unique(block),
            np.split(order, np.unique(block[order], return_index=True)[1][1:]),
        )
    }
    print(
        "Parsed",
        len(footprint),
        "public LoD1 buildings in",
        len(lookup),
        "blocks",
        flush=True,
    )
    for d in Path("parts").iterdir():
        cp = Path("survey") / ("s" + d.name + ".pkl")
        x, y = map(int, d.name.split("_"))
        own = x * 10000 + y
        adj = [
            lookup[k]
            for k in (own + u * 10000 + v for u in (-1, 0, 1) for v in (-1, 0, 1))
            if k in lookup
        ]
        if not adj:
            if cp.exists():
                cp.unlink()
            continue
        take = np.concatenate(adj)
        coord = xy[take] / (TILE * 8)
        keep = np.logical_and(
            np.abs(coord[:, 0] - x - 0.5) < 0.63, np.abs(coord[:, 1] - y - 0.5) < 0.63
        )
        take = take[keep]
        if len(take):
            cp.write_bytes(pickle.dumps((raw[take], h[take], years[take]), protocol=5))


def block_match(d):
    cp = Path("survey") / ("s" + d.name + ".pkl")
    result = Path("heights") / (d.name + ".pkl")
    if not cp.exists():
        if result.exists():
            result.unlink()
        return 0
    raw, h, years = load(cp)
    geoms = sh.from_wkb(raw)
    spatial = sh.STRtree(geoms)
    records = [
        (i, rings[0])
        for path in d.glob("b*.pkl")
        for x, y, i, rings, t in load(path)
        if len(rings[0]) >= 3
        and not (
            "building:part" in t
            or "height" in t
            or "building:height" in t
            or "min_height" in t
            or "building:min_level" in t
        )
    ]
    if not records:
        return 0
    ids, rings = zip(*records)
    rings = np.array(
        sh.polygons(
            sh.linearrings(
                np.concatenate(rings),
                indices=np.repeat(np.arange(len(rings)), list(map(len, rings))),
            )
        )
    )
    ok = sh.is_valid(rings)
    rings = rings[ok]
    ids = np.array(ids)[ok]
    a, b = spatial.query(sh.point_on_surface(rings), predicate="within")
    osm = sh.area(rings[a])
    als = sh.area(geoms[b])
    good = (osm > 0.38 * als) & (als > 0.38 * osm)
    a = a[good]
    b = b[good]
    # Require footprint overlap on both datasets to suppress false matches across buildings.
    both_area = sh.area(sh.intersection(rings[a], geoms[b]))
    overlap = both_area / np.maximum(sh.area(rings[a]), sh.area(geoms[b]))
    good = overlap > 0.57
    a = a[good]
    b = b[good]
    order = np.argsort(overlap[good])
    hs = {int(ids[u]): (float(h[v]), int(years[v])) for u, v in zip(a[order], b[order])}
    result.write_bytes(pickle.dumps(hs, protocol=5))
    return len(hs)


if __name__ == "__main__":
    Path("survey").mkdir(exist_ok=True)
    Path("heights").mkdir(exist_ok=True)
    t0 = time.monotonic()
    with ProcessPoolExecutor(5) as pool:
        for i in pool.map(convert, districts):
            print(round(time.monotonic() - t0, 1), i, flush=True)
    if "parse" not in sys.argv:
        ingest()
        with ProcessPoolExecutor(5) as pool:
            matches = sum(pool.map(block_match, sorted(Path("parts").iterdir())))
        print(matches, "matches in", round(time.monotonic() - t0, 1), "seconds")
