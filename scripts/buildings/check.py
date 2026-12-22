import gzip
from collections import Counter

import mapbox_vector_tile as mvt
import mercantile
from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from pmtiles.reader import MmapSource, Reader, all_tiles


def verify(path, full=True):
    with open(path, "rb") as f:
        source = MmapSource(f)
        r = Reader(source)
        print(r.header(), r.metadata()["statistics"])
        for lon, lat in [
            (21.0062, 52.2318),
            (21.0000, 52.2289),
            (20.9843, 52.2323),
            (21.047, 52.239),
            (21.1042, 52.1932),
            (21.0181, 52.0616),
            (21.026, 52.246),
        ]:
            x, y, _ = mercantile.tile(lon, lat, 15)
            raw = r.get(15, x, y)
            if raw is None:
                print("Empty at", lon, lat)
                continue
            data = mvt.decode(gzip.decompress(raw))
            b = data.get("building", {}).get("features", [])
            rd = data.get("road", {}).get("features", [])
            print(
                x,
                y,
                len(b),
                len(rd),
                [
                    (
                        i["id"],
                        i["properties"].get("name"),
                        i["properties"]["render_height"],
                        i["properties"].get("group"),
                        i["properties"]["type"],
                    )
                    for i in sorted(b, key=lambda e: -e["properties"]["render_height"])[
                        :4
                    ]
                ],
            )
        if full:
            counts = Counter()
            for tileidx, raw in all_tiles(source):
                tile = v.tile.FromString(gzip.decompress(raw))
                for layer in tile.layers:
                    assert layer.extent == 8192
                    for feat in layer.features:
                        assert len(feat.geometry) > 0
                    counts[layer.name] += len(layer.features)
            print("Decoded all features", counts)


if __name__ == "__main__":
    verify("buildings.pmtiles")
