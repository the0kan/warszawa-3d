"""Count representative points inside the visualization's approximate zone polygons."""

import gzip
import json
import sys
from pathlib import Path

import numpy as np
import shapely as sh
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from pmtiles.reader import MmapSource, all_tiles

from partition import project


def locations(data):
    with (data / "buildings.pmtiles").open("rb") as f:
        for (_, x, y), raw in all_tiles(MmapSource(f)):
            for layer in v.tile.FromString(gzip.decompress(raw)).layers:
                if layer.name != "building":
                    continue
                for feature in layer.features:
                    cmds = feature.geometry
                    count = cmds[3] >> 3
                    a, b = cmds[1:3]
                    u = (a >> 1) ^ -(a & 1)
                    w = (b >> 1) ^ -(b & 1)
                    ring = [(u, w)]
                    for idx in range(4, 4 + count * 2, 2):
                        a, b = cmds[idx : idx + 2]
                        u += (a >> 1) ^ -(a & 1)
                        w += (b >> 1) ^ -(b & 1)
                        ring.append((u, w))
                    yield np.asarray(ring) + [x * layer.extent, y * layer.extent]


def count(data):
    polygons = json.loads((data / "zones.geojson").read_text())["features"]
    zones = [
        sh.transform(sh.geometry.shape(feature["geometry"]), project)
        for feature in polygons
    ]
    sh.prepare(zones)
    totals = np.zeros(len(zones), dtype=np.int64)

    def process(batch):
        ids = np.repeat(np.arange(len(batch)), list(map(len, batch)))
        points = sh.point_on_surface(
            sh.polygons(sh.linearrings(np.concatenate(batch), indices=ids))
        )
        totals[:] += np.array([np.sum(sh.contains(z, points)) for z in zones])

    batch = []
    for ring in locations(data):
        batch.append(ring)
        if len(batch) >= 20000:
            process(batch)
            batch = []
    if batch:
        process(batch)
    print({f["properties"]["zone"]: int(n) for f, n in zip(polygons, totals)})


if __name__ == "__main__":
    count(Path(sys.argv[1]))
