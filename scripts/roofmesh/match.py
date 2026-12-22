"""Find survey roof candidates by matching the shipped, unclipped Warsaw building tiles.
Run from the project root using the dependencies in scripts/buildings/requirements.txt.
"""

import gzip
import json
import re
import sys
import zipfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import osmium as osm
import pyproj
import shapely as sh
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from pmtiles.reader import MmapSource, all_tiles

ROOT = Path(__file__).resolve().parents[2]
PM = ROOT / "public" / "data" / "buildings.pmtiles"
INPUT = ROOT / "work" / "buildings"
if not (INPUT / "gugik" / "lod2.zip").is_file():
    INPUT = ROOT / "scripts" / "buildings" / ".cache"
SCRATCH = ROOT / "work" / "roofmesh"
SURVEY = INPUT / "gugik" / "lod2.zip"
OSM = INPUT / "province.osm.pbf"
OUTPUT = ROOT / "public" / "data" / "roofmesh"
WIDTH = 8192
WORLD = (1 << 15) * WIDTH
METER = 40075016.68557849 * np.cos(np.radians(52.23)) / WORLD
PROJ = pyproj.Transformer.from_crs(2180, 3857, always_xy=True)
ROOF = re.compile(rb"<bldg:roofType>(\d+)")
YEAR = re.compile(rb'aktZrodla">\s*<gen:value>([12][0-9]{3})')
COORDS = re.compile(rb"<gml:pos[^>]*>([^<]+)</gml:pos>")
DATE = re.compile(r"\b(19\d\d|20\d\d)\b")


def pack(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        gzip.compress(
            json.dumps(obj, separators=(",", ":"), allow_nan=False).encode(),
            compresslevel=3,
            mtime=0,
        )
    )


def unpack(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def project(coords):
    x, y = PROJ.transform(*coords[:, :2].T)
    return np.column_stack((x, -y)) * (WORLD / 40075016.68557849) + WORLD / 2


def decode(cmds):
    i = x = y = 0
    rings = []
    while i < len(cmds):
        if cmds[i] != 9 or (cmds[i + 3] & 7) != 2:
            raise ValueError("Unexpected MVT geometry")
        k = cmds[i + 3] >> 3
        ring = []
        for j in range(k + 1):
            p = i + (1 if not j else 2 + j * 2)
            a, b = cmds[p : p + 2]
            x += (a >> 1) ^ -(a & 1)
            y += (b >> 1) ^ -(b & 1)
            ring.append([x, y])
        if cmds[i + 4 + k * 2] != 15:
            raise ValueError("Unclosed MVT ring")
        i += 5 + k * 2
        rings.append(ring)
    return rings


def exclusions():
    # The PMTiles compilation may infer a type. Honour explicit overrides from the OSM extract.
    fp = osm.FileProcessor(str(OSM), osm.osm.WAY | osm.osm.RELATION).with_filter(
        osm.filter.KeyFilter(
            "roof:shape",
            "roof:levels",
            "roof:height",
            "roof:direction",
            "roof:orientation",
            "building:part",
            "building:construction",
            "construction:building",
            "demolished:building",
            "building:year",
            "building:renovated",
            "start_date",
        )
    )
    skip = set()
    for el in fp:
        t = el.tags
        if not (t.get("building") or t.get("building:part")):
            continue
        if any(
            k in t
            for k in (
                "roof:shape",
                "roof:levels",
                "roof:height",
                "roof:direction",
                "roof:orientation",
                "building:part",
                "construction:building",
                "building:construction",
                "demolished:building",
            )
        ) or any(
            int(d) > 2012
            for key in ("building:year", "building:renovated", "start_date")
            for d in DATE.findall(t.get(key, ""))
        ):
            skip.add(el.id * 2 + int(el.is_relation()))
    return skip


def tiles():
    # Warsaw GUGiK 1465 survey extent, with an extra tile margin.
    omitted = exclusions()
    counts = Counter()
    for p in (SCRATCH / "osm").glob("*.json.gz"):
        p.unlink()
    with PM.open("rb") as f:
        for (z, i, j), raw in all_tiles(MmapSource(f)):
            if not (18279 <= i <= 18322 and 10764 <= j <= 10814):
                continue
            records = []
            for layer in v.tile.FromString(gzip.decompress(raw)).layers:
                if layer.name != "building":
                    continue
                assert z == 15 and layer.extent == WIDTH
                vals = [t.ListFields()[0][1] for t in layer.values]
                keys = list(layer.keys)
                for ft in layer.features:
                    if ft.id in omitted:
                        continue
                    p = {keys[a]: vals[b] for a, b in zip(ft.tags[::2], ft.tags[1::2])}
                    h = round(p["render_height"] * 100)
                    if (
                        p.get("group")
                        or p.get("render_min_height")
                        or not 235 <= h <= 6200
                    ):
                        continue
                    if p["type"] in (
                        "roof",
                        "bridge",
                        "construction",
                        "ruins",
                        "steps",
                        "glasshouse",
                        "greenhouse",
                        "tent",
                    ):
                        continue
                    if any(
                        int(d) > 2012
                        for d in DATE.findall(str(p.get("start_date", "")))
                    ):
                        continue
                    rings = decode(ft.geometry)
                    if len(rings) != 1:
                        continue
                    counts[p["src"]] += 1
                    records.append((ft.id, h, p["src"], rings[0]))
            if records:
                pack(SCRATCH / "osm" / f"{i}-{j}.json.gz", records)
    print("Eligible current rings", counts, flush=True)


def survey(data):
    ds = data.split(b"<bldg:Building ")[1:]
    ground = []
    entries = []
    for ix, d in enumerate(ds):
        typ = ROOF.search(d[:1600])
        yr = YEAR.search(d[:1600])
        if (
            not typ
            or not yr
            or typ[1] == b"1000"
            or b"<gml:interior>" in d
            or d.count(b"<bldg:GroundSurface ") != 1
        ):
            continue
        g = d.partition(b"<bldg:GroundSurface ")[2].partition(b"</bldg:GroundSurface>")[
            0
        ]
        if g.count(b"<gml:Polygon ") != 1:
            continue
        coords = np.fromstring(b" ".join(COORDS.findall(g)), sep=" ").reshape(-1, 3)
        if len(coords) < 4 or np.ptp(coords[:, 2]) > 0.25:
            continue
        ground.append(coords[:, :2])
        entries.append(
            (ix, int(typ[1]), int(yr[1]), round(float(np.min(coords[:, 2])) * 100))
        )
    if not ground:
        return None
    all_xy = project(np.concatenate(ground))
    rings = sh.linearrings(
        all_xy, indices=np.repeat(np.arange(len(ground)), list(map(len, ground)))
    )
    polygons = sh.polygons(rings)
    return ds, entries, polygons


def pool_current(bounds):
    x0, y0, x1, y1 = np.floor(np.array(bounds) / WIDTH).astype(int)
    records = []
    rings = []
    for i in range(x0 - 1, x1 + 2):
        for j in range(y0 - 1, y1 + 2):
            f = SCRATCH / "osm" / f"{i}-{j}.json.gz"
            if not f.exists():
                continue
            for oid, h, src, ring in unpack(f):
                records.append((i, j, oid, h, src, ring))
                rings.append(np.array(ring) + [i * WIDTH, j * WIDTH])
    if not rings:
        return None
    polygons = sh.polygons(
        sh.linearrings(
            np.concatenate(rings),
            indices=np.repeat(np.arange(len(rings)), list(map(len, rings))),
        )
    )
    return polygons, records


def process(sheet):
    with zipfile.ZipFile(SURVEY) as z:
        data = z.read(sheet)
    survey_data = survey(data)
    if survey_data is None:
        return Counter()
    ds, entries, polys = survey_data
    valid = sh.is_valid(polys) & (sh.area(polys) * METER**2 > 12)
    indices = np.flatnonzero(valid)
    old = polys[valid]
    if not len(old):
        return Counter()
    src = pool_current(sh.total_bounds(old))
    if src is None:
        return Counter()
    target, records = src
    tree = sh.STRtree(target)
    a, b = tree.query(sh.point_on_surface(old), predicate="within")
    so, st = sh.area(old[a]), sh.area(target[b])
    q = (np.minimum(so, st) > 0.84 * np.maximum(so, st)) & sh.is_valid(target[b])
    a, b = a[q], b[q]
    coverage = sh.area(sh.intersection(old[a], target[b])) / np.maximum(so[q], st[q])
    q = coverage >= 0.85
    a, b, coverage = a[q], b[q], coverage[q]
    separation = (
        sh.hausdorff_distance(sh.boundary(old[a]), sh.boundary(target[b]), densify=0.3)
        * METER
    )
    candidates = []
    counts = Counter()
    for n, m, overlap, haus in zip(a, b, coverage, separation):
        if haus > 1.85:
            continue
        ix, typ, year, floor = entries[indices[n]]
        i, j, oid, h, height_src, ring = records[m]
        if height_src == "estimate" and overlap < 0.92:
            continue
        orig = ds[ix]
        roof = []
        for r in orig.split(b"<bldg:RoofSurface ")[1:]:
            text = r.partition(b"</bldg:RoofSurface>")[0]
            if text.count(b"<gml:Polygon ") != 1 or b"<gml:interior>" in text:
                break
            plane = np.fromstring(b" ".join(COORDS.findall(text)), sep=" ").reshape(
                -1, 3
            )[:-1]
            if len(plane) < 3:
                break
            roof.append(plane)
        else:
            if not roof:
                continue
            points = np.concatenate(roof)
            z = np.rint(points[:, 2] * 100).astype(np.int32)
            lo, hi = int(z.min()) - floor, int(z.max()) - floor
            rise = hi - lo
            if (
                lo < 140
                or hi > 6500
                or rise < 65
                or rise > min(1200, h * 0.59)
                or h - rise < 170
            ):
                continue
            # LiDAR height in the newer data is a median. Explicit OSM height is a peak.
            if height_src == "osm" and abs(h - hi) > max(120, 0.12 * h):
                continue
            if (
                h < lo - 130
                or h > hi + 145
                or abs(h - (lo + hi) * 0.5) > max(145, 0.23 * h)
            ):
                continue
            xyz = np.column_stack(
                ((project(points) - [i * WIDTH, j * WIDTH]).round(4), hi + floor - z)
            )
            faces = np.split(xyz, np.cumsum(list(map(len, roof)))[:-1])
            survey_base = sh.get_coordinates(old[n])[:-1] - [i * WIDTH, j * WIDTH]
            candidates.append(
                [
                    i,
                    j,
                    oid,
                    h,
                    height_src,
                    ring,
                    year,
                    typ,
                    round(float(overlap), 5),
                    rise,
                    survey_base.round(4).tolist(),
                    [f.tolist() for f in faces],
                ]
            )
            counts[typ] += 1
    pack(SCRATCH / "candidates" / (Path(sheet).stem + ".json.gz"), candidates)
    return counts


def main():
    if "--reuse-osm" not in sys.argv:
        tiles()
    counts = Counter()
    for path in (SCRATCH / "candidates").glob("1465_*.json.gz"):
        path.unlink()
    with zipfile.ZipFile(SURVEY) as z:
        sheets = sorted(name for name in z.namelist() if name.endswith(".gml"))
    with ProcessPoolExecutor(4) as pool:
        for n, count in enumerate(pool.map(process, sheets)):
            counts.update(count)
            if n % 20 == 0:
                print("Sheets", n + 1, len(sheets), counts, flush=True)
    print("Candidates", counts, sum(counts.values()), flush=True)


if __name__ == "__main__":
    main()
