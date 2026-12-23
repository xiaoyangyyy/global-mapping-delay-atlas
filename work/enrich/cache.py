from fetch import *
import numpy as np,pyarrow as pa,rasterio as rio
from rasterio.windows import Window
packs=work/'packs';packs.mkdir(exist_ok=True)
tiles=sorted(set(int(f.stem.split('_')[0][1:]) for f in Path('outputs/atlas').glob('*.parquet')))
def source(key):
 if key.startswith('dn'):return next((raw/'light').glob('Harmonized_DN_NTL_'+key[-4:]+'_*.tif'))
 return raw/'pop'/(key+'.tif')
keys=['dn_'+str(y) for y in range(2007,2025)]+['wp1_'+str(y) for y in range(2007,2016)]+['wp2_'+str(y) for y in range(2015,2027)]
def cache(key):
 p=source(key);pop=key.startswith('wp')
 idx=packs/(key+'.json')
 if idx.exists():return
 meta=dict(key=key,source=str(p),tiles={},dtype='f4' if pop else 'u1')
 print(time.ctime(),'START',key)
 with rio.open(p) as ds,(packs/(key+'.bin')).open('wb') as f:
  t=ds.transform
  assert ds.crs.to_epsg()==4326 and abs(t.a-1/120)<1e-7 and abs(t.a+t.e)<1e-9 and t.b==0 and t.d==0
  meta.update(transform=list(t)[:6],width=ds.width,height=ds.height,nodata=ds.nodata)
  for k in tiles:
   x0=(k%18*20-180-t.c)/t.a;y0=(80-k//18*20-t.f)/t.e
   l=max(0,int(np.floor(x0))-1);r=min(ds.width,int(np.ceil(x0+20/t.a))+1)
   u=max(0,int(np.floor(y0))-1);d=min(ds.height,int(np.ceil(y0-20/t.e))+1)
   if r<=l or d<=u:continue
   a=ds.read(1,window=Window(l,u,r-l,d-u))
   if pop:
    a=a.astype('f4',copy=False)
    a[(a<0)|(~np.isfinite(a))]=np.nan
    if np.isnan(a).all():continue
    assert np.nanmax(a)<2000000,(key,k,np.nanmax(a))
   else:
    a=a.astype('i2')
    if ds.nodata is not None:a[a==ds.nodata]=-1
    assert a.max()<=255,(key,k,a.max())
    a[a<0]=255
    a=a.astype('u1')
   a=np.ascontiguousarray(a)
   pos=f.tell()
   s=pa.compress(a,codec='zstd')
   f.write(s)
   meta['tiles'][str(k)]=[pos,len(s),l,u,r-l,d-u,hashlib.md5(s).hexdigest()]
 tmp=idx.with_suffix('.tmp');tmp.write_text(json.dumps(meta));tmp.replace(idx)
 print(time.ctime(),'DONE',key,len(meta['tiles']))
def read(key,k):
 meta=json.loads((packs/(key+'.json')).read_text())
 if str(k) not in meta['tiles']:return None
 pos,n,l,u,w,h,checksum=meta['tiles'][str(k)]
 with (packs/(key+'.bin')).open('rb') as f:f.seek(pos);s=f.read(n)
 assert hashlib.md5(s).hexdigest()==checksum
 typ=np.dtype(meta['dtype'])
 a=np.frombuffer(pa.decompress(s,w*h*typ.itemsize,codec='zstd'),dtype=typ).reshape(h,w)
 return meta['transform'],l,u,a
if __name__=='__main__':
 with rio.Env(GDAL_CACHEMAX=260000000):
  while True:
   todo=[k for k in keys if not (packs/(k+'.json')).exists()]
   if not todo:break
   ready=[k for k in todo if source(k).exists() and source(k).with_suffix('.tif.json').exists()]
   for key in ready:cache(key)
   if not ready:time.sleep(30)
 print('ALL PACKS DONE')
