[Warszawa 3D](../README.md) · [Polski](README.pl.md) · [Data sources](DATA.md)

# Working on the atlas

Use Node.js 24 and npm. The checked-in files under [public/data](../public/data/) let you work on the renderer without rebuilding any geographic layers. Only the optional data importers require Python.

## Local workflow

| Command          | Result                                                                                                         |
| ---------------- | -------------------------------------------------------------------------------------------------------------- |
| `npm ci`         | Install the locked dependencies.                                                                               |
| `npm run dev`    | Start Vite on the loopback interface.                                                                          |
| `npm run check`  | Build production assets, run the Node test suite, validate every street tile and simulate close-range traffic. |
| `npm start`      | Serve the last production build on the first available local port, starting at 5190.                           |
| `npm run format` | Format the application source, tests and server.                                                               |

Append `?lang=pl` or `?lang=en` to the URL to choose a language. The viewer remembers the language selected in the UI. For a repeatable camera position, press `Home` on a desktop or choose a saved view in **Places**.

## How a frame is built

When the camera moves, the atlas selects the cells that intersect the view. Separate workers prepare buildings and streets while the main thread controls the camera, simulation and WebGL scene.

| Stage                  | Implementation                                                                                                                                                                                                                                     |
| ---------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Coordinates and height | [geo.js](../src/geo.js) converts geographic positions to local metres. [terrain.js](../src/terrain.js) samples the terrain and uses the detailed central survey where available.                                                                   |
| Buildings              | [city.js](../src/city.js) schedules visible tiles. [city.worker.js](../src/city.worker.js) reads PMTiles ranges, matches surveyed roofs and produces geometry buffers.                                                                             |
| Landmarks              | [towers.js](../src/towers.js), [monuments.js](../src/monuments.js) and [projects.js](../src/projects.js) construct individual landmarks.                                                                                                           |
| Street life            | [streets.worker.js](../src/streets.worker.js) decodes street geometry. [streets.traffic.js](../src/streets.traffic.js) advances vehicles and supplies a tracking camera. [publicSpace.js](../src/publicSpace.js) places furniture and pedestrians. |
| Light and rendering    | [world.js](../src/world.js) calculates the sun direction for Warsaw local time and draws shadows. [shaders.js](../src/shaders.js) shades surfaces and [lens.js](../src/lens.js) applies the final screen effects.                                  |
| Interaction            | [main.js](../src/main.js) connects controls to the scene. The [search worker](../src/search.worker.js) queries local names and addresses. [overlay.js](../src/overlay.js) draws the map overlay.                                                   |

## Verify a change

Run `npm run check` from the repository root. [GitHub Actions](../.github/workflows/ci.yml) runs the same command on pushes to main and on pull requests. The [atlas tests](../tests/atlas.test.mjs) cover coordinates, platform zones, dataset integrity, range requests, landmark geometry and localisation. Run `npm run build` before using `npm test` on its own because the server test requests the production entry page.

For rendering changes, compare these views in both languages.

1. Choose **Varso Tower** and inspect the neighbouring rooftops while orbiting.
2. Open **Rondo ONZ**. Check tracks and crossings at noon and again after sunset. Follow a tram, then drag to exit.
3. Search for `M2` and turn on the fare zones. Zoom out to the regional view, then return to the centre.
4. Save a PNG and check the map overlay and provider attribution.

Run `node scripts/streets/traffic-test.mjs` to exercise the wider traffic view. See the [street tests](../scripts/streets/README.md#verification) for the assertions and simulation duration.

## GitHub Pages

[Open the atlas](https://the0kan.github.io/warszawa-3d/). On pushes to `main`, [Atlas checks](../.github/workflows/ci.yml) uploads the tested `dist` directory and publishes it to GitHub Pages. Pull requests run the checks without publishing. To redeploy the current revision, run the workflow manually on `main`.

## Serving a production build

```sh
npm run build
npm start
```

Open the URL printed by the server. Stop it with `Ctrl+C`. The [local server](../serve.mjs) reads application assets from `dist` and prefers the shared files in `public/data` when available. Run the build again after changing the viewer.

To host the static app, serve the complete `dist` directory over HTTP. Its relative asset URLs also support a subdirectory. Verify that the host honours byte ranges for `.pmtiles` and serves precompressed `.gz` files as binary assets without a second layer of compression. Opening the HTML directly skips the HTTP requests needed for streaming.

```sh
curl -I -H 'Range: bytes=0-126' http://127.0.0.1:5190/data/buildings.pmtiles
```

The expected response includes `206 Partial Content`, a `Content-Range` starting with `bytes 0-126/` and a content length of 127 bytes. Substitute the port from your terminal if 5190 is busy.

## Updating the map

The repository includes processed layers. Upstream files can change or disappear. Before refreshing a layer, check its survey date, retain the provider credits and keep dependent layers on compatible editions. Review the [coverage notes](DATA.md) when changing counts or dates.

- [Buildings and heights](../scripts/buildings/README.md) · [Roof surfaces](../scripts/roofmesh/README.md) · [Elevation](../scripts/elevation/build.py)
- [Central survey and orthophotos](../scripts/survey/README.md) · [Landmark meshes](../scripts/towers/README.md)
- [Street geometry](../scripts/streets/README.md) · [Public transport and fare zones](../scripts/zones/README.md)
