"""Generate Warsaw place index and verify prominent buildings from the Geofabrik OSM extract."""
import osmium as o, sys, json, gzip, math, collections, statistics
catalog={}
landmarks=[]
streets={}
address={}
trees=[]
def add(t,xy):
 n=t.get("name")
 street=t.get('addr:street')
 num=t.get('addr:housenumber')
 def pair():
  return [round(xy[0],6), round(xy[1],6)]
 if street and num and len(street+num)<65:
  town=t.get('addr:city') or t.get('addr:place') or ''
  pos=pair()
  address[street+" "+num, town,round(xy[0],3),round(xy[1],3)]=[street+" "+num, *pos, town]
 if not n or len(n)>95: return
 cl=next((t.get(k) for k in ('place','tourism','historic','leisure','amenity','railway','shop','office','building','natural','aeroway','water') if t.get(k)),None)
 if t.get("highway") and t.get("highway") not in ("path","steps","footway","service","cycleway","bus_stop"):
  streets.setdefault((n,round((xy[0]-21)*7),round((xy[1]-52.23)*6)),[]).append(pair())
 elif cl and cl not in ('bench','parking','waste_disposal','parking_entrance','vending_machine','platform','bicycle_parking','parcel_locker','toilets','waste_basket','bus_stop','recycling','atm','charging_station'):
  catalog[n, round(xy[0],2),round(xy[1],2)]=[n, *pair(), cl]
for el in o.FileProcessor(sys.argv[1],o.osm.NODE|o.osm.WAY).with_locations().with_filter(o.filter.KeyFilter('name','addr:street','height','building:part','natural','highway')):
 t=el.tags
 if el.is_node():
  xy=el.lon,el.lat
  if not (20.43<xy[0]<21.53 and 51.80<xy[1]<52.55):continue
  if t.get('natural')=='tree' or t.get('highway')=='street_lamp':
   trees.append([round(xy[0],6),round(xy[1],6),int(t.get("natural")=="tree")])
 elif el.is_way():
  if not el.nodes or not el.nodes[0].location.valid():continue
  p=el.nodes[0]
  if not (20.43<p.lon<21.53 and 51.80<p.lat<52.55):continue
  if "name" not in t and "height" not in t and 'addr:street' not in t and 'building:part' not in t:continue
  coords=[(s.lon,s.lat) for s in el.nodes if s.location.valid()]
  x,y=zip(*coords)
  xy=(min(x)+max(x))/2,(min(y)+max(y))/2
  if 20.966<xy[0]<21.055 and 52.209<xy[1]<52.273:
   try: ht=float(t.get("height") or "0")
   except: ht=0
   if ht>=75 or (21.004<xy[0]<21.008 and 52.2303<xy[1]<52.233 and "building:part" in t) or (21.041<xy[0]<21.048 and 52.237<xy[1]<52.241 and 'building:part' in t):landmarks.append([el.id,ht,*xy,dict(t),coords])
 add(t,xy)
for (n,ix,iy),p in streets.items():
 cx,cy=map(statistics.median,zip(*p))
 u=min(p,key=lambda q:(q[0]-cx)**2+(q[1]-cy)**2)
 catalog[n,ix,iy]=[n,*u,"street"]
for name,data in [('places',list(catalog.values())),('addresses',list(address.values())),('trees',trees)]:
 with gzip.open('public/data/'+name+'.json.gz','wt') as f:json.dump(data,f,ensure_ascii=False,separators=(',',':'))
 print(name,len(data))
