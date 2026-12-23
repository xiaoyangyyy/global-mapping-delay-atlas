from fetch import *
from bounds import clean,maps
import numpy as np,pyarrow as pa,pyarrow.parquet as pq,geopandas as gp,shapely as sh,rasterio
from rasterio.features import rasterize
from affine import Affine
import gc
src=Path('outputs/atlas')
target=out/'spatial';target.mkdir(exist_ok=True)
layers={}
def load(name,g,key):
 assert g[key].min()>0 and g[key].max()<65535
 # STRtree indexes parts separately to avoid world-wide boxes for overseas territories.
 geom,index=sh.get_parts(g.geometry.array,return_index=True)
 typ=sh.get_type_id(geom)
 ok=np.isin(typ,[3,6])
 geom=geom[ok]
 id=g[key].to_numpy()[index[ok]].astype('uint16')
 layers[name]=sh.STRtree(geom),id
 print(name,len(g),len(geom),np.max(id),flush=True)
def match(layer,x,y,left,top):
 tree,id=layers[layer]
 n=len(x);val=np.zeros(n,'u2')
 if not n:return val
 for y0 in range(top,top+20000,1500):
  y1=min(y0+1500,top+20000)
  lo,hi=np.searchsorted(y,[y0,y1])
  if lo==hi:continue
  xx=x[lo:hi];yy=y[lo:hi]
  xl=int(xx.min());xr=int(xx.max())+1;yu=int(yy.min());yd=int(yy.max())+1
  box=(xl/1000-180-.0001,90-yd/1000-.0001,xr/1000-180+.0001,90-yu/1000+.0001)
  sel=tree.query(sh.box(*box))
  if len(sel)==0:continue
  sel=sel[np.argsort(id[sel],kind='stable')[::-1]]
  clipped=sh.clip_by_rect(tree.geometries[sel],*box)
  ok=~sh.is_empty(clipped)
  if not ok.any():continue
  m=rasterize(zip(clipped[ok],id[sel[ok]].tolist()),out_shape=(yd-yu,xr-xl),transform=Affine(.001,0,xl/1000-180,0,-.001,90-yu/1000),dtype='uint16')
  val[lo:hi]=m[yy-yu,xx-xl]
  del m,clipped
 return val
def build():
 g=clean(gp.read_file('zip://raw/enrich/CShapes-2.0.zip').set_crs(4326,allow_override=True))
 g=g[g.gweyear>=2007].copy()
 g.to_parquet(maps/'CShapes.parquet',compression='zstd')
 g.drop(columns='geometry').to_csv(maps/'CShapes.csv',index=False,encoding='utf-8-sig')
 for y in [2007,2008,2011,2014]:
  s=g[(g.gwsyear<=y)&(g.gweyear>=y)]
  s=s[s.gwedate.astype(str)>=f'{y}-12-31']
  load('gw_'+str(y),s,'gwcode')
 for y in [2005,2010,2015,2020,2025]:load('city_'+str(y),gp.read_parquet(maps/f'city_{y}.parquet'),'city_id')
 load('ucdb_2025',gp.read_parquet(maps/'UCDB_2025.parquet'),'ID_UC_G0')
 load('country_id',gp.read_parquet(maps/'country.parquet'),'country_id')
 gc.collect()
def part(p):
 dest=target/p.name
 if dest.exists():return
 gid=pq.read_table(p,columns=['grid_id']).column(0).to_numpy()
 assert np.all(gid[1:]>gid[:-1])
 k=int(p.stem.split('_')[0][1:]);left=k%18*20000;top=10000+k//18*20000
 x=(gid%360000).astype('i4');y=(gid//360000).astype('i4')
 assert np.all((x>=left)&(x<left+20000)&(y>=top)&(y<top+20000))
 cols={'grid_id':gid};stats={}
 for name in layers:
  val=match(name,x,y,left,top)
  stats[name]=int(np.count_nonzero(val))
  cols[name]=pa.array(val,mask=val==0)
 tmp=dest.with_suffix('.tmp')
 pq.write_table(pa.table(cols),tmp,compression='zstd',row_group_size=131072,use_dictionary=list(layers))
 assert pq.ParquetFile(tmp).metadata.num_rows==len(gid)
 tmp.replace(dest)
 print(time.ctime(),p.name,len(gid),stats['country_id'],stats['city_2025'],flush=True)
if __name__=='__main__':
 build()
 with rasterio.Env(GDAL_CACHEMAX=96000000):
  files=sorted(src.glob('*.parquet'))
  for p in files:part(p)
 print('SPATIAL DONE',len(files))
