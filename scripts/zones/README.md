# WTP fare areas and public transport

The supplied snapshot was built on 22 December 2026. Daily archives change. The release includes the original provider credits, dates and checksums in `public/data/transit.json`.

```sh
uv run --with 'shapely>=2.1' --with numpy --with pyproj python scripts/zones/build.py
uv run --with 'shapely>=2.1' --with numpy python scripts/zones/validate.py
```

[ZTM Warszawa](https://ztm.waw.pl) data was converted to [GTFS by Mikołaj Kuranowski](https://mkuran.pl/gtfs/). The bus geometries include [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). See [ZTM terms](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/). The converted feed includes metro and stop zone fields. The service period in this release runs from 22 December 2026 to 21 January 2027. Service can vary by day.

- 6,989 platform records include 4,896 in Zone 1, 1,997 in Zone 2 and 96 shared. Codes distinguish platforms at the same stop. Entrance and station group records are excluded.
- 324 geometries combine the distinct segments of each line, with the most common trip shape first. There are 289 bus lines, 28 tram lines, two metro lines and five SKM lines. Geometry simplification uses about 2.2 m for buses and 1 m for rail. KM and WKD special fare arrangements are outside this feed.
- 35 municipalities are derived from [GUGiK PRG](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/), WFS A03_Granice_gmin, converted from EPSG:2180 to WGS 84. In mixed municipalities, a Voronoi split assigns each area to the nearest single-zone stop. These polygons approximate service areas. The validator checks disjoint areas, containment of stops and routes, identifiers and single-zone assignments.

Use the [official WTP diagram](https://www.wtp.waw.pl/mapy-schematy/granice-stref-biletowych/) and [KM / WKD conditions](https://warszawa19115.pl/-/wspolny-bilet-ztm-km-wkd) for ticket validity.
