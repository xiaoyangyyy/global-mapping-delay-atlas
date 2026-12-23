import os,re,time,json,shutil
from pathlib import Path
import numpy as np,pyarrow as pa,pyarrow.parquet as pq,rasterio
from rasterio.windows import Window
os.chdir(Path(__file__).resolve().parents[1])
out=Path("outputs/satellite");out.mkdir(exist_ok=True,parents=True)
lut=np.array([0,1972,1978]+list(range(1985,2022)),dtype=np.int16)
def tile(p):
 a,b,c,d=re.search(r'_(\d+)(N|S)_(\d+)(W|E)\.tif',p.name).groups()
 top=int(a)*(1 if b=='N' else -1); left=int(c)*(1 if d=='E' else -1)
 return (80-top)//20*18+(left+180)//20
def process(p):
 k=tile(p);dest=out/f'sat_{k:03d}.parquet'
 if dest.exists():return
 if shutil.disk_usage(out).free<50e9:raise IOError('space')
 print(time.ctime(),'start',p.name,k,flush=True)
 part=dest.with_suffix('.tmp')
 n=0;count=0
 schema=pa.schema([('grid_id',pa.int64()),('year',pa.int16()),('isa_new_px',pa.int16())])
 with rasterio.Env(GDAL_CACHEMAX=64000000),rasterio.open(p) as r,pq.ParquetWriter(part,schema,compression='zstd',use_dictionary=['year','isa_new_px']) as w:
  t=r.transform
  assert r.crs.to_epsg()==4326 and t.e<0 and t.a>0 and t.b==0 and t.d==0
  x=np.floor((t.c+180+t.a*(np.arange(r.width)+0.5))*1000).astype('i8')
  y=np.floor((80-t.f-t.e*(np.arange(r.height)+0.5))*1000).astype('i8')
  cols=np.where(x//20000==k%18)[0];rows=np.where(y//20000==k//18)[0]
  assert x[cols[0]]==k%18*20000 and x[cols[-1]]==k%18*20000+19999
  assert y[rows[0]]==k//18*20000 and y[rows[-1]]==k//18*20000+19999
  start=rows[0]
  while start<=rows[-1]:
   stop=min(start+1024,rows[-1]+1)
   while stop<=rows[-1] and y[stop]==y[stop-1]:stop+=1
   a=r.read(1,window=Window(int(cols[0]),int(start),len(cols),int(stop-start)))
   if a.any():
    j=np.flatnonzero(a)
    v=a.ravel()[j]
    assert v.max()<=39
    grid=(y[start+j//a.shape[1]]+10000)*360000+x[cols[0]+j%a.shape[1]]
    keys,cnt=np.unique(grid*64+v,return_counts=True)
    assert cnt.max()<=16
    w.write_table(pa.Table.from_arrays([keys//64,lut[keys%64],cnt.astype('i2')],schema=schema))
    n+=len(keys);count+=len(v)
   start=stop
 part.replace(dest)
 print(time.ctime(),'done',k,n,count,flush=True)
if __name__=='__main__':
 files=[Path('raw/GISA')/f['key'] for f in json.load(open('work/14848113.json'))['files'] if f['key'].endswith('.tif')]
 assert len(set(map(tile,files)))==len(files)==96
 while True:
  for p in files:
   if p.exists():process(p)
  if all(p.exists() for p in files):break
  time.sleep(15)
 print('ALL SATELLITE TILES OK',flush=True)
