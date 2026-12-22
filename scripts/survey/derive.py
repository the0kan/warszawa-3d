"""Fuse local 2025 GUGiK elevation grids with OSM outlines and orthophotos.
An OSM roof surface is replaced only where the measurement is compatible.
The base coordinate unit is one eighth of an XYZ imagery pixel, equal
to one integer vector-tile unit at extent 8192.
"""
from pathlib import Path
import math, json, gzip, warnings, os
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import Delaunay
import shapely as sh
from shapely.geometry import shape
import pmtiles.reader as pr, mapbox_vector_tile as vt
import rasterio as rio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from rasterio.errors import NotGeoreferencedWarning
warnings.simplefilter('ignore', NotGeoreferencedWarning)
W=40075016.68557849
C=W*math.cos(math.radians(52.231764))
S=C/32768/8192
res=W/32768/1024
base=Path('public/data')
target=base/'survey'
target.mkdir(exist_ok=True)
source=Path('work/survey')
x0,y0=18292,10785
cols,rows=7,9
ox=(x0-16384)*W/32768
oy=(16384-y0)*W/32768
corners=(ox,oy-rows*1024*res,ox+cols*1024*res,oy)
def getgrid(id,step):
 grids=sorted(source.glob(id+'_*.asc'))
 if len(grids)!=4:raise RuntimeError('Missing elevation files '+id)
 cache=source/(id+'.npy')
 if cache.is_file():return np.load(cache,mmap_mode='r')
 array=np.zeros((rows*1024//step,cols*1024//step),np.float32)
 for path in grids:
  with rio.open(path) as src:
   h=src.read(1)
   reproject(h,array,src_transform=src.transform,src_crs='EPSG:2180',dst_crs='EPSG:3857',
             dst_transform=from_bounds(*corners,array.shape[1],array.shape[0]),src_nodata=-9999,
             resampling=Resampling.bilinear,init_dest_nodata=False,num_threads=2)
  print(path.name,float(np.max(array)),flush=True)
 np.save(cache,array)
 return array

dtm=getgrid('83233',2)
# Small local terrain grid in decimetres with a smooth fade at measured edges.
actual=dtm>40
model=ndi.gaussian_filter(np.where(actual,dtm,0.),1.8)
support=ndi.gaussian_filter(actual.astype(float),1.8)
model/=np.maximum(.00001,support)
model[support<.995]=0
model=np.rint(model[::2,::2]*10).astype('<u2')
with gzip.open(target/'terrain.gz','wb') as f:f.write(model.tobytes())
print('Terrain',model.shape,model.max(),flush=True)
dsm=getgrid('83232',1)
pks=pr.Reader(pr.MmapSource(open(base/'buildings.pmtiles','rb')))
stats={'roofs':0,'ridges':0,'triangles':0,'canopies':0}
def topo(ft,cloud,poly):
 p=ft['properties']
 h=float(p['render_height'])
 if float(p.get('render_min_height',0))>0 or h<3.0 or h>72 or p.get('group') or p.get('type') in ['roof','steps','construction','ruins']:return
 if poly.geom_type!='Polygon' or poly.area*S*S<23 or not poly.is_valid:return
 x1,y1,x2,y2=np.array(poly.bounds)/8
 if min(x1,y1)<-56 or max(x2,y2)>1080:return
 lx,ly,hx,hy=int(x1)-2,int(y1)-2,int(x2)+3,int(y2)+3
 g=cloud[ly+64:hy+64,lx+64:hx+64]
 y,x=np.mgrid[ly:hy,lx:hx]
 mask=sh.contains_xy(poly,(x+.5)*8,(y+.5)*8)
 valid=ndi.binary_erosion(mask,iterations=1)
 if valid.sum()<12:return
 z=g[valid]
 q10,q50,q90,q97=np.percentile(z,[10,50,90,97])
 if q10<1.8 or q50<3.2 or q97-q10>min(14,h*.55) or abs(h-q50)>max(3.2,h*.33):return
 if p.get('src')=='osm' and abs(h-q97)>max(3,h*.17):return
 support=valid & (g>=max(2,q10-1.6)) & (g<q97+2.)
 if support.sum()<.63*valid.sum(): return
 height=round(float(q97),1) if p.get('src')!='osm' else h
 if q97-q10<1.12 or q97-q10>11.8 or poly.area*S*S>7400:return [round(height*100)]
 # Sample the original outline and a secondary grid. Interpolate from interior points,
 # avoiding trees, adjoining blocks and airborne scan drop-offs at the eaves.
 indices=ndi.distance_transform_edt(~support,return_distances=False,return_indices=True)
 grid=ndi.gaussian_filter(g[tuple(indices)],.66)
 span=max(24,round(max(x2-x1,y2-y1)*8/29))
 pts=[]; border=[]
 for r in [poly.exterior,*poly.interiors]:
  ring=np.asarray(sh.segmentize(r,span).coords)[:-1]
  start=len(pts)
  pts.extend(ring)
  border.extend([[start+m,start+(m+1)%len(ring)] for m in range(len(ring))])
 iy,ix=np.nonzero(valid[::4,::4])
 pts.extend(np.c_[(ix*4+lx+.5)*8,(iy*4+ly+.5)*8])
 points=np.array(pts)
 try:tr=Delaunay(points).simplices
 except Exception:return [round(height*100)]
 mid=points[tr].mean(axis=1)
 tr=tr[sh.contains_xy(poly,*mid.T)]
 if not len(tr):return
 xx,yy=points.T/8-.5
 a=ndi.map_coordinates(grid,[yy-ly,xx-lx],order=1)
 drops=np.clip(q97-a,0,min(height*.51,11.8))
 if drops.max()<.9:return [round(height*100)]
 stats['ridges']+=1
 stats['triangles']+=len(tr)+2*len(border)
 xyz=np.rint(np.c_[points,drops*100]).astype(int)
 return [round(height*100),int(xyz[:,2].max()),xyz.ravel().tolist(),tr.ravel().tolist(),np.array(border).ravel().tolist()]

tiles=[]
for j in range(y0+1,y0+rows-1):
 for i in range(x0+1,x0+cols):
  iy,ix=(j-y0)*1024,(i-x0)*1024
  surface=dsm[iy-64:iy+1088,ix-64:ix+1088]
  terrain=dtm[(iy-64)//2:(iy+1088)//2,(ix-64)//2:(ix+1088)//2]
  raw=pks.get(15,i,j)
  if raw is None or (surface>0).sum()<8000:continue
  if surface.shape!=(1152,1152):
   surface=np.pad(surface,[(0,1152-surface.shape[0]),(0,1152-surface.shape[1])])
   terrain=np.pad(terrain,[(0,576-terrain.shape[0]),(0,576-terrain.shape[1])])
  cloud=surface-np.repeat(np.repeat(terrain,2,axis=0),2,axis=1)
  cloud[(cloud<0)|(cloud>328)]=0
  features=vt.decode(gzip.decompress(raw),default_options={'y_coord_down':True}).get('building',{}).get('features',[])
  roofs={}; polygons=[]
  for ft in features:
   poly=shape(ft['geometry'])
   polygons.append(poly)
   a=topo(ft,cloud,poly)
   if a:roofs[ft['id']]=a
  stats['roofs']+=len(roofs)
  plants=[]
  image=base/f'ortho/15/{i}/{j}.jpg'
  if image.exists():
   with rio.open(image) as ds:
    red,green,blue=ds.read(out_shape=(3,1024,1024),resampling=Resampling.bilinear).astype(float)
   veg=(green-red>1)&(green-blue>5)&(green>.8*(red+blue)*.63)
   if polygons:
    from rasterio.features import rasterize
    mask=rasterize(polygons,out_shape=(1024,1024),transform=rio.Affine.scale(8,8))
    veg&=~ndi.binary_dilation(mask,iterations=2)
   z=ndi.gaussian_filter(np.where(veg,cloud[64:-64,64:-64],0),1.55)
   ys,xs=np.where((z==ndi.maximum_filter(z,9))&(z>3.9)&(z<31)&veg)
   for y,x in zip(ys,xs):plants.extend([int(x),int(y),int(10*z[y,x])])
  stats['canopies']+=len(plants)//3
  if roofs or plants:
   tiles.append(f'{i}/{j}')
   folder=target/str(i)
   folder.mkdir(exist_ok=True)
   with gzip.open(folder/f'{j}.json.gz','wt') as f:
    json.dump({'roofs':roofs,'plants':plants},f,separators=(',',':'))
   print(i,j,len(roofs),len(plants)//3,flush=True)
(target/'index.json').write_text(json.dumps({**stats,'tiles':tiles,'year':2025,'source':'GUGiK GK-FOTO.6201.5.2025','extent':[x0,y0,cols,rows]}))
print(stats,flush=True)
