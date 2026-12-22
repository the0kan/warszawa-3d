"""Compile the metro dataset into a z15 PMTiles v3 file for a custom Three.js renderer."""

import gzip
import pickle
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from time import monotonic

from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import write

TILE = 8192
ZOOM = 15
NAME = "buildings"
COLORS = {
    "red": "ad4b35",
    "green": "508858",
    "white": "f3f2ea",
    "black": "242526",
    "gray": "969999",
    "grey": "969999",
    "brown": "785347",
    "yellow": "d7b674",
    "silver": "b0bbc7",
    "blue": "4677ad",
    "beige": "d8ccb4",
    "orange": "d68245",
    "cream": "efe0c4",
    "light_grey": "c9c9c9",
    "dark_grey": "484842",
    "gold": "cfae5c",
    "dark_red": "732b1b",
    "pink": "ddb9ac",
}
FLOOR = {
    "office": 3.7,
    "commercial": 3.8,
    "retail": 4.3,
    "industrial": 4.5,
    "warehouse": 5.3,
    "barn": 4,
    "public": 3.8,
}
FALLBACK = {
    "office": 14,
    "commercial": 10.2,
    "retail": 5.4,
    "industrial": 7.2,
    "warehouse": 8.2,
    "apartments": 14.2,
    "hospital": 15,
    "school": 11,
    "university": 14,
    "hotel": 14,
    "church": 16,
    "cathedral": 21,
    "house": 7.5,
    "detached": 7.4,
    "residential": 10,
    "terrace": 7.8,
    "garage": 3,
    "garages": 3,
    "shed": 3,
    "outbuilding": 3.5,
    "farm_auxiliary": 4.5,
    "allotment_house": 3.4,
    "semidetached_house": 7.8,
    "greenhouse": 3.5,
    "roof": 4,
    "steps": 1,
    "ruins": 2.8,
    "bungalow": 4,
}
PITCHED = {
    "house",
    "detached",
    "semidetached_house",
    "terrace",
    "bungalow",
    "barn",
    "farm",
    "farm_auxiliary",
    "church",
    "cathedral",
    "allotment_house",
}


def read(path):
    return pickle.loads(path.read_bytes())


def init():
    global groups, roof_hints
    roof_hints = (
        read(Path("stage/roof_matches.pkl"))
        if Path("stage/roof_matches.pkl").is_file()
        else {}
    )
    groups = read(Path("stage/grouping.pkl"))[0]


def number(n, d=0):
    if n is None:
        return d
    try:
        return float(n)
    except ValueError:
        m = re.match(r"^\s*([-+]?[0-9]+[.,]?[0-9]*)", n)
        return float(m.group(1).replace(",", ".")) if m else d


def color(v):
    if not v:
        return None
    v = v.lower().strip().replace(" ", "_")
    if v in COLORS:
        return "#" + COLORS[v]
    v = v.removeprefix("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    return "#" + v if re.fullmatch("[a-f0-9]{6}", v) else None


def attributes(i, t, survey):
    als, year = survey or (None, None)
    parent, p = groups.get(i, (None, {}))
    typ = t.get("building") or t.get("building:part")
    if typ in ("yes", "no", None):
        typ = p.get("building", "yes")
    level = number(t.get("building:levels"))
    if level > 95:
        level = 0
    floor = FLOOR.get(typ, 3.05)
    zmin = number(t.get("min_height"), number(t.get("building:min_level")) * floor)
    if zmin > 325 or zmin < 0:
        zmin = 0
    rh = number(t.get("roof:height"), number(t.get("roof:levels")) * 2.35)
    if rh > 80:
        rh = 0
    sh = t.get("roof:shape")
    if not sh or sh in ("many", "9.0"):
        sh = "gabled" if typ in PITCHED and not parent and level <= 3 else "flat"
    height = number(t.get("height") or t.get("building:height"))
    if height > 350:
        height = 0
    base = FALLBACK.get(typ, 6.6)
    if height > 0:
        src = "osm"
    elif als and 1.5 < als < 279 and (level < 1 or 0.6 < als / (level * floor) < 1.9):
        height = als
        src = "als"
    elif level > 0:
        height = level * floor + max(0.55, rh)
        src = "levels"
    else:
        height = base
        src = "estimate"
    if height <= zmin:
        if height <= 0 and t.get("height") is not None:
            return
        height = zmin + (0.45 if typ == "roof" else 3.05)
        src = "estimate"
    hint = roof_hints.get(i) if src == "als" else None
    if hint:
        sh, rh, _ = hint
    if typ == "roof" and not zmin:
        zmin = max(0, height - max(rh, 0.38))
    if sh != "flat" and rh <= 0:
        rh = min(3.2, (height - zmin) * 0.30)
    rh = max(0, min(rh, height - zmin - 0.1))
    if sh == "flat":
        rh = 0
    out = {
        "type": typ,
        "render_height": round(height, 2),
        "render_min_height": round(zmin, 2),
        "roof_height": round(rh, 2),
        "roof_shape": sh,
        "src": src,
    }
    if src == "als" and year:
        out["survey_year"] = year
    if hint:
        out["roof_year"] = hint[2]
    if parent:
        out["group"] = parent
    if level:
        out["levels"] = round(level, 1)
    if col := color(
        t.get("building:colour") or t.get("building:color") or p.get("building:colour")
    ):
        out["colour"] = col
    if mat := t.get("building:material") or p.get("building:material"):
        out["material"] = mat
    if rc := color(t.get("roof:colour") or t.get("roof:color") or p.get("roof:colour")):
        out["roof_colour"] = rc
    if rm := t.get("roof:material") or p.get("roof:material"):
        out["roof_material"] = rm
    if n := t.get("name") or p.get("name"):
        out["name"] = n
    if year := t.get("start_date") or p.get("start_date"):
        out["start_date"] = year
    if wiki := t.get("wikidata") or p.get("wikidata"):
        out["wikidata"] = wiki
    addr = t if t.get("addr:housenumber") else p
    if "addr:housenumber" in addr:
        out["address"] = (
            (addr.get("addr:street") or addr.get("addr:place") or "")
            + " "
            + addr["addr:housenumber"]
        ).strip()
    if "roof:direction" in t:
        out["roof_direction"] = t["roof:direction"]
    if "roof:orientation" in t:
        out["roof_orientation"] = t["roof:orientation"]
    return out


def roadprops(t):
    kind = t["highway"]
    oneway = (
        -1
        if t.get("oneway") == "-1"
        else int(
            t.get("oneway") in ("yes", "1", "true")
            or t.get("junction") == "roundabout"
            or kind == "motorway"
        )
    )
    out = {
        "class": kind,
        "lanes": max(
            1,
            min(
                10, int(number(t.get("lanes"), 1 if oneway or kind == "service" else 2))
            ),
        ),
        "oneway": oneway,
    }
    if "bridge" in t and t["bridge"] != "no":
        out["bridge"] = 1
    if "name" in t:
        out["name"] = t["name"]
    if s := number(t.get("maxspeed")):
        out["speed"] = s
    if w := number(t.get("width")):
        out["width"] = w
    return out


class Tile:
    def __init__(self, x, y):
        self.p = v.tile()
        self.layers = {}
        self.x = x * TILE
        self.y = y * TILE

    def add(self, name, i, props, rings):
        if name not in self.layers:
            l = self.p.layers.add()
            l.version = 2
            l.name = name
            l.extent = TILE
            self.layers[name] = (l, {}, {})
        l, keys, values = self.layers[name]
        cmds = []
        x, y = self.x, self.y
        road = name == "road"
        for ring in rings:
            if len(ring) < (2 if road else 3):
                continue
            xx, yy = ring[0]
            dx = xx - x
            dy = yy - y
            cmds.extend(
                (
                    9,
                    (dx << 1) ^ (dx >> 31),
                    (dy << 1) ^ (dy >> 31),
                    ((len(ring) - 1) << 3) | 2,
                )
            )
            x, y = xx, yy
            for xx, yy in ring[1:]:
                dx = xx - x
                dy = yy - y
                cmds.extend(((dx << 1) ^ (dx >> 31), (dy << 1) ^ (dy >> 31)))
                x, y = xx, yy
            if not road:
                cmds.append(15)
        if not cmds:
            return
        feat = l.features.add()
        feat.id = i
        feat.type = 2 if road else 3
        feat.geometry.extend(cmds)
        tags = []
        for k, value in props.items():
            if k not in keys:
                keys[k] = len(keys)
                l.keys.append(k)
            if value not in values:
                values[value] = len(values)
                vv = l.values.add()
                if isinstance(value, str):
                    vv.string_value = value
                elif value < 0:
                    vv.sint_value = int(value)
                elif int(value) == value:
                    vv.uint_value = int(value)
                else:
                    vv.float_value = value
            tags.extend((keys[k], values[value]))
        feat.tags.extend(tags)

    def data(self):
        return gzip.compress(self.p.SerializeToString(), compresslevel=7, mtime=0)


def process(d):
    tiles = {}
    counts = Counter()
    heightfile = Path("heights") / (d.name + ".pkl")
    hs = read(heightfile) if heightfile.exists() else {}
    for path in sorted(d.glob("*.pkl")):
        road = path.name.startswith("r")
        for x, y, i, rings, t in read(path):
            if (x, y) not in tiles:
                tiles[x, y] = Tile(x, y)
            if road:
                tiles[x, y].add("road", i, roadprops(t), rings)
                counts["road"] += 1
            else:
                props = attributes(i, t, hs.get(i))
                if not props:
                    continue
                tiles[x, y].add("building", i, props, rings)
                counts["building"] += 1
                counts[props["src"]] += 1
                if "group" in props:
                    counts["grouped_parts"] += 1
                if "roof_year" in props:
                    counts["lod2_roofs"] += 1
    return counts, {zxy_to_tileid(ZOOM, x, y): t.data() for (x, y), t in tiles.items()}


def build():
    t0 = monotonic()
    dirs = sorted([p for p in Path("parts").iterdir() if p.is_dir()])
    counts = Counter()
    out = {}
    with ProcessPoolExecutor(5, initializer=init) as pool:
        for i, (statistics, compressed) in enumerate(pool.map(process, dirs)):
            counts.update(statistics)
            out.update(compressed)
            if i % 50 == 0:
                print(i, round(monotonic() - t0, 1), counts, flush=True)
    attribution = '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a> (ODbL), Geofabrik 2026-12-21'
    if counts["als"]:
        attribution += ', <a href="https://www.geoportal.gov.pl/pl/dane/inne-dane/modele-3d-budynkow/">GUGiK BDOT10k / ALS LoD1 2024 + LoD2 2017</a>'
    fields = {
        "building": {
            k: "Number"
            for k in [
                "render_height",
                "render_min_height",
                "roof_height",
                "levels",
                "group",
                "survey_year",
                "roof_year",
            ]
        },
        "road": {k: "Number" for k in ["lanes", "oneway", "speed", "width", "bridge"]},
    }
    fields["building"].update(
        {
            k: "String"
            for k in [
                "name",
                "address",
                "material",
                "colour",
                "roof_colour",
                "roof_material",
                "type",
                "src",
                "roof_shape",
                "roof_direction",
                "roof_orientation",
                "start_date",
                "wikidata",
            ]
        }
    )
    fields["road"].update({"class": "String", "name": "String"})
    meta = {
        "name": "Warsaw • Budynki i drogi",
        "attribution": attribution,
        "statistics": dict(counts),
        "license": "ODbL-1.0",
        "vector_layers": [
            {"id": k, "fields": v, "minzoom": ZOOM, "maxzoom": ZOOM}
            for k, v in fields.items()
        ],
    }
    with write(NAME + ".pmtiles") as w:
        for key in sorted(out):
            w.write_tile(key, out[key])
        w.finalize(
            {
                "tile_type": TileType.MVT,
                "tile_compression": Compression.GZIP,
                "min_lon_e7": 204300000,
                "max_lon_e7": 215300000,
                "min_lat_e7": 518000000,
                "max_lat_e7": 525500000,
                "center_lon_e7": 210060000,
                "center_lat_e7": 522317000,
                "center_zoom": ZOOM,
            },
            meta,
        )
    print(
        "Final",
        len(out),
        counts,
        Path(NAME + ".pmtiles").stat().st_size,
        "bytes; elapsed",
        monotonic() - t0,
        flush=True,
    )


if __name__ == "__main__":
    build()
