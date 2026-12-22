# Central Warsaw surface survey

Four [GUGiK](https://www.geoportal.gov.pl/) 2025 sheets supply terrain (NMT 83233) and surface heights (NMPT 83232). The source is GK-FOTO.6201.5.2025. All eight EPSG:2180 / EVRF2007 input URLs and sheet IDs are in `download.py`. The output is registered against the current building archive with 2025 orthophotos. Use a fresh work directory when changing vintages.

With Python 3.11+, NumPy, Shapely 2, Rasterio, SciPy, pmtiles and mapbox-vector-tile, run from the project root.

```sh
python3 scripts/ortho/detail.py
python3 scripts/ortho/mosaic.py work/ortho
python3 scripts/survey/download.py
python3 scripts/survey/derive.py
```

The imagery script reads the 40 cm overview of each of nine PZGiK TIFFs and reprojects to 1024 px Web Mercator z15 tiles. The surface pipeline subtracts the terrain and checks overlap and height compatibility. It excludes compounds, uncertain matches and tall structures. Near the footprint boundary, missing heights are interpolated from valid interior samples. The mesh models ridges and irregularities at an aerial viewing scale. Equipment, trees or adjacent structures may affect returns.

The release contains 3,918 accepted height samples, 3,435 of them with triangulated roof surfaces. There are 28,547 canopy candidates based on height maxima and photograph colour outside the mapped buildings. Counts describe the survey before duplicate suppression and landmark overrides. No remote WMTS tile is stored in this dataset.
