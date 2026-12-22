"""Offline geometry validation after generating the Warsaw snapshot.

Run with uv run --with 'shapely>=2.1' --with numpy python scripts/zones/validate.py
"""
from collections import Counter
import json
from pathlib import Path
import numpy as np
import shapely as sh

ROOT = Path(__file__).resolve().parents[2] / "public" / "data"

def read(name):
    return json.loads((ROOT/name).read_text(encoding="utf-8"))

def validate():
    info = read('transit.json')
    stops = read('transit-stops.geojson')['features']
    routes = read('transit-routes.geojson')['features']
    zones = read('zones.geojson')['features']
    assert len(stops) == info['stops']
    assert len(routes) == info['routes']
    assert len({f['properties']['id'] for f in stops}) == len(stops)
    assert len({f['properties']['id'] for f in routes}) == len(routes)
    assert Counter(f['properties']['mode'] for f in routes) == info['modes']
    assert Counter(f['properties']['zone'] for f in stops) == info['zones']
    by_id={f['properties']['id']: f['properties']['mode'] for f in routes}
    for f in stops:
        ids = f['properties']['lines'].split(',')
        assert f['properties']['mode'] in {by_id[k] for k in ids}
    areas={f['properties']['zone']:sh.geometry.shape(f['geometry']) for f in zones}
    assert set(areas)=={'1','2'}
    assert all(g.is_valid and g.area > 0 for g in areas.values())
    assert areas['1'].intersection(areas['2']).area < 1e-9
    full = sh.union_all(list(areas.values()))
    areas['1+2']=full
    for z,area in areas.items():
        sh.prepare(area)
        coords=sh.points([f['geometry']['coordinates'] for f in stops if f['properties']['zone']==z])
        assert np.all(sh.covers(area,coords)),f"Stop outside {z}"
    for f in routes:
        g=sh.geometry.shape(f['geometry'])
        assert g.is_valid and g.length>0 and full.covers(g),f['properties']['id']
    print(f"{len(routes)} line geometries and {len(stops)} platform records OK. Zones are disjoint, with no misplaced platforms.")

if __name__=="__main__":
    validate()
