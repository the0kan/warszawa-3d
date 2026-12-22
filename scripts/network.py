"""Generate metro-scale road lighting, rails, settlements and hydrography from OSM."""
import json,gzip,sys,osmium as o
from shapely import from_wkb
from shapely.geometry import box
from shapely.ops import transform
import math
a=[[],[],[],[],[],[],[],[]]
bb=box(20.3,51.72,21.64,52.64)
w=o.geom.WKBFactory()
fp=o.FileProcessor(sys.argv[1]).with_locations('sparse_mem_array').with_areas(o.filter.KeyFilter("natural","water","landuse","leisure")).with_filter(o.filter.EntityFilter(o.osm.AREA|o.osm.WAY)).with_filter(o.filter.KeyFilter("highway","natural","leisure","railway","landuse"))
for el in fp:
 t=el.tags
 if el.is_way():
  h=t.get("highway")
  r=t.get('railway')
  kind=4 if h in ("motorway","trunk","primary") else 5 if h in ("secondary","tertiary","primary_link","motorway_link","trunk_link") else 6 if r in ("rail","tram") else 7 if h in ('residential','unclassified','living_street') else None
  if kind is None or 'tunnel' in t or not el.nodes or not el.nodes[0].location.valid():continue
  p=el.nodes[0]
  if not (20.3<p.lon<21.64 and 51.72<p.lat<52.64): continue
  try:geo=from_wkb(bytes.fromhex(w.create_linestring(el))).simplify(.000085)
  except:continue
  if geo.length<.0004: continue
  a[kind].append(list(geo.coords))
 elif el.is_area():
  n=t.get("natural");l=t.get("landuse")
  kind=3 if n=='water' else 1 if n in ('wood','scrub') or l=='forest' or t.get('leisure')=='park' else 2 if l in ('residential','industrial','commercial','retail') else None
  if kind is None:continue
  try:geo=from_wkb(bytes.fromhex(w.create_multipolygon(el)))
  except:continue
  if not geo.intersects(bb) or geo.area<.000001:continue
  for poly in geo.geoms:
   if poly.area>.000001:a[kind].append(list(poly.simplify(.000075).exterior.coords))
for lay in a:
 for i,ls in enumerate(lay):
  lay[i]=[round((v-[21,52][j])*1e5) for pt in ls for j,v in enumerate(pt)]
print(list(map(len,a)))
with gzip.open('public/data/network.json.gz','wt') as f:json.dump(a,f,separators=(',',':'))
