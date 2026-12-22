"""Public GUGiK laser grids in EPSG:2180 / EVRF2007."""
from pathlib import Path
import subprocess as sp
from concurrent.futures import ThreadPoolExecutor
P=Path('work/survey')
P.mkdir(exist_ok=True,parents=True)
quads=[(1744511,'139-A-c-1-1'),(1744473,'138-B-d-2-2'),(1744513,'139-A-c-1-3'),(1744475,'138-B-d-2-4')]
def get(t):
 (k,q),g=t
 key,delta=('83232',0) if g=='NMPT' else ('83233',184)
 name=f'{key}_{k+delta}_N-34-{q}.asc'
 url=f'https://opendata.geoportal.gov.pl/NumDaneWys/{g}/{key}/{name}'
 if (P/name).exists():return
 a=P/(name+'.part')
 r=sp.run(['curl','-fsSL','--max-time','1250','--connect-timeout','20','--retry','2','--continue-at','-',url,'-o',str(a)])
 if not r.returncode and a.stat().st_size>10000000:
  print(name,a.stat().st_size,flush=True)
  a.rename(P/name)
 else: print(name,'failed',flush=True)
if __name__=='__main__':
 with ThreadPoolExecutor(max_workers=4) as e:
  list(e.map(get,[(q,g) for q in quads for g in ['NMT','NMPT']]))
