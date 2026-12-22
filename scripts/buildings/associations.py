"""Reconcile OSM building:part meshes to outlines, including relation-only names."""

import pickle
from collections import defaultdict
from pathlib import Path
from time import monotonic

import shapely as sh


def load(path):
    return pickle.loads(path.read_bytes())


def valid(g):
    return g if g.is_valid else sh.make_valid(g)


def build():
    t0 = monotonic()
    files = sorted(Path("stage").glob("b*.pkl"))
    parts = {
        i: (valid(sh.from_wkb(w)), t)
        for f in files
        for i, w, t in load(f)
        if t.get("building:part", "no") != "no"
    }
    ids = list(parts)
    relation = {}
    for rid, members in load(Path("stage/g0001.pkl")):
        parent = next((k for k, r in members if r == "outline"), None)
        if parent:
            for k, r in members:
                if r == "part":
                    relation[k] = parent
    tree = sh.STRtree([g for g, _ in parts.values()])
    matches = {}
    outlines = {}
    for file in files:
        feats = load(file)
        geoms = sh.from_wkb([w for i, w, t in feats])
        a, b = tree.query(geoms)
        for ia, ib in zip(a, b):
            pid = ids[ib]
            oid, _, ot = feats[ia]
            if (
                oid in parts
                or ot.get("building") in ["no", "roof", "underground"]
                or pid in relation
                and relation[pid] != oid
            ):
                continue
            pg = parts[pid][0]
            og = valid(geoms[ia])
            if not pg.area or not og.area:
                continue
            ratio = pg.intersection(og).area / pg.area
            if ratio < 0.58 and pid not in relation:
                continue
            score = round(ratio, 2) / og.area**0.13
            if pid in matches and matches[pid][0] >= score:
                continue
            matches[pid] = (score, oid)
            outlines[oid] = og, ot
    byparent = defaultdict(list)
    for k, (_, parent) in matches.items():
        byparent[parent].append(k)
    group = {}
    hidden = set()
    special = {}
    for oid, children in byparent.items():
        og, ot = outlines[oid]
        for child in children:
            group[child] = (oid, ot)
        feet = [
            parts[c][0]
            for c in children
            if parts[c][1].get("min_height", "0") in ("0", "0.0", "0 m", "0.00")
            and parts[c][1].get("building:min_level", "0") == "0"
            and parts[c][1].get("building:part") not in ("roof", "steps", "balcony")
        ]
        union = sh.union_all(feet)
        ratio = og.intersection(union).area / og.area
        if ot.get("name") in [
            "Varso Tower",
            "Q22",
            "Skyliner",
            "Pałac Kultury i Nauki",
            "Złota 44",
            "Warsaw Spire",
            "Warsaw Unit",
            "PGE Narodowy",
            "Warszawa Centralna",
            "Stadion Narodowy",
        ]:
            print(
                oid,
                ot.get("name"),
                len(children),
                len(feet),
                round(ratio, 3),
                round(
                    og.intersection(sh.union_all([parts[c][0] for c in children])).area
                    / og.area,
                    2,
                ),
                flush=True,
            )
        if ratio > 0.70:
            hidden.add(oid)
        elif ratio > 0.18:
            diff = og.difference(union)
            if not diff.is_empty and diff.area / og.area > 0.10:
                special[oid] = sh.to_wkb(diff)
    result = (group, hidden, special)
    print(
        "Grouped",
        len(group),
        "/",
        len(parts),
        "parents",
        len(byparent),
        "suppressed",
        len(hidden),
        "modified",
        len(special),
        "seconds",
        monotonic() - t0,
        flush=True,
    )
    Path("stage/grouping.pkl").write_bytes(pickle.dumps(result, protocol=5))


if __name__ == "__main__":
    build()
