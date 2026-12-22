"""Generate the Złote Tarasy roof approximation and two local OSM part collections.

Needs numpy, scipy and shapely. The control points are deduced from OSM's dome
primitives. Curvature and tessellation are a free-form approximation.
"""
from pathlib import Path
import subprocess
import json
import numpy as np
from scipy.spatial import Delaunay
from scipy.special import logsumexp
import shapely as sh

base = Path(__file__).resolve().parent
raw = json.loads(subprocess.check_output(['node', base/'parts.mjs']))
station = [p[:4] for p in raw['734983584']]
mall = [p[:4] for p in raw['61223374'] if p[4]!='dome']
domain = sh.Polygon(next(p[3] for p in mall if p[0]==475149146))
assert domain.is_valid
# Split the mapped boundary into nearly equal edge lengths.
ring = list(domain.exterior.coords)
rim = []
for a,b in zip(ring,ring[1:]):
    n = max(1, round(np.linalg.norm(np.subtract(a,b))/2.20))
    rim.extend(np.linspace(a,b,n,endpoint=False))
if len(rim)%2:
    dist = np.linalg.norm(np.roll(rim,-1,0)-rim,axis=1)
    j=dist.argmax()
    rim.insert(j+1,(rim[j]+rim[(j+1)%len(rim)])*.5)
rim = np.array(rim)
# Historical design accounts describe 4,788 triangular panes. Match that count
# without implying the actual joint positions or mullion fabrication patterns.
n_inside = (4788 + 2 - len(rim)) // 2
allowed = domain.buffer(-1.16)
step = np.sqrt(allowed.area/n_inside*2/np.sqrt(3))
best = None
for delta in np.linspace(.992,1.008,81):
    s=step*delta
    x,y = np.meshgrid(np.arange(-54,56),np.arange(-45,46))
    pts = np.stack(((x+(y%2)*.5)*s+17,y*s*np.sqrt(.75)+16),axis=2).reshape(-1,2)
    pts = pts[sh.contains_xy(allowed,*pts.T)]
    if len(pts)>=n_inside and (best is None or len(pts)<len(best)):
        best=pts
    if len(pts)==n_inside:
        break
if len(best)>n_inside:
    dist=sh.distance(sh.points(best),domain.boundary)
    best=best[dist.argsort()[-n_inside:]]
pts=np.vstack([rim,best])
triangles=Delaunay(pts).simplices
triangles=triangles[sh.contains_xy(domain.buffer(-.00001),*pts[triangles].mean(axis=1).T)]
assert len(triangles)==4788, len(triangles)
area=sh.area(sh.polygons(pts[triangles])).sum()
assert abs(area-domain.area)<1e-4
# A smooth maximum forms membranes and saddles, lowering towards the public entrance.
spheres=[]
for i,lo,h,loop,style in raw['61223374']:
    if style!='dome':
        continue
    center=np.array(sh.Polygon(loop).centroid.coords[0])
    x,y=center
    z=h-.5 if h>24 else h+1.5
    spheres.append(z-((pts[:,0]-x)**2+(pts[:,1]-y)**2)/30.5)
z=1.8*logsumexp(np.asarray(spheres)/1.8,axis=0)
border=np.clip((pts[:,1]+29)/38,0,1)
floor=5.+12.*border
z=np.maximum(z,floor)
z=np.minimum(z,35.)
xyz=np.column_stack([pts,z])
doc = '// OSM contributors / GUGiK. Prepared by scripts/towers/shell.py. ODbL 1.0.\n'
for k,d in [('stationParts',station),('mallParts',mall),('nodes',xyz.round(3).tolist()),('triangles',triangles.tolist()),('rimCount',len(rim))]:
    doc += 'export const '+k+'='+json.dumps(d,separators=(',',':'))+'\n'
(base.parents[1]/'src/towersParts.js').write_text(doc)
print(len(station),'station parts',len(mall),'mall parts',len(pts),'nodes',len(triangles),'triangles',area,'m²',z.min(),z.max())
