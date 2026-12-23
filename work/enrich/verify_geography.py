from panel import *
import geopandas as gp,shapely as sh, pandas as pd
def run():
 files=sorted((out/'spatial').glob('*.parquet'))
 assert len(files)==720
 n=0; rng=np.random.default_rng(20261223); group={}; sample=[]
 for ix,f in enumerate(files):
  t=pq.ParquetFile(f)
  for batch in t.iter_batches(batch_size=250000,use_threads=False):
   m=len(batch)
   n+=m
   if not m:continue
   j=rng.choice(m,size=min(45,m),replace=False)
   sample.append(pa.Table.from_batches([batch.take(j)]))
   for key in batch.schema.names[1:]:
    if key not in group:group[key]=np.zeros(65536,'int64')
    group[key]+=np.bincount(batch[key].fill_null(0).to_numpy(),minlength=65536)
  if ix%50==0:print(time.ctime(),ix,n)
 assert n==276011317
 t=pa.concat_tables(sample)
 g=t['grid_id'].to_numpy();pts=sh.points((g%360000+.5)*.001-180,90-(g//360000+.5)*.001)
 rows=[]
 for key,values in group.items():
  if key.startswith('gw_'):m,c='CShapes','gwcode'
  elif key.startswith('city_'):m,c=key,'city_id'
  elif key=='ucdb_2025':m,c='UCDB_2025','ID_UC_G0'
  elif key=='country_id':m,c='country','country_id'
  else:raise ValueError(key)
  a=gp.read_parquet(out/'boundaries'/(m+'.parquet'))
  if m=='CShapes':
   year=int(key[-4:])
   a=a[(a.gwsyear<=year)&(a.gwedate.astype(str)>=f'{year}-12-31')]
  assert set(np.flatnonzero(values))<=(set(a[c])|{0}) and values.sum()==n and a[c].is_unique
  geom,idx=sh.get_parts(a.geometry.array,return_index=True)
  tree=sh.STRtree(geom)
  sh.prepare(geom)
  i,j=tree.query(pts)
  hits=sh.intersects(geom[j],pts[i]);v=np.full(len(g),65535,'i4')
  np.minimum.at(v,i[hits],a[c].to_numpy()[idx[j[hits]]]);v[v==65535]=0
  d=v!=t[key].fill_null(0).to_numpy()
  rows.append(dict(layer=key,grids=n,matched=n-values[0],unmatched=values[0],polygons=len(a),distinct_ids_in_atlas=int((values[1:]>0).sum()),sample_points=len(g),mismatches=d.sum()))
  print(rows[-1],g[d][:10],flush=True)
  del a,geom,tree
  gc.collect()
 pd.DataFrame(rows).to_csv(out/'boundary_coverage.csv',encoding='utf-8-sig',index=False)
 print('CHECKED',n)
if __name__=='__main__':run()
