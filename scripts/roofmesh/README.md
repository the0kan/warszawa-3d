# Warsaw roof surfaces

This layer fits existing GUGiK CityGML roof faces to newer OpenStreetMap outlines. It preserves local changes in height at ridges, valleys and stepped roof terraces. The source covers Warsaw municipality. Adjacent settlements and unmatched buildings use the main building layer.

## Snapshot and limitations

- [GUGiK 3D buildings](https://www.geoportal.gov.pl/pl/dane/inne-dane/modele-3d-budynkow/), [Warsaw LoD2 archive](https://opendata.geoportal.gov.pl/InneDane/Budynki3D/LOD2/1465_gml.zip), 2017 release. Each accepted building identifies **2012** as the source survey year. Registering a roof against a newer outline cannot confirm whether the roof has since changed.
- [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), Geofabrik Mazowieckie extract dated 21 December 2026. The derived database is available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- The layer contains 51,127 roofs across 869 zoom-15 tiles, including 35,568 compound roofs. It adds 799,023 roof triangles and 1,383,025 vertical triangles for gables, stepped joins and fascia.
- The model retains the source differences between vertex heights. It aligns the highest vertex to the current PMTiles render height for that object. The latter is often a laser-derived median, so it can underestimate the elevation of the ridge. Minor changes in pitch can result from fitting an old perimeter to a new one. Use the layer for visualization only.

## Matching

1. Read the building geometry and height metadata from the shipped archive. Exclude multipart footprints, courtyards, detached building parts, buildings known to postdate the survey and buildings with explicit OSM roof overrides.
2. Convert the EPSG:2180 ground and roof coordinates straight into zoom-15 tile coordinates. Each accepted footprint overlaps at least 85% of the larger of the two polygons. The threshold rises to 92% for heights estimated from use alone. The maximum accepted Hausdorff distance between ground outlines is about 1.85 m.
3. Compare the recent building height with the surveyed eave and ridge heights. Reject incompatible building heights, extreme roof rises or very low remaining walls.
4. Identify common corners, interpolate boundary points along matching sides and transport interior nodes with nearby vertices. Preserve all original roof faces. Reject reversed corner order, folded faces, overlaps, open seams and mismatched coverage. Triangulate each accepted face with constrained Delaunay triangulation. Fill discontinuous heights on shared edges with vertical surfaces.
5. Verify the resulting 3D triangles against their original PMTiles feature IDs and outlines. The largest observed symmetric difference between the projected roof and the PMTiles footprint is about 0.00131% by area. This measures registration precision and says nothing about changes after 2012.

## File format

`public/data/roofmesh/index.json` contains the list of available `i/j` keys, version data, source digests and totals. Only requested tiles need to be read.

`public/data/roofmesh/{i}/{j}.json.gz` is a gzipped JSON object mapping a PMTiles building ID to `[riseCm, roofTriangles, gableTriangles]`. Both arrays store independent triangles, with three `[u,v,dropCm]` vertices per triangle flattened in sequence.

- `u` and `v` are MVT coordinates relative to the owning tile's northwest corner, with extent 8192. An unclipped feature can extend outside the tile.
- `dropCm` is the downward distance from the highest roof vertex in centimetres.
- Draw the building walls to `render_height - riseCm / 100`. The two triangle arrays cover the remaining exterior. The vertical section needs a double-sided material.

## Reproduction

The application already contains the resulting tiles. To audit the supplied data without obtaining the survey archives, install the packages from `scripts/buildings/requirements.txt` under Python 3.11 and run the verification script from the project root.

```sh
python3 scripts/roofmesh/verify.py
```

For a complete rebuild, use the same `province.osm.pbf`, `gugik/lod2.zip` and `buildings.pmtiles` as the building pipeline. The first two inputs can be in `work/buildings/` or the building pipeline's `scripts/buildings/.cache/` directory. Check the digests against `scripts/buildings/inputs.sha256`. The main PMTiles archive belongs in `public/data/`.

```sh
python3 scripts/roofmesh/match.py
python3 scripts/roofmesh/mesh.py
python3 scripts/roofmesh/verify.py
```

The intermediate candidates are written to `work/roofmesh/`. If you change the input editions, update the snapshot metadata and review all inclusion thresholds before releasing a new bundle.
