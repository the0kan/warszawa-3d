# Warsaw street geometry and simulated traffic

The street layer uses [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) data from [Geofabrik's Mazowieckie extract](https://download.geofabrik.de/europe/poland/mazowieckie.html). The source file reports a replication time of 2026-12-21 21:22:51 UTC. The derived street database under `public/data/streets/` is distributed under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).

The extract covers a rectangular working area from 20.43° to 21.53° east and 51.80° to 52.55° north. It extends beyond Warsaw. Coverage follows the available Mazowieckie map features inside this window. Fare boundaries are independent of the street network. The timestamp identifies the database snapshot. Individual features can have older survey dates or missing attributes.

The supplied layer contains 363,901 sections, including 182,160 footway sections, 8,284 cycleway sections and 1,763 tramway sections. Counts describe the encoded sections. One street can contribute many sections. The extraction found 39,214 road ways with an explicit lane count. The arrow overlay includes 18,927 markings generated from compatible one-way turn lane tags. The lamp index reuses 58,703 mapped points from the atlas.

## Rebuilding the data

Run from the root of the project. Python 3.10 or later and the `osmium` package are required for rebuilding. The existing `public/data/trees.json.gz` file supplies lamp coordinates. Use the same OSM snapshot as the rest of the atlas when rebuilding.

```sh
python3 -m pip install osmium==4.4.0
python3 scripts/streets/build.py /path/to/mazowieckie.osm.pbf
python3 scripts/streets/markings.py /path/to/mazowieckie.osm.pbf
```

With no path argument, both scripts read `work/buildings/province.osm.pbf`. The shipped data is ready to use. Runtime loading needs neither Python nor access to the PBF.

## Rendering and limitations

- The builder joins ways at shared node IDs, respecting travel direction and access flags. At forks it favours a straight continuation on the same road. Path segments are capped at about 1.76 km so the client can load just the surrounding 1.6 km cells. Their quantized coordinates have 0.1 m precision. Positional accuracy depends on source surveys.
- A worker converts linework to meshes with mitred corners, projected kerbs, crossings, road paint, bridge edges, railway sleepers, tram contact wires and poles. Elevation and crossfall follow the same terrain function used by the rest of the atlas. General bridge clearance and pier spacing are estimates. The dedicated Świętokrzyski model supplies its own deck.
- Directional arrows come from compatible `turn:lanes` values. Lane count, width, surface, speed and sidewalks use OSM tags where available. Road-class defaults supply missing dimensions. Paint geometry, traffic lights, signal timing and lamp shapes are visual estimates. Junctions use shared centrelines and tapered markings. Some overlap or clipping may occur near complex interchanges, steep slopes and the boundaries of terrain surveys.
- Traffic is a deterministic animation. Cars follow lanes and account for nearby vehicles in their own lane. They accelerate, brake and stop at simulated signals. Five-section trams trace mapped rails. Buses use connected paths containing OSM bus route members. Transit vehicles can pause at mapped stop positions. Speeds, departure times, signal phases and positions are simulated. The layer has no live timetable, traffic feed, precise lane turn routing or junction conflict solver. Actors fade and recycle at the ends of their paths.
- Underground roads, most driveways, indoor routes and pedestrian crossing segments drawn through road surfaces are omitted. Crossing node tags control the zebra markings.

## Verification

Run the following checks after installing the project's JavaScript dependencies. Tests use Node.js 24 and read the actual shipped terrain files.

```sh
node scripts/streets/validate.mjs --full
node scripts/streets/traffic-test.mjs
node scripts/streets/traffic-test.mjs --near
```

The first command checks geometry, indices, positions, camber and cumulative distances in all cells. Each traffic test simulates 72 seconds in 25 central cells, checks vehicle motion and stop behaviour, and verifies that the traffic toggle hides all active instances. The near view also checks the detailed passenger car models.

Run `python3 scripts/streets/public_space.py /path/to/mazowieckie.osm.pbf` from the project root to build the separate furniture and walking layer. It contains mapped nodes and short ways for benches, bins, bicycle parking and public transport shelters. Positions are based on map data. Where orientation, size and model are absent the viewer uses standard examples and approximate bearings. Pedestrians walk on selected stretches of surface footways and pedestrian streets. Counts, appearances, speeds and turnaround points are illustrative.
