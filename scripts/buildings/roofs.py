"""Use Warsaw's older LoD2 classes only as roof hints on recent matching buildings."""

import functools
import operator
import pickle
import re
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pyproj
import shapely as sh

from associations import load
from height import TILE, to_pixels

TYPE = {
    1000: "flat",
    1010: "skillion",
    1030: "gabled",
    1040: "hipped",
    1070: "pyramidal",
}


def parse(paths):
    with zipfile.ZipFile("gugik/lod2.zip") as z:
        records = []
        for path in paths:
            for m in z.read(path).split(b"<bldg:Building ")[1:]:
                found = re.search(rb"<bldg:roofType>(\d+)</bldg:roofType>", m[:2000])
                if not found:
                    continue
                code = int(found[1])
                shape = TYPE.get(code)
                if not shape:
                    continue
                year = re.search(rb'aktZrodla">\s*<gen:value>([12][0-9]{3})', m[:1800])
                if not year:
                    continue
                base = m.partition(b"<bldg:GroundSurface ")[2].partition(
                    b"</bldg:GroundSurface>"
                )[0]
                coords = re.findall(
                    rb"<gml:pos[^>]*>([^<]+)</gml:pos>",
                    base.partition(b"</gml:exterior>")[0],
                )
                if len(coords) < 4:
                    continue
                ground = np.fromstring(b" ".join(coords), sep=" ").reshape(-1, 3)
                roofz = []
                for rr in m.split(b"<bldg:RoofSurface ")[1:]:
                    roofz.extend(
                        float(v)
                        for v in re.findall(
                            rb"<gml:pos[^>]*>[^<]+ ([0-9.]+)</gml:pos>",
                            rr.partition(b"</bldg:RoofSurface>")[0],
                        )
                    )
                if not roofz:
                    continue
                base_z = min(ground[:, 2])
                lo, hi = min(roofz) - base_z, max(roofz) - base_z
                if lo < 1.6 or hi > 48:
                    continue
                rise = hi - lo
                if rise > min(9, hi * 0.65):
                    continue
                if shape == "flat":
                    if rise > 1.3:
                        continue
                    rise = 0.0
                elif rise < 0.7:
                    continue
                records.append(
                    (
                        ground[:, :2],
                        (
                            shape,
                            round(rise, 2),
                            round(lo, 2),
                            round(hi, 2),
                            int(year[1]),
                        ),
                    )
                )
        return records


def ingest():
    with zipfile.ZipFile("gugik/lod2.zip") as z:
        files = [n for n in z.namelist() if n.endswith("gml")]
    with ProcessPoolExecutor(5) as pool:
        records = functools.reduce(
            operator.iadd, pool.map(parse, [files[idx::12] for idx in range(12)]), []
        )
    coords, info = zip(*records)
    trans = pyproj.Transformer.from_crs(2180, 3857, always_xy=True).transform
    lengths = list(map(len, coords))
    xy = to_pixels(np.column_stack(trans(*np.concatenate(coords).T)))
    geoms = sh.polygons(
        sh.linearrings(xy, indices=np.repeat(np.arange(len(coords)), lengths))
    )
    ok = sh.is_valid(geoms)
    geoms = geoms[ok]
    info = [t for t, q in zip(info, ok) if q]
    print(
        "LoD2 records",
        len(info),
        Counter(a[0] for a in info),
        Counter(a[-1] for a in info),
        flush=True,
    )
    Path("survey/roofs.pkl").write_bytes(
        pickle.dumps((sh.to_wkb(geoms), info), protocol=5)
    )


def run():
    if not Path("survey/roofs.pkl").exists():
        ingest()
    wkb, info = load(Path("survey/roofs.pkl"))
    geoms = sh.from_wkb(wkb)
    index = sh.STRtree(geoms)
    out = {}
    allmatches = Counter()
    for d in sorted(Path("parts").iterdir()):
        x, y = np.array(list(map(int, d.name.split("_")))) * 8 * TILE
        key = sh.box(x - TILE, y - TILE, x + 9 * TILE, y + 9 * TILE)
        if not len(index.query(key)):
            continue
        hp = Path("heights") / (d.name + ".pkl")
        if not hp.exists():
            continue
        heights = load(hp)
        records = [
            (i, rings[0])
            for path in d.glob("b*.pkl")
            for x, y, i, rings, t in load(path)
            if len(rings[0]) >= 3
            and i in heights
            and not (
                "building:part" in t
                or "roof:shape" in t
                or "roof:levels" in t
                or "roof:height" in t
            )
        ]
        if not records:
            continue
        ids, rings = zip(*records)
        rings = sh.polygons(
            sh.linearrings(
                np.concatenate(rings),
                indices=np.repeat(np.arange(len(rings)), list(map(len, rings))),
            )
        )
        ok = sh.is_valid(rings)
        rings = rings[ok]
        ids = np.array(ids)[ok]
        a, b = index.query(sh.point_on_surface(rings), predicate="within")
        osm = sh.area(rings[a])
        als = sh.area(geoms[b])
        good = (osm > 0.84 * als) & (als > 0.84 * osm)
        a = a[good]
        b = b[good]
        both_area = sh.area(sh.intersection(rings[a], geoms[b]))
        overlap = both_area / np.maximum(sh.area(rings[a]), sh.area(geoms[b]))
        for ai, bi in zip(a[overlap > 0.84], b[overlap > 0.84]):
            i = int(ids[ai])
            h, _yr = heights[i]
            shape, rise, lo, hi, year = info[bi]
            if h < lo - 1.6 or h > hi + 1.6 or rise > h * 0.6:
                continue
            out[i] = (shape, rise, year)
            allmatches[shape] += 1
    print(len(out), "matches", allmatches)
    Path("stage/roof_matches.pkl").write_bytes(pickle.dumps(out, protocol=5))


if __name__ == "__main__":
    run()
