# Warsaw landmark models

The six meshes in `src/towers.js` use the city renderer’s metre-based geographic projection and terrain heights. Their source outlines and part heights come from the project’s local buildings archive derived from [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) and GUGiK. The generated geographic extracts are available under the [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

| Landmark | Mapped group | Reconstructed features |
| --- | --- | --- |
| Varso Tower | 1387788666 | Setbacks, planted terrace, lookout, 310 m spire |
| Złota 44 | 66136496 | Podium, bowed glazed sail and sloping crown |
| Warsaw Spire | 512664678 | Tapered shaft, flared outer wings and masts |
| InterContinental | 61223382 | Raised wing, supporting leg and hotel facade |
| Warszawa Centralna | 734983584 | Glass hall, wings, entrance canopies, roof and lettering |
| Złote Tarasy | 61223374 | Glass canopy, entrance drum, Lumen and Skylight |

The station and mall start from 44 and 36 mapped parts respectively. The free-form glass shell covers the polygon of way 475149146. Its 4,788 individually angled triangles approximate the published pane count. The support geometry, glass, window interiors, lights, vegetation and rooftop equipment are visual interpretations. These meshes are intended for an aerial map. They are unsuitable for surveying, architectural fabrication or determining current occupancy.

The browser samples a 3 m height field for nearby building reflections. It holds a single height per cell, so it cannot reproduce transparent surfaces, openings or detailed reflected facades. The two generated JavaScript modules load locally with the app.

## Regeneration

From the repository root, install the project’s Node dependencies and a Python environment with NumPy, SciPy and Shapely 2. Run the commands in order.

```sh
python3 scripts/towers/shell.py
node scripts/towers/reflections.mjs
```

The Python script calls `parts.mjs`, checks that the projected panel area equals the source polygon and writes `src/towersParts.js`. The Node script uses that mesh and the local building archive to rebuild `src/towersGrid.js`. No Python runtime is needed to use the viewer.

## Architectural references

- [Studio Libeskind, Złota 44](https://libeskind.com/work/zlota44/)
- [Varso Place, the sky garden](https://varso.com/en/location/amenities/stories-news/news-list/sky-garden-at-varso-tower-is-taking-shape)
- [Permasteelisa Group, Varso Tower](https://www.permasteelisagroup.com/project/varso-tower/)
- [CTBUH, Warsaw Spire](https://www.skyscrapercenter.com/building/warsaw-spire/1262)
- [Waagner Biro, Złote Tarasy](https://www.wb-sg.com/projects/zlotetarasy/)
- [Zeman, Złote Tarasy](https://zeman-group.com/projects/office-entertainment-and-shopping-center-zlote-tarasy/)
- [TU Delft, Innovative Joints for Gridshells, page 34](https://pure.tudelft.nl/ws/portalfiles/portal/68971929/Report_L.P.L.vanderLinden_2015_InnovativeJointsforGridshells_2_.pdf#page=34)
- [Metro Warszawa, historical designation of Warszawa Centralna](https://metrowarszawa.gazeta.pl/metrowarszawa/7%2C141637%2C25031263%2Cdworzec-centralny-w-rejestrze-zabytkow-wroci-tam-slynna-fontanna.html)
