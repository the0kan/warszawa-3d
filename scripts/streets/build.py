"""Generate lane-aware vector strips and continuous street paths from an OSM extract.

Input: Geofabrik Mazowieckie .osm.pbf matching the atlas.
Output: byte-packed local data blocks, each owned by the midpoint of its route.
"""

import collections
import dataclasses
import gzip
import json
import math
import re
import struct
import sys
import time
from pathlib import Path

import osmium as oo

ROOT = Path(__file__).resolve().parents[2]
src = (
    Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "work/buildings/province.osm.pbf"
)
out = ROOT / "public/data/streets"
out.mkdir(parents=True, exist_ok=True)
cell_size = 1600
classes = {
    "service": 0,
    "unclassified": 1,
    "residential": 1,
    "living_street": 1,
    "road": 1,
    "tertiary": 2,
    "secondary": 3,
    "primary": 4,
    "motorway": 5,
    "trunk": 5,
    "busway": 2,
    "tram": 6,
    "rail": 7,
    "footway": 8,
    "cycleway": 9,
    "pedestrian": 10,
    "steps": 11,
}
start = time.monotonic()
counts = collections.Counter()


def near(node):
    return (
        node.location.valid() and 20.43 < node.lon < 21.53 and 51.8 < node.lat < 52.55
    )


C = 40075016.68557849 * math.cos(math.radians(52.231764))
mid = math.asinh(math.tan(math.radians(52.231764)))


def point(node):
    return round((node.lon - 21.00619) * C / 36), round(
        (math.asinh(math.tan(math.radians(node.lat))) - mid) * C * 10 / (2 * math.pi)
    )


@dataclasses.dataclass(slots=True)
class Way:
    uid: int
    kind: int
    width: int
    lanes: int
    flags: int
    speed: int
    layer: int
    name: str
    points: list
    length: float


def num(t, k, d):
    x = t.get(k)
    if not x:
        return d
    m = re.match(r"\d+(?:[.,]\d+)?", x)
    return float(m[0].replace(",", ".")) if m else d


def bus_route_ways():
    ws = set()
    for r in oo.FileProcessor(str(src), oo.osm.RELATION).with_filter(
        oo.filter.KeyFilter("route")
    ):
        if r.tags.get("route") == "bus":
            for m in r.members:
                if m.type == "w" and not m.role.startswith(("platform", "stop")):
                    ws.add(m.ref)
    return ws


def crossing(o, t, highway):
    z = 0
    if (
        highway == "crossing"
        and t.get("crossing") != "unmarked"
        and t.get("crossing:markings") != "no"
    ):
        z |= 1
    if highway == "traffic_signals" or t.get("crossing") == "traffic_signals":
        z |= 2
    if t.get("railway") == "tram_stop" or t.get("public_transport") == "stop_position":
        z |= 8
    if z:
        markers[o.id] = z


markers = {}
bus_ways = bus_route_ways()
features = []
index = collections.defaultdict(list)
degrees = collections.Counter()
blocks = collections.defaultdict(bytearray)
paths = 0


def emit(chain):
    global paths
    if not chain:
        return
    points = [(x, y) for w in chain for n, x, y in w.points]
    mx = (max(x for x, y in points) + min(x for x, y in points)) * 0.05
    my = (max(y for x, y in points) + min(y for x, y in points)) * 0.05
    ix, iy = round(mx / cell_size), round(my / cell_size)
    x0 = ix * cell_size * 10
    y0 = iy * cell_size * 10
    block = blocks[ix, iy]
    block.extend(struct.pack("<IH", chain[0].uid, len(chain)))
    if sum(w.length for w in chain) > 75 and chain[0].kind in range(1, 7):
        counts["motor_paths_over_75m"] += 1
    for w in chain:
        block.extend(
            struct.pack(
                "<HBBBBBB",
                len(w.points),
                w.kind,
                w.width,
                w.lanes,
                w.flags,
                w.speed,
                w.layer,
            )
        )
        for node, x, y in w.points:
            status = 0
            if w.kind in (1, 2, 3, 4, 5, 6):
                status = markers.get(node, 0)
                if degrees[node] > 2 and w.kind != 6:
                    status |= 4
                if status & 1:
                    counts["zebra_nodes"] += 1
                if status & 2:
                    counts["signal_nodes"] += 1
            block.extend(struct.pack("<hhB", x - x0, y - y0, status))
        counts["parts"] += 1
    paths += 1


def add(w):
    if w.kind < 1 or w.kind >= 8:
        emit([w])
    else:
        j = len(features)
        features.append(w)
        for n in (0, -1):
            index[w.points[n][0]].append((j, n))
        if w.kind <= 5:
            for n, _, _ in w.points:
                degrees[n] += 2
            degrees[w.points[0][0]] -= 1
            degrees[w.points[-1][0]] -= 1


def sections(w):
    # Keep a complete strip in a single block, including margins at either end.
    pts = w.points
    s = 0
    distance = 0
    for j in range(1, len(pts)):
        x, y = pts[j - 1][1:]
        u, v = pts[j][1:]
        d = math.hypot(u - x, v - y) * 0.1
        if d + distance > 1750 and j - 1 > s:
            yield dataclasses.replace(w, points=pts[s:j], length=distance)
            s = j - 1
            distance = 0
        if d > 1750:
            np = math.ceil(d / 1750)
            q = pts[j - 1]
            for i in range(1, np + 1):
                r = (
                    pts[j]
                    if i == np
                    else (
                        -int(w.uid * 1000 + i),
                        round(x + (u - x) * i / np),
                        round(y + (v - y) * i / np),
                    )
                )
                yield dataclasses.replace(w, points=[q, r], length=d / np)
                q = r
            s = j
            continue
        distance += d
    if s + 1 < len(pts):
        yield dataclasses.replace(w, points=pts[s:], length=distance)


def parse(o, t, k):
    rail = t.get("railway")
    if rail in ("tram", "rail"):
        k = rail
    if not k:
        return
    link = k.endswith("_link")
    kind = classes.get(k.split("_link")[0], -1)
    if (
        kind < 0
        or t.get("area") == "yes"
        or t.get("tunnel") not in (None, "no")
        or t.get("location") == "underground"
    ):
        return
    if kind == 0 and t.get("service") in (
        "driveway",
        "emergency_access",
        "slipway",
        "drive-through",
    ):
        return
    if (
        kind == 8
        and t.get("footway") == "crossing"
        or kind == 9
        and t.get("cycleway") == "crossing"
    ):
        return
    if kind >= 8 and t.get("indoor") == "yes":
        return
    if t.get("level", "0") not in ("0", "0.0") and t.get("bridge") is None:
        return
    oneway = (
        t.get("oneway") in ("yes", "1", "-1")
        or t.get("junction") == "roundabout"
        or k in ("motorway", "motorway_link")
    )
    if rail == "tram":
        oneway = True
    lanes = min(
        8,
        max(
            1,
            int(
                num(
                    t,
                    "lanes",
                    1 if oneway or link or k in ("service", "living_street") else 2,
                )
            ),
        ),
    )
    nominal = [
        3.9,
        min(5.8, lanes * 2.85 + 0.5),
        lanes * 3.0 + 0.45,
        lanes * 3.15 + 0.45,
        lanes * 3.35 + 0.5,
        lanes * 3.6 + 1.6,
        2.95,
        3.55,
        1.9,
        2.15,
        3.7,
        1.8,
    ][kind]
    width = max(0.6, min(25, num(t, "width", nominal)))
    speed = max(
        8,
        min(
            135,
            round(
                num(t, "maxspeed", [12, 27, 42, 50, 53, 92, 42, 60, 5, 13, 5, 5][kind])
            ),
        ),
    )
    flags = int(oneway)
    if o.id in bus_ways or k == "busway":
        flags |= 2
    if link:
        flags |= 4
    if (
        t.get("access") in ("private", "no")
        or t.get("service") == "yard"
        or t.get("motor_vehicle") == "no"
    ):
        flags |= 8
    if kind in (1, 2, 3, 4):
        if (
            t.get("sidewalk") in ("yes", "both", "left")
            or t.get("sidewalk:left") == "yes"
        ):
            flags |= 16
        if (
            t.get("sidewalk") in ("yes", "both", "right")
            or t.get("sidewalk:right") == "yes"
        ):
            flags |= 32
    if t.get("surface") in (
        "paving_stones",
        "sett",
        "cobblestone",
        "concrete:plates",
        "unhewn_cobblestone",
    ):
        flags |= 64
    if t.get("surface") in (
        "unpaved",
        "dirt",
        "earth",
        "ground",
        "fine_gravel",
        "gravel",
        "sand",
    ):
        flags |= 128
    layer = 0
    if t.get("bridge") not in (None, "no"):
        layer = min(4, int(max(1, num(t, "layer", 1))))
        if t.get("name") == "Most Świętokrzyski":
            layer = 5
        elif t.get("name") in (
            "Most Poniatowskiego",
            "Most Łazienkowski",
            "Most Gdański",
            "Most Marii Skłodowskiej-Curie",
            "Most Siekierkowski",
            "Most Śląsko-Dąbrowski",
            "Most gen. Stefana Grota-Roweckiego",
            "Most Południowy",
        ):
            layer = 6
    if t.get("lanes") and kind < 6:
        counts["tagged_lanes"] += 1
    if t.get("width"):
        counts["tagged_width"] += 1
    if flags & 2 and kind <= 5:
        counts["bus_ways"] += 1
    counts[k] += 1
    pts = []
    for n in o.nodes:
        if not n.location.valid():
            continue
        x, y = point(n)
        if pts and abs(pts[-1][1] - x) + abs(pts[-1][2] - y) < 2:
            continue
        pts.append((n.ref, x, y))
    if len(pts) < 2:
        return
    if t.get("oneway") == "-1":
        pts.reverse()
    uid = o.id
    w = Way(
        uid,
        kind,
        round(width * 10),
        lanes,
        flags,
        speed,
        layer,
        t.get("name") or t.get("ref") or "",
        pts,
        0,
    )
    for s in sections(w):
        add(s)


p = (
    oo.FileProcessor(str(src))
    .with_locations("sparse_mem_array")
    .with_filter(oo.filter.EntityFilter(oo.osm.NODE | oo.osm.WAY))
    .with_filter(oo.filter.KeyFilter("highway", "railway", "public_transport"))
)
for o in p:
    if o.is_way():
        if not o.nodes or not near(o.nodes[0]):
            continue
        parse(o, o.tags, o.tags.get("highway"))
    elif near(o):
        crossing(o, o.tags, o.tags.get("highway"))
print(
    "Read", len(features), len(blocks), round(time.monotonic() - start, 1), flush=True
)


# Join compatible ways without inventing road-to-road links. At forks, preserve the
# straightest continuation and prefer the same street name and classification.
def tangent(q, n):
    x, y = q.points[n][1:]
    u, v = q.points[1 if n == 0 else -2][1:]
    d = math.hypot(x - u, y - v)
    return ((x - u) / d, (y - v) / d)


def flipped(w):
    flags = (w.flags & ~48) | ((w.flags & 16) << 1) | ((w.flags & 32) >> 1)
    return dataclasses.replace(w, points=w.points[::-1], flags=flags)


used = set()


def extend(chain, side, total):
    while total < 1740:
        last = chain[side]
        node = last.points[side][0]
        best = None
        best_score = 0.22
        dx, dy = tangent(last, side)
        for j, other in index[node]:
            if j in used:
                continue
            cand = features[j]
            if cand.length + total > 1760:
                continue
            if (cand.kind >= 6 or last.kind >= 6) and cand.kind != last.kind:
                continue
            if (cand.flags & 9) != (last.flags & 9):
                continue
            if (cand.flags & 1) and other == side:
                continue
            vx, vy = tangent(cand, other)
            dot = -(vx * dx + vy * dy)
            if dot < 0.16:
                continue
            score = (
                dot
                + (last.name == cand.name and bool(last.name)) * 0.39
                - 0.21 * abs(cand.kind - last.kind)
                - 0.13 * abs(cand.lanes - last.lanes)
            )
            if score > best_score:
                best_score = score
                best = (j, other)
        if best is None:
            break
        j, other = best
        addway = flipped(features[j]) if other == side else features[j]
        used.add(j)
        total += addway.length
        if side == -1:
            chain.append(addway)
        else:
            chain.insert(0, addway)
    return total


for i in sorted(
    range(len(features)), key=lambda i: (-features[i].kind, -features[i].length)
):
    if i in used:
        continue
    used.add(i)
    w = features[i]
    chain = [w]
    total = extend(chain, -1, w.length)
    extend(chain, 0, total)
    emit(chain)
total = 0
sizes = {}
for (ix, iy), data in sorted(blocks.items()):
    path = f"{ix}_{iy}"
    file = out / (path + ".bin.gz")
    file.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
    sizes[path] = file.stat().st_size
    total += sizes[path]
with oo.io.Reader(str(src), oo.osm.NOTHING) as source_file:
    raw_time = source_file.header().get(
        "osmosis_replication_timestamp"
    ) or source_file.header().get("timestamp")
meta = {
    "source": "OpenStreetMap contributors via Geofabrik Mazowieckie",
    "license": "ODbL 1.0",
    "datum": raw_time[:10] if raw_time else None,
    "cell": cell_size,
    "blocks": len(sizes),
    "bytes": total,
    "paths": paths,
    "counts": counts,
    "files": list(sizes),
}
(out / "index.json").write_text(json.dumps(meta, separators=(",", ":")))
print(
    json.dumps(dict(meta, files=[]), indent=2),
    round(time.monotonic() - start, 1),
    flush=True,
)


# Reuse the same OSM lamp locations as the light sprites, reduced to integer decimetres.
def lamps():
    raw = bytearray()
    for lon, lat, tree in json.loads(
        gzip.decompress((ROOT / "public/data/trees.json.gz").read_bytes())
    ):
        if tree:
            continue
        x = round((lon - 21.00619) * C / 36)
        y = round(
            (math.asinh(math.tan(math.radians(lat))) - mid) * C * 10 / (2 * math.pi)
        )
        raw.extend(struct.pack("<ii", x, y))
    (out / "lamps.bin.gz").write_bytes(gzip.compress(raw, compresslevel=7, mtime=0))


lamps()
