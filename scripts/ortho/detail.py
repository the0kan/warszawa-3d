"""Read the 40 cm overview of each open PZGiK TIFF without a full-resolution download.
Supported input sets are the nine little endian TIFFs named in sources.txt.
The mosaics are georeferenced from their parent TIFFs.
"""
import struct,subprocess,re,sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
src=Path('work/imagery')
dest=Path('work/ortho')
dest.mkdir(exist_ok=True,parents=True)
def get(pair):
 i,s=pair
 url=f'https://opendata.geoportal.gov.pl/ortofotomapa/83235/83235_{i}_{s}.tif'
 def getbytes(lo,hi):
  p=dest/f'{i}-{lo}-{hi}.part'
  if not p.exists() or p.stat().st_size!=hi-lo+1:
   subprocess.run(['curl','-LsSf','--max-time','260','--retry','2','--range',f'{lo}-{hi}',url,'-o',str(p)],check=True)
  assert p.stat().st_size==hi-lo+1
  return p.read_bytes()
 def ifd(b,addr):
  n=struct.unpack_from('<H',b,addr)[0]
  tags={k:v for k,t,c,v in struct.iter_unpack('<HHII',b[addr+2:addr+2+12*n])}
  return tags,n,struct.unpack_from('<I',b,addr+2+12*n)[0]
 path=dest/f'{i}-cut.tif'
 if path.exists():return
 head=getbytes(0,31)
 addr=struct.unpack_from('<I',head,4)[0]
 while True:
  b=getbytes(addr,addr+1023)
  tags,n,nxt=ifd(b,0)
  if 5100<tags[256]<5800:break
  assert nxt!=0
  addr=nxt
 start=struct.unpack_from('<I',getbytes(tags[324],tags[324]+7),0)[0]
 print(i,start,addr,nxt,tags[256],tags[257],flush=True)
 bottom=min(addr,start,tags[324],tags[325])
 end=max(addr+120000,nxt if nxt>addr and nxt<addr+200000 else addr+120000)
 if start>addr:
  end=nxt-1
 buf=getbytes(bottom,end)
 with open(path,'wb') as f:
  f.write(b'II*\0'+struct.pack('<I',addr));f.seek(bottom);f.write(buf)
  f.seek(addr+2+12*n);f.write(b'\0'*4)
 print('Complete',i,flush=True)
with ThreadPoolExecutor(max_workers=2) as e:
 for a in e.map(get,[s.split() for s in open('scripts/ortho/sources.txt')]):pass
