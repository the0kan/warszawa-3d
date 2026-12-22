[Warszawa 3D](../README.md) · [Polski](README.pl.md) · [Development](DEVELOPMENT.md)

# Where the geometry comes from

The atlas combines datasets collected in different years. Try selecting a building near Rondo ONZ. Its outline, height and roof can come from three different surveys. The date in the viewer sets the position of the sun and the seasonal colour of trees.

## Extent

The building and street extract spans 20.43–21.53° E and 51.80–52.55° N. This rectangle extends beyond both Warsaw fare zones. The atlas streams detailed geometry near the camera, so zoom in from the regional overview to see individual streets.

| Approximate area     | Building and building-part records | Public transport platforms |
| -------------------- | ---------------------------------: | -------------------------: |
| Zone 1               |                            265,562 |                      4,896 |
| Zone 2               |                            366,436 |                      1,997 |
| Shared between zones |                                  — |                         96 |
| Surrounding area     |                            285,297 |                          — |
| **Total**            |                        **917,295** |                  **6,989** |

Each building record belongs to the area containing its representative interior point. One tower can contribute several records. A platform has a zone code in the transit feed. The shaded areas use municipal boundaries and nearest-stop estimates in mixed municipalities. Use [WTP’s official map](https://www.wtp.waw.pl/mapy-schematy/granice-stref-biletowych/) for fare decisions. See the [zone methodology](../scripts/zones/README.md) and [transport manifest](../public/data/transit.json).

## Source editions

| Layer              | Snapshot and scope                                                                                                                                                                                                                                                                                                                                                                                         |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Base geography     | [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [Geofabrik Mazowieckie](https://download.geofabrik.de/europe/poland/mazowieckie.html), 21 Dec 2026 at 21:22 UTC. 917,295 building and building-part records across the bounding rectangle. 526,611 indexed addresses                                                                                                              |
| Elevation          | [GUGiK](https://www.geoportal.gov.pl/) 2025 terrain and surface survey in four central sheets, with regional [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) at approximately 50 m spacing. European terrain produced using Copernicus data and information funded by the European Union, EU-DEM layers. See [attribution](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) |
| Roofs              | [GUGiK 3D buildings](https://www.geoportal.gov.pl/pl/dane/inne-dane/modele-3d-budynkow/). LoD1 2024 uses surveys from 2011–2023. 51,127 fitted roof models come from LoD2 2017, surveyed in 2012. The 2025 survey supplies 3,918 central height matches, including 3,435 triangulated roofs. The two roof datasets overlap                                                                                 |
| Aerial photography | [GUGiK / PZGiK orthophotos](https://www.geoportal.gov.pl/pl/dane/ortofotomapa-orto/), 2025 collection 83235. Nine TIFF overviews reprojected into 64 local 1024 px tiles. Geoportal WMTS loads additional imagery on demand. Its imagery date varies                                                                                                                                                       |
| Public transport   | [ZTM](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/) converted by [Mikołaj Kuranowski](https://mkuran.pl/gtfs/) on 22 Dec 2026. 324 routes and 6,989 platform records including 96 shared between zones. [PRG](https://www.geoportal.gov.pl/pl/dane/panstwowy-rejestr-granic-prg/) municipal boundaries                                                                                        |
| Streets            | 363,901 surface sections including 182,160 footway, 8,284 cycleway and 1,763 tramway sections. 58,703 mapped light points. Bus shapes use OpenStreetMap data. See [road layer notes](../scripts/streets/README.md)                                                                                                                                                                                         |
| Street furniture   | 27,369 bench, 12,724 bin, 9,667 bicycle parking and 4,770 public transport shelter records. Roofs, individual items, vehicle types, spacing, pedestrian paths and orientations can be estimated                                                                                                                                                                                                            |

## Reading a building

The base archive stores a height source for each record. The [building importer](../scripts/buildings/README.md) assigns 583,507 records a matching laser measurement and 7,274 a mapped OSM height. For the rest, it estimates height using a floor count (213,806) or building class (112,708). Central survey samples and landmark models can override the base result.

[Roof fitting](../scripts/roofmesh/README.md) transfers surveyed roof faces to newer plans when the two outlines match closely. The [2025 survey](../scripts/survey/README.md) contributes finer surfaces and 28,547 tree canopy candidates in four central sheets. A measurement can predate a renovation. A small rectangular house without a surveyed roof may have an inferred roof.

### Landmark models

Custom geometry includes the Palace crown and clocks, Varso Tower, Złota 44, Warsaw Spire, InterContinental, Warszawa Centralna, Złote Tarasy, PGE Narodowy, Most Świętokrzyski, Muzeum Sztuki Nowoczesnej, Upper One and TR Warszawa. The [model notes](../scripts/towers/README.md) explain how the glass roof at Złote Tarasy and other architectural details were reconstructed.

Construction stages are approximate. Sources include [STRABAG on the Upper One structure](https://www.strabag.pl/databases/internet/_public/content.nsf/web/PL-STRABAG.PL-PRASA-2026-Wiecha%20na%20realizowanym%20przez%20STRABAG%20kompleksie%20Upper%20One), [TR Warszawa at level +2](https://www.urbanity.pl/mazowieckie/warszawa/nowy-gmach-tr-warszawa-coraz-wyzszy-w-scianie-widac-juz-otwory-pod-wielkie-wrota%2Cw28680) and [Ilmet dismantling](https://architektura.muratorplus.pl/prezentacje/realizacje/postepuje-rozbiorka-ilmetu-znika-jeden-z-najbardziej-rozpoznawalnych-biurowcow-warszawy-aa-L9V6-fxbH-bMMh.html).

## What is simulated

- Traffic follows mapped paths with simulated spacing, stops and signals. The atlas receives no vehicle telemetry or passenger counts. The 324 route shapes show branches for buses, trams, metro and SKM.
- The renderer reconstructs façades, shopfronts, window layouts, reflections and interior lights. It estimates some street furniture orientations and vegetation. Close views can show clipping and overlapping objects.
- Time changes the shadows, Palace clocks and seasonal colours. Aerial photographs can show older shadows, vehicles and vegetation. Imagery seams can appear where source dates or resolutions change.

## Network access

Search queries stay in the browser. The repository includes central aerial imagery, regional vector data, building archives, addresses and transit information. With the app installed, those layers remain available through the local server without an internet connection. Zoomed views and areas outside the centre can lose ground detail.

When the aerial layer requests more imagery, Geoportal receives the tile coordinates of the viewed area and standard HTTP request metadata. The atlas makes no requests for live weather or traffic.

## Credits and reuse

- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). OSM-derived databases, including the street layer, building archive and OSM-based bus geometry, are available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
- [GUGiK / PZGiK](https://www.geoportal.gov.pl/) for orthophotography, terrain, building surveys and PRG boundaries. [City of Warsaw](https://mapa.um.warszawa.pl/) for municipal map references. European terrain uses Copernicus data and information funded by the European Union, EU-DEM layers. See the [terrain manifest](../public/data/elevation.json).
- [ZTM Warszawa](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/) and [Mikołaj Kuranowski](https://mkuran.pl/gtfs/) for the transit feed. The snapshot covers services from 22 December 2026 through 21 January 2027. Service varies by day.
- [Warsaw Vibe Voxel](https://github.com/stared/warsaw-vibe-voxel) inspired this project. The README images and time-lapse were rendered with the included atlas and local imagery.

Keep provider credits with redistributed data and review the terms of each source. [Third-party notices](../licenses/) cover the bundled libraries and fonts. The application code has no open-source licence.
