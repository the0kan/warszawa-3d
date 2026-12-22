"""Generate lane arrow guidance from OSM turn:lanes on one-way carriageways."""

import gzip
import itertools
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import osmium as oo

root = Path(__file__).resolve().parents[2]
src = (
    Path(sys.argv[1]) if len(sys.argv) > 1 else root / "work/buildings/province.osm.pbf"
)
out = root / "public/data/streets"
cell_size = 1600
C = 40075016.68557849 * math.cos(math.radians(52.231764))
mid = math.asinh(math.tan(math.radians(52.231764)))


def point(node):
    return (node.lon - 21.00619) * C / 360, (
        math.asinh(math.tan(math.radians(node.lat))) - mid
    ) * C / (2 * math.pi)


arrow = {
    "through": 1,
    "left": 2,
    "right": 4,
    "slight_left": 2,
    "slight_right": 4,
    "sharp_right": 4,
    "sharp_left": 2,
}
sections = defaultdict(list)
n = 0
source = (
    oo.FileProcessor(str(src))
    .with_locations("sparse_mem_array")
    .with_filter(oo.filter.EntityFilter(oo.osm.WAY))
    .with_filter(oo.filter.KeyFilter("turn:lanes"))
)
for o in source:
    t = o.tags
    if (
        t.get("oneway") not in ("yes", "1")
        or t.get("bridge")
        or t.get("tunnel")
        or t.get("area") == "yes"
    ):
        continue
    k = t.get("highway", "").split("_link")[0]
    if k not in (
        "motorway",
        "primary",
        "trunk",
        "secondary",
        "tertiary",
        "unclassified",
        "residential",
    ):
        continue
    if len(o.nodes) < 2 or not o.nodes[0].location.valid():
        continue
    a = o.nodes[0]
    if not (20.43 < a.lon < 21.53 and 51.8 < a.lat < 52.55):
        continue
    labels = t.get("turn:lanes").split("|")
    lanes = len(labels)
    if lanes < 1 or lanes > 7 or str(lanes) != t.get("lanes"):
        continue
    width = {
        "primary": 3.35 * lanes + 0.5,
        "trunk": 3.6 * lanes + 1.6,
        "motorway": 3.6 * lanes + 1.6,
        "secondary": 3.15 * lanes + 0.45,
        "tertiary": 3.0 * lanes + 0.45,
    }.get(k, min(5.8, 2.85 * lanes + 0.5))
    if match := re.match(r"\d+(?:[.,]\d+)?", t.get("width", "")):
        width = float(match[0].replace(",", "."))
    if not 2.45 <= width / lanes <= 4.05:
        continue
    pts = [point(n) for n in o.nodes if n.location.valid()]
    length = sum(math.dist(p, q) for p, q in itertools.pairwise(pts))
    if length < 14:
        continue
    for back in (min(length * 0.5, 12), 38, 64):
        if back > length - 5:
            continue
        remain = length - back
        for p, q in itertools.pairwise(pts):
            d = math.dist(p, q)
            if d < 0.01:
                continue
            if remain > d:
                remain -= d
                continue
            dx = (q[0] - p[0]) / d
            dy = (q[1] - p[1]) / d
            for idx, s in enumerate(labels):
                directions = 0
                for bit in s.split(";"):
                    directions |= arrow.get(bit, 0)
                if not directions:
                    continue
                shift = width * ((idx + 0.5) / lanes - 0.5)
                x = p[0] + remain * dx + shift * dy
                y = p[1] + remain * dy - shift * dx
                key = f"{round(x / cell_size)}_{round(y / cell_size)}"
                sections[key].extend(
                    (
                        round(x * 10),
                        round(y * 10),
                        round(math.atan2(dy, dx) * 1000),
                        directions,
                    )
                )
                n += 1
            break
(out / "markings.json.gz").write_bytes(
    gzip.compress(json.dumps(sections, separators=(",", ":")).encode(), mtime=0)
)
print(n, "markings across", len(sections), "cells")
