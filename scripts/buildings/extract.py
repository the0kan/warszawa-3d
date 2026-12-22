"""Extract Warsaw metro building outlines, parts and above-ground roads from the Mazowieckie Geofabrik OSM dump."""

import pickle
import time
from collections import Counter
from pathlib import Path

import osmium as oo

bbox = (20.43, 51.80, 21.53, 52.55)


def included(node):
    if not node.valid():
        return False
    return bbox[0] <= node.lon <= bbox[2] and bbox[1] <= node.lat <= bbox[3]


def project():
    f = oo.geom.WKBFactory()
    roads = {
        "motorway",
        "trunk",
        "primary",
        "secondary",
        "tertiary",
        "motorway_link",
        "trunk_link",
        "primary_link",
        "secondary_link",
        "tertiary_link",
        "unclassified",
        "residential",
        "service",
        "living_street",
        "busway",
        "road",
    }
    keys = {
        "building",
        "building:part",
        "building:colour",
        "building:color",
        "building:material",
        "building:levels",
        "building:min_level",
        "height",
        "building:height",
        "min_height",
        "roof:height",
        "roof:shape",
        "roof:colour",
        "roof:color",
        "roof:material",
        "roof:levels",
        "roof:direction",
        "roof:orientation",
        "name",
        "addr:street",
        "addr:housenumber",
        "addr:place",
        "location",
        "layer",
        "type",
        "wikidata",
        "start_date",
    }
    roadkeys = {
        "highway",
        "lanes",
        "oneway",
        "bridge",
        "name",
        "maxspeed",
        "width",
        "junction",
    }
    p = (
        oo.FileProcessor("province.osm.pbf")
        .with_locations("sparse_mem_array")
        .with_areas(oo.filter.KeyFilter("building", "building:part"))
        .with_filter(oo.filter.EntityFilter(oo.osm.AREA | oo.osm.WAY | oo.osm.RELATION))
        .with_filter(
            oo.filter.KeyFilter("building", "building:part", "highway", "type")
        )
    )
    c = Counter()
    buildings = []
    streets = []
    groups = []
    t = time.monotonic()

    def flush(label, items):
        if not items:
            return
        c[label + "files"] += 1
        with open(f"stage/{label}{c[label + 'files']:04d}.pkl", "wb") as fh:
            pickle.dump(items, fh, protocol=5)
        items.clear()
        print("%.1f" % (time.monotonic() - t), c, flush=True)

    Path("stage").mkdir(exist_ok=True)
    for o in p:
        if o.is_area():
            if "building" not in o.tags and "building:part" not in o.tags:
                continue
            if o.tags.get("location") == "underground":
                continue
            if not included(next(o.outer_rings())[0].location):
                continue
            try:
                g = bytes.fromhex(f.create_multipolygon(o))
            except (RuntimeError, ValueError, oo.InvalidLocationError):
                c["badbuilding"] += 1
                continue
            buildings.append((o.id, g, {k: v for k, v in o.tags if k in keys}))
            c["building"] += 1
            if len(buildings) >= 50000:
                flush("b", buildings)
        elif o.is_way():
            if (
                o.tags.get("highway") not in roads
                or o.tags.get("tunnel") == "yes"
                or o.tags.get("area") == "yes"
                or o.tags.get("location") == "underground"
            ):
                continue
            if not included(o.nodes[0].location) and not included(o.nodes[-1].location):
                continue
            try:
                g = bytes.fromhex(f.create_linestring(o))
            except (RuntimeError, ValueError, oo.InvalidLocationError):
                c["badroad"] += 1
                continue
            streets.append((o.id, g, {k: v for k, v in o.tags if k in roadkeys}))
            c["road"] += 1
            if len(streets) >= 50000:
                flush("r", streets)
        elif o.is_relation() and o.tags.get("type") == "building":
            groups.append(
                (
                    o.id,
                    [
                        (m.ref * 2 + int(m.type == "r"), m.role)
                        for m in o.members
                        if m.type in ("w", "r")
                    ],
                )
            )
            c["buildingRel"] += 1
    flush("b", buildings)
    flush("r", streets)
    flush("g", groups)
    print("Finished", c)


if __name__ == "__main__":
    project()
