# Building and road archive

The viewer reads `public/data/buildings.pmtiles` through HTTP byte ranges. To rebuild with Python 3.11 or later, work in this directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py
.venv/bin/python coverage.py ../../public/data
```

The build verifies downloads against `inputs.sha256`, uses a disposable staging directory and produces `buildings.pmtiles` here. Check `output.sha256` before updating the copy in `public/data`. Differences in GEOS and gzip can change the bytes. The last command reports coverage for the files already in `public/data`. Historical downloads depend on provider retention.

The rectangular extract runs from 20.43 to 21.53 E and from 51.80 to 52.55 N. It contains 917,295 building and building-part records and 283,366 surface road segments in 10,003 occupied tiles. A representative interior point of each building record assigned 265,562 to the Zone 1 approximation, 366,436 to Zone 2 and 285,297 to the surrounding area. A footprint, upper floors and spire may be separate records.

| Base height source | Key | Records |
| --- | --- | ---: |
| GUGiK laser survey match | als | 583,507 |
| OpenStreetMap height | osm | 7,274 |
| Floor count estimate | levels | 213,806 |
| Building class estimate | estimate | 112,708 |

The building database is available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Credit [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Geofabrik Mazowieckie](https://download.geofabrik.de/europe/poland/mazowieckie.html), 21 December 2026 at 21:22 UTC, and [GUGiK 3D buildings](https://www.geoportal.gov.pl/pl/dane/inne-dane/modele-3d-budynkow/). LoD1 2024 combines BDOT10k footprints and laser surveys from 2011, 2015, 2018, 2019 and 2023. A median laser return can differ from a peak or spire height. LoD2 2017 supplies 32,226 supplemental roof attributes measured in 2012. The independent roof surface layers and the newer central survey are described in their own directories.

OSM footprints and their related parts are grouped before extrusion. The pipeline removes underground geometry and invalid polygons. Height matches require overlap above 57% of the larger footprint and compatibility with mapped levels. Roof attribute matches use an 84% threshold and compatible heights. The final checks audit tile counts, polygon winding and height ranges.

PMTiles v3 stores gzipped MVT at z15 with extent 8192. Buildings crossing tile boundaries reside in one tile. Heights are metres. Building IDs are twice the OSM way ID, or twice the relation ID plus one. The group field identifies a parent building. Roads retain way IDs and may span multiple tiles. Missing lane counts are estimated. Detailed road meshes and traffic use the separate streets layer.
