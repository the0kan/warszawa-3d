"""Decode every MVT building for a reproducibility check."""

import gzip
from collections import Counter

from mapbox_vector_tile.Mapbox import vector_tile_pb2 as v
from pmtiles.reader import MmapSource, Reader, all_tiles


def audit(path):
    with open(path, "rb") as f:
        source = MmapSource(f)
        counts = Counter()
        md = Reader(source).metadata()["statistics"]
        high = Counter()
        levels = Counter()
        roofs = Counter()
        years = Counter()
        maxx = 0
        bad = Counter()
        samples = []
        for tid, raw in all_tiles(source):
            t = v.tile.FromString(gzip.decompress(raw))
            for layer in t.layers:
                counts[layer.name] += len(layer.features)
                if layer.name != "building":
                    continue
                names = layer.keys
                values = [x.ListFields()[0][1] for x in layer.values]
                for ft in layer.features:
                    tags = ft.tags
                    props = {names[k]: values[v] for k, v in zip(tags[::2], tags[1::2])}
                    h = props["render_height"]
                    lo = props["render_min_height"]
                    rh = props["roof_height"]
                    assert 0 <= lo < h <= 355, (ft.id, props)
                    assert 0 <= rh <= h - lo + 0.01, (ft.id, props)
                    counts[props["src"]] += 1
                    if h > 90:
                        high[props["src"]] += 1
                    if "survey_year" in props:
                        years[props["survey_year"]] += 1
                    if "roof_year" in props:
                        roofs[props["roof_shape"]] += 1
                    if "levels" in props:
                        levels[props["src"]] += 1
                    x = y = 0
                    cmds = ft.geometry
                    idx = 0
                    first = True
                    while idx < len(cmds):
                        assert cmds[idx] == 9
                        count = cmds[idx + 3] >> 3
                        u = cmds[idx + 1]
                        v_ = cmds[idx + 2]
                        ax = px = x = x + ((u >> 1) ^ -(u & 1))
                        ay = py = y = y + ((v_ >> 1) ^ -(v_ & 1))
                        idx += 4
                        area = 0
                        for j in range(count):
                            u = cmds[idx]
                            v_ = cmds[idx + 1]
                            idx += 2
                            x += (u >> 1) ^ -(u & 1)
                            y += (v_ >> 1) ^ -(v_ & 1)
                            maxx = max(maxx, abs(x - 4096), abs(y - 4096))
                            area += px * y - py * x
                            px = x
                            py = y
                        area += px * ay - py * ax
                        if area == 0:
                            bad["zero"] += 1
                        if first and area <= 0:
                            bad["negative"] += 1
                            if len(samples) < 3:
                                samples.append((ft.id, props))
                        first = False
                        assert cmds[idx] == 15
                        idx += 1
        print(
            "max deviation",
            maxx,
            "bad",
            bad,
            "samples",
            samples,
            "counts",
            counts,
            "loD2",
            roofs,
            "high",
            high,
            "ALS",
            years,
        )
        assert not bad, bad
        assert maxx <= 12288, "Building reaches outside its one-tile buffer"
        assert sum(roofs.values()) == md["lod2_roofs"]
        assert sum(years.values()) == md["als"]

        for k, vv in counts.items():
            assert md[k] == vv


if __name__ == "__main__":
    audit("buildings.pmtiles")
