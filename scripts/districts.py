"""Extract Warsaw districts and selected surrounding municipalities from Geofabrik OSM."""
import gzip
import json
from pathlib import Path
import sys
import osmium as osm
import shapely as sh

out = Path(__file__).resolve().parents[1] / 'public' / 'data'
towns = json.loads((out / 'transit.json').read_text())['municipalities']
names = {t['teryt'][:6]: t['name'] for t in towns if t['name'] != 'Warszawa'}
items = []
w = osm.geom.WKBFactory()
fp = (osm.FileProcessor(sys.argv[1]).with_locations('sparse_mem_array')
      .with_areas(osm.filter.KeyFilter('admin_level'))
      .with_filter(osm.filter.EntityFilter(osm.osm.AREA)))
for area in fp:
    tag = area.tags
    code = tag.get('teryt:terc','')
    level = tag.get('admin_level')
    if not ((level == '9' and code.startswith('1465')) or
            (level in ('7','8') and code[:6] in names)):
        continue
    g = sh.from_wkb(bytes.fromhex(w.create_multipolygon(area)))
    name = tag.get('name') if level == '9' else names[code[:6]]
    assert g.is_valid
    g = sh.simplify(g,0.000009,preserve_topology=True)
    geo = json.loads(sh.to_geojson(g))
    coordinates = geo['coordinates']
    if geo['type']=='Polygon':
        coordinates = [coordinates]
    items.append(dict(name=name,level=int(level),bounds=g.bounds,coords=coordinates))
print(len(items), [i['name'] for i in items])
assert len([i for i in items if i['level']==9]) == 18
with gzip.open(out/'districts.json.gz','wt') as f:
    json.dump(sorted(items,key=lambda i:-i['level']),f,separators=(',',':'),ensure_ascii=False)
