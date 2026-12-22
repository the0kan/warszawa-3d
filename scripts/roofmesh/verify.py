"""Audit every gzipped tile against the shipping PMTiles file independently of staging."""

import gzip
import hashlib
import json
from collections import Counter

import numpy as np
import shapely as sh
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from match import METER, OUTPUT, PM, WIDTH, decode, unpack
from pmtiles.reader import MmapSource, all_tiles


def check(key, raw):
    tile = unpack(OUTPUT / (key + ".json.gz"))
    layers = v.tile.FromString(gzip.decompress(raw)).layers
    layer = next(layer for layer in layers if layer.name == "building")
    assert layer.extent == WIDTH
    vals = [t.ListFields()[0][1] for t in layer.values]
    areas = []
    roofs = []
    nt = nw = 0
    for ft in layer.features:
        oid = str(ft.id)
        if oid not in tile:
            continue
        p = {layer.keys[a]: vals[b] for a, b in zip(ft.tags[::2], ft.tags[1::2])}
        rise, roof, wall = tile.pop(oid)
        assert not p.get("group") and p["render_min_height"] == 0
        assert rise >= 65 and rise <= round(p["render_height"] * 100) - 170
        rings = decode(ft.geometry)
        assert len(rings) == 1
        polygon = sh.Polygon(rings[0])
        assert polygon.is_valid
        areas.append(polygon)
        xyz = np.asarray(roof, dtype=float).reshape(-1, 3, 3)
        fascia = np.asarray(wall, dtype=float).reshape(-1, 3, 3)
        assert np.isfinite(xyz).all() and np.isfinite(fascia).all()
        assert xyz[:, :, 2].min() == 0 and xyz[:, :, 2].max() == rise
        assert fascia[:, :, 2].min() >= 0 and fascia[:, :, 2].max() == rise
        nt += len(xyz)
        nw += len(fascia)
        # World-space Y in the renderer is the opposite of tile-space Y.
        normals = np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0])
        assert np.all(normals[:, 2] < 0)
        wall_norm = np.cross(fascia[:, 1] - fascia[:, 0], fascia[:, 2] - fascia[:, 0])
        assert np.all(wall_norm[:, 2] == 0) and np.all(
            np.abs(wall_norm[:, :2]).sum(axis=1) > 0
        )
        triangles = sh.polygons(xyz[:, :, :2])
        shell = sh.coverage_union_all(triangles)
        # Check both excess area and gaps. Duplicate interior triangles do not count as coverage.
        assert shell.is_valid and shell.geom_type == "Polygon"
        assert abs(shell.area - sh.area(triangles).sum()) < 1.0e-5
        roofs.append(shell)
    assert not tile, (key, "mesh ID missing from PMTiles", list(tile)[:4])
    deviations = sh.area(sh.symmetric_difference(areas, roofs))
    delta = deviations / sh.area(areas)
    assert np.max(delta) <= 0.00012
    return (
        len(areas),
        nt,
        nw,
        float(np.max(delta)),
        float(np.max(deviations)) * METER**2,
    )


def main():
    manifest = json.loads((OUTPUT / "index.json").read_text())
    assert manifest["archiveSha256"] == hashlib.sha256(PM.read_bytes()).hexdigest()
    keys = set(manifest["tiles"])
    actual = {
        str(f.relative_to(OUTPUT))[: -len(".json.gz")]
        for f in OUTPUT.glob("*/*.json.gz")
    }
    assert keys == actual
    worst = mt = 0
    counts = Counter()
    with PM.open("rb") as f:
        for (z, i, j), raw in all_tiles(MmapSource(f)):
            key = f"{i}/{j}"
            if key not in keys:
                continue
            assert z == 15
            nb, nr, nw, delta, d = check(key, raw)
            counts.update(buildings=nb, roofTriangles=nr, fasciaTriangles=nw)
            worst = max(delta, worst)
            mt = max(mt, d)
            keys.remove(key)
            if len(keys) % 200 == 0:
                print(len(keys), "tiles left", flush=True)
    assert not keys and all(n == manifest[k] for k, n in counts.items())
    print(dict(counts))
    print(
        "Largest symmetric difference",
        round(worst * 100, 6),
        "percent,",
        round(mt, 5),
        "square meters",
    )


if __name__ == "__main__":
    main()
