<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/warszawa-dusk.jpg">
  <img src="docs/media/warszawa-day.jpg" width="100%" alt="Warszawa 3D — Warsaw skyline with Varso Tower, Złota 44 and the Palace of Culture and Science">
</picture>

<p align="center">
  <a href="https://the0kan.github.io/warszawa-3d/?lang=en"><img src="docs/media/explore-en.svg" width="264" height="48" alt="Explore Warsaw in 3D"></a>
</p>

<p align="center">
  <strong>English</strong> · <a href="docs/README.pl.md">Polski</a>
  &nbsp;&nbsp;│&nbsp;&nbsp;
  <a href="#run-locally">Quick start</a> · <a href="#four-views-of-warsaw">Gallery</a> · <a href="docs/DATA.md">Data sources</a> · <a href="docs/DEVELOPMENT.md">Development</a>
</p>

# Warszawa 3D

Explore Warsaw in a browser, from the clock on the Palace of Culture and Science to the tram tracks at Rondo ONZ. **Warszawa 3D** combines mapped streets, surveyed roofs and custom landmark models in a Three.js scene that covers Warsaw and the surrounding WTP fare zones.

Choose one of **25 viewpoints**, follow a tram through the city centre or search for a suburban address. Select a building to see where its height came from. The interface is available in **Polish and English**.

## Run locally

Use [Node.js 24](https://nodejs.org/) and a browser with hardware acceleration, WebGL 2 and `DecompressionStream`. The repository includes the map data. You can start without an API key or a separate data import.

```sh
git clone https://github.com/the0kan/warszawa-3d.git
cd warszawa-3d
npm ci
npm run dev
```

Open the URL Vite prints. Choose **EN** or **PL** in the viewer. On macOS, you can also open `Start.command` after cloning. It installs dependencies and builds the viewer on first launch.

## Four views of Warsaw

| **01 · Varso Tower**                                                                                                 | **02 · Rondo ONZ**                                                                                                         |
| :------------------------------------------------------------------------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------- |
| [![Varso Tower and the rail corridor by Warszawa Centralna in daylight](docs/media/varso.jpg)](docs/media/varso.jpg) | [![Lit tram tracks and crossing traffic at Rondo ONZ](docs/media/onz-lights.jpg)](docs/media/onz-lights.jpg)               |
| **03 · PGE Narodowy**                                                                                                | **04 · Following a tram**                                                                                                  |
| [![The stadium roof, the Vistula and the bridges to the west](docs/media/stadium.jpg)](docs/media/stadium.jpg)       | [![A red and yellow tram travelling between street lamps at dusk](docs/media/tram-lights.jpg)](docs/media/tram-lights.jpg) |

All views were rendered in the atlas. Select a frame for the full image.

### A winter day on the Vistula

![Time-lapse of the sun crossing Warsaw as seen from the east bank of the Vistula, with Świętokrzyski Bridge in the foreground](docs/media/vistula.webp)

_22 December 2026 · Europe/Warsaw · 72 rendered frames._ Open **Places → Most Świętokrzyski** and drag the time slider to see the skyline light up. The date controls the sun and seasonal colours. Buildings stay fixed as the clock advances.

## Take a first trip

1. **Fly over the city.** Select **Flyover** for a 14-stop tour from the Palace to Pruszków. Drag to take control of the camera.
2. **Follow the rails.** Search for `Rondo ONZ`, wait for the tracks to load, then select the tram icon. Drag to leave the ride.
3. **Explore public transport.** Search for `M2` to trace the metro. Open **Zones** to see how platforms relate to WTP zones 1 and 2. Try `Pańska 3 Pruszków` to explore beyond Warsaw.

| Action             | Controls                                                                       |
| ------------------ | ------------------------------------------------------------------------------ |
| Move and zoom      | Drag or use arrow keys. Scroll, double-click or press `+` / `−` to zoom.       |
| Orbit and tilt     | Right-drag, hold `Shift` and drag, or use two fingers.                         |
| Search and inspect | Press `/` to search. Select a building, place or stop.                         |
| Compose a shot     | Press `H` to hide or restore controls. The camera button saves a PNG.          |
| Return             | Press `Esc` to close a panel or end a ride. Press `Home` for the opening view. |

## What the map shows

The regional extract includes **917,295 building and building-part records**, **526,611 indexed addresses** and **324 transit lines**. Individual buildings can contain several records. The highest level of survey detail is in central Warsaw.

The app simulates traffic, pedestrians and lighting. Zone outlines are approximate. Check [WTP’s fare map](https://www.wtp.waw.pl/mapy-schematy/granice-stref-biletowych/) before travelling. Searches run locally. Geoportal supplies additional aerial imagery over the network.

[Data dates and accuracy](docs/DATA.md) · [Architecture and tests](docs/DEVELOPMENT.md) · [Build checks](https://github.com/the0kan/warszawa-3d/actions/workflows/ci.yml)

## Credits

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) via [Geofabrik](https://download.geofabrik.de/europe/poland/mazowieckie.html). OSM-derived databases are available under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Terrain, buildings and aerial imagery from [GUGiK / PZGiK](https://www.geoportal.gov.pl/). Transport data from [ZTM Warszawa](https://www.ztm.waw.pl/pliki-do-pobrania/dane-rozkladowe/) via [Mikołaj Kuranowski](https://mkuran.pl/gtfs/).

Inspired by [Warsaw Vibe Voxel](https://github.com/stared/warsaw-vibe-voxel). See [full attribution](docs/DATA.md#credits-and-reuse) and [third-party notices](licenses/).
