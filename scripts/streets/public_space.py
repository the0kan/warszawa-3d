"""Public furniture and footway centre lines. Source © OpenStreetMap contributors, ODbL 1.0."""
import osmium as oo, sys, json, gzip, math, collections, pathlib
source=sys.argv[1] if len(sys.argv)>1 else 'work/buildings/province.osm.pbf'
dest=pathlib.Path('public/data/streets/public.json.gz')
origin=math.radians(52.231764)
factor=6378137*math.cos(origin)
def xy(c):
 return [factor*math.radians(c.lon-21.00619),factor*(math.asinh(math.tan(math.radians(c.lat)))-math.asinh(math.tan(origin)))]
def inside(c):
 return c.valid() and 20.43<c.lon<21.53 and 51.8<c.lat<52.55
data=collections.defaultdict(list)
types={'bench':1,'waste_basket':2,'bicycle_parking':3,'shelter':4}
counts=collections.Counter()
def add(x,y,t,a=0,w=0):
 data[f'{round(x/400)}_{round(y/400)}'].extend([round(x*10),round(y*10),t,round(a*1000),round(w*10)])
 counts[t]+=1
for obj in oo.FileProcessor(source,oo.osm.NODE|oo.osm.WAY).with_locations().with_filter(oo.filter.KeyFilter('amenity','highway')):
 t=obj.tags
 k=types.get(t.get('amenity'),0)
 if t.get('indoor')=='yes' or t.get('access')=='private' or t.get('tunnel')=='yes' or t.get('layer','0')!='0' or t.get('level','0')!='0': continue
 if k==4 and t.get('shelter_type')!='public_transport':continue
 if obj.is_node():
  if not k or not inside(obj.location):continue
  angle=t.get('direction','')
  a=math.radians(-float(angle)) if angle.isnumeric() else .34
  add(*xy(obj.location),k,a)
  continue
 if not k and (t.get('highway') not in ('footway','pedestrian') or t.get('footway')=='crossing' or t.get('area')=='yes' or t.get('bridge')):continue
 if len(obj.nodes)<2 or not inside(obj.nodes[0].location):continue
 pts=[xy(n.location) for n in obj.nodes if n.location.valid()]
 if len(pts)<2:continue
 pairs=[(math.dist(p,q),math.atan2(q[1]-p[1],q[0]-p[0]),p,q) for p,q in zip(pts,pts[1:])]
 if k:
  length,a,p,q=max(pairs)
  if length>20:continue
  if pts[0]==pts[-1]:pts=pts[:-1]
  add(*[sum(z)/len(z) for z in zip(*pts)],k,a,length)
 else:
  for length,a,p,q in pairs:
   if not 19<length<165:continue
   add((p[0]+q[0])/2,(p[1]+q[1])/2,5,a,length)
print(counts)
with gzip.open(dest,'wt') as f:json.dump(data,f,separators=(',',':'))
