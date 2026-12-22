"""Reproject the embedded 40 cm GeoTIFF overviews from GUGiK to 1024 px XYZ.
Run with the folder containing the nine original TIF files as the argument.
Only complete tiles are packaged. No WMS images are saved.
"""
import json
from pathlib import Path
import sys
import warnings

import numpy as np
import rasterio as rio
from rasterio.warp import reproject, Resampling, transform_bounds
from rasterio.transform import from_bounds
from rasterio.errors import NotGeoreferencedWarning

root = Path(__file__).resolve().parent
src = Path(sys.argv[1])
output = root.parents[1] / 'public' / 'data'
sheets = [s.split() for s in (root/'sources.txt').read_text().splitlines()]
bounds = {}
for k, _ in sheets:
    l,t,r,b = map(float,(root/f'{k}.ext').read_text().split())
    bounds[k] = l,b,r,t
boxes = [transform_bounds('EPSG:2180', 'EPSG:3857', *v) for v in bounds.values()]
world = 40075016.68557849
step = world / 32768
i0 = int(16384+min(b[0] for b in boxes)/step)
j0 = int(16384-max(b[3] for b in boxes)/step)
i1 = int(16384+max(b[2] for b in boxes)/step)+1
j1 = int(16384-min(b[1] for b in boxes)/step)+1
mosaic = np.zeros((3,1024*(j1-j0),1024*(i1-i0)),np.uint8)
dst = from_bounds((i0-16384)*step,(16384-j1)*step,(i1-16384)*step,(16384-j0)*step,
                  mosaic.shape[2],mosaic.shape[1])
for k, name in sheets:
    f = src/f'83235_{k}_{name}.tif'
    if not f.exists():
        f = src/f'{k}-cut.tif'
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', NotGeoreferencedWarning)
        with rio.open(f) as ds:
            ratio = 8 if ds.width > 40000 else 1
            rgb = ds.read([1,2,3],out_shape=(3, ds.height//ratio,ds.width//ratio))
    assert 5300 < rgb.shape[2] < 5600 and rgb.std() > 5
    reproject(rgb, mosaic, src_transform=from_bounds(*bounds[k],rgb.shape[2],rgb.shape[1]),
              src_crs='EPSG:2180',dst_crs='EPSG:3857',dst_transform=dst,src_nodata=0,
              init_dest_nodata=False,resampling=Resampling.bilinear, num_threads=2)
    print(k, rgb.shape)
keys = []
for i in range(i0,i1):
    for j in range(j0,j1):
        a,b = (i-i0)*1024, (j-j0)*1024
        tile = mosaic[:,b:b+1024,a:a+1024]
        if (tile.max(axis=0)<2).mean() > .001:
            continue
        key = f'15/{i}/{j}'
        file = output/'ortho'/f'{key}.jpg'
        file.parent.mkdir(parents=True,exist_ok=True)
        with rio.open(file,'w',driver='JPEG',width=1024,height=1024,count=3,dtype='uint8',quality=90) as out:
            out.write(tile)
        keys.append(key)
print(len(keys), 'tiles')
(output/'ortho.json').write_text(json.dumps({'available':keys, 'source':'GUGiK / PZGiK, 83235', 'sheets':sheets}))
