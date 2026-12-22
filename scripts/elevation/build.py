"""Reproject and quantize Warsaw terrain, with no runtime network dependency.
uv run --with numpy --with scipy --with pillow python scripts/elevation/build.py
"""
from pathlib import Path
import gzip, json, concurrent.futures, subprocess, hashlib
import numpy as np
from scipy.ndimage import map_coordinates, grey_opening, gaussian_filter
from PIL import Image

ROOT=Path(__file__).resolve().parent
OUT=ROOT.parents[1]/'public/data'
OUT.mkdir(exist_ok=True,parents=True)
W,S,E,N=20.3,51.72,21.64,52.64
Z=11
H=2048
def merc(lat):
    return np.arcsinh(np.tan(np.deg2rad(lat)))
L=round((H-1)*np.deg2rad(E-W)/(merc(N)-merc(S)))+1
def get(point):
    x,y=point
    name=ROOT/f"tile-{x}-{y}.png"
    if not name.exists():
        url=f'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{Z}/{x}/{y}.png'
        subprocess.run(["curl","-fsSL","--max-time","20","--retry","2",url,"-o",str(name)],check=True)
    with Image.open(name) as im:
        assert im.size==(256,256) and im.mode in ('RGB','RGBA')
        rgb=np.array(im,dtype='float32')
        assert rgb.shape[-1]==3 or np.all(rgb[:,:,3]==255)
    return x,y,rgb[:,:,0]*256+rgb[:,:,1]+rgb[:,:,2]/256-32768

def produce():
    # Source points are pixel-centred web mercator. Output points include edges.
    span=256*2**Z
    xp=(np.array([W,E])+180)/360*span-.5
    yp=(np.pi-merc([N,S]))/(2*np.pi)*span-.5
    xlo,xhi=np.floor((xp+[-3,3])/256).astype(int)
    ylo,yhi=np.floor((yp+[-3,3])/256).astype(int)
    requests=[(x,y) for x in range(xlo,xhi+1) for y in range(ylo,yhi+1)]
    mosaic=np.zeros(((yhi-ylo+1)*256,(xhi-xlo+1)*256),dtype='float32')
    print(len(requests),'tiles',L,H,flush=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for x,y,img in pool.map(get,requests):
            left=(x-xlo)*256
            top=(y-ylo)*256
            mosaic[top:top+256,left:left+256]=img
    xx=np.linspace(*xp,L)-xlo*256
    yy=np.linspace(*yp,H)-ylo*256
    terrain=map_coordinates(mosaic,np.meshgrid(yy,xx,indexing='ij'),order=1)
    # EU-DEM stores surface heights. Approximate a more stable terrain at city
    # scale by suppressing isolated positive spikes (roofs and tree clumps).
    # Clipping the offset protects natural local maxima and the Vistula bluff.
    base = grey_opening(terrain, size=5)
    filtered = terrain - np.clip(terrain-base, 0, 7.5)
    return gaussian_filter(filtered, sigma=0.9)

def emit(terrain,meta):
    assert terrain.shape==(H,L) and np.isfinite(terrain).all()
    print('terrain m',np.percentile(terrain,[0,1,25,50,75,99,100]),flush=True)
    assert 20<terrain.min()<100 and 120<terrain.max()<350
    d=np.rint(terrain*10).astype('<i2')
    raw=d.tobytes(order='C')
    data=gzip.compress(raw,compresslevel=9,mtime=0)
    assert gzip.decompress(data)==raw and len(raw)==H*L*2
    properties={
        'minLon':W,'maxLon':E,'minLat':S,'maxLat':N,'width':L,'height':H,
        'crs':'EPSG:3857','boundsCrs':'EPSG:4326','edgesIncluded':True,
        'unit':'dm','encoding':'gzip, signed Int16 little-endian, row-major from NW',
        'minM':int(d.min())/10,'maxM':int(d.max())/10,
        'sha256Uncompressed':hashlib.sha256(raw).hexdigest(),
        **meta
    }
    (OUT/'elevation.bin.gz').write_bytes(data)
    (OUT/'elevation.json').write_text(json.dumps(properties,ensure_ascii=False,indent=2)+'\n')
    print(len(data),'bytes')
    for lat,lon in [(52.2318,21.0058),(52.2408,21.0344),(52.2494,21.0122),(52.1666,20.9672)]:
        r=int(round((merc(N)-merc(lat))/(merc(N)-merc(S))*(H-1)))
        c=int(round((lon-W)/(E-W)*(L-1)))
        print(lat,lon,'height',d[r,c]/10)
if __name__=='__main__':
    emit(produce(),{
        'source':'https://registry.opendata.aws/terrain-tiles/',
        'provider':'Mapzen Terrain Tiles, AWS Open Data',
        'template':'https://s3.amazonaws.com/elevation-tiles-prod/terrarium/11/{x}/{y}.png',
        'attribution':'Europe terrain data produced using Copernicus data and information funded by the European Union - EU-DEM layers. Terrain Tiles was accessed on 2026-12-22 from https://registry.opendata.aws/terrain-tiles.',
        'license':'https://github.com/tilezen/joerd/blob/master/docs/attribution.md',
        'sourceImage':'eudem/eudem_dem_5deg_n50e020.tif',
        'attributionUrl':'https://github.com/tilezen/joerd/blob/master/docs/attribution.md',
        'processing':'Bilinear interpolation, 5 × 5 grayscale opening with 7.5 m correction limit, Gaussian sigma 0.9 cells. Terrain approximation from surface elevation.',
        'note':'Regional elevation samples at about 50 m spacing. Some surface traces may remain. Decimetres specify encoding, not survey accuracy.'
    })
