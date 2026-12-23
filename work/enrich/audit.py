from panel import *
import pandas as pd
results=out/'reports';results.mkdir(exist_ok=True)
maps=out/'boundaries'
N=276011317
globalstats={int(r['calendar_year']):r for r in csv.DictReader(open('outputs/global_annual.csv'))}
def digest(x,h):
 an=x.fill_null(0).to_numpy(zero_copy_only=False)
 h.update(an.tobytes())
def projection(fp,cols):
 h={c:hashlib.md5() for c in cols}
 for p in fp:
  for b in pq.ParquetFile(p,page_checksum_verification=True).iter_batches(columns=cols,batch_size=300000,use_threads=False):
   for c in cols:digest(b[c],h[c])
 return {c:f.hexdigest() for c,f in h.items()}
def baselines():
 data={}
 cols=['grid_id','country_id','ucdb_2025']+[f'city_{i}' for i in range(2005,2026,5)]+[f'gw_{i}' for i in [2007,2008,2011,2014]]
 count=0
 for k,fp in base.items():
  h=projection(fp,cols)
  assert h['grid_id']==projection([src/p.name for p in fp],['grid_id'])['grid_id']
  g=out/'overlap_2015'/f'k{k:03}.parquet'
  assert h['grid_id']==projection([g],['grid_id'])['grid_id']
  count+=pq.ParquetFile(g).metadata.num_rows
  data[k]=h
 assert count==N
 return data
def summarize(y,H):
 names=['grids','pop_grids','population_grid_sum','lit_valid','dn_sum','lit_gt7','osm_added','ever_osm','isa_valid','isa_added']
 totals={key:np.zeros((len(names),size),'f8') for key,size in [('country_id',256),('city_id',22000)]}
 stats=collections.Counter()
 for k,fp in base.items():
  dst,ck=path(y,k)
  rec=json.loads(ck.read_text())
  assert rec['year']==y and rec['tile']==k and rec['bytes']==dst.stat().st_size
  fields=dict(grid_id='grid_id',country_id='country_id',ucdb_2025='ucdb_2025',city_id=f'city_{y//5*5}')
  if gyear(y):fields['gwcode']=f'gw_{gyear(y)}'
  h={j:hashlib.md5() for j in fields}
  count=0
  for b in pq.ParquetFile(dst,page_checksum_verification=True).iter_batches(batch_size=300000,use_threads=False):
   n=len(b);count+=n
   assert np.all(b['calendar_year'].to_numpy()==y) and np.all(b['city_epoch'].to_numpy()==y//5*5)
   assert y<=2019 or b['gwcode'].null_count==n
   assert y<=2024 or b['ntl_dn'].null_count==n
   assert y<=2021 or (b['isa_new_px'].null_count==n and b['reached_isa'].null_count==n)
   for j in fields:digest(b[j],h[j])
   for col in ['country_id','gwcode','city_id','ucdb_2025','population_cell','population_grid','ntl_dn','isa_new_px']:
    stats[col]+=n-b[col].null_count
   ar=lambda col:b[col].fill_null(0).to_numpy()
   pg=ar('population_grid');cov=ar('pop_support_pct');dn=ar('ntl_dn')
   assert np.all(np.isfinite(pg)) and np.all(pg>=0) and np.all(ar('population_cell')>=0) and np.all(cov<=100)
   assert np.array_equal(cov>0,b['population_grid'].is_valid().to_numpy(zero_copy_only=False))
   assert np.all(dn<=63),int(dn.max())
   vals=[None,cov>0,pg,b['ntl_dn'].is_valid().to_numpy(zero_copy_only=False),dn,dn>7,ar('osm_new_ways'),b['ever_osm'].to_numpy(zero_copy_only=False),b['isa_new_px'].is_valid().to_numpy(zero_copy_only=False),ar('isa_new_px')]
   for key,m in totals.items():
    group=ar(key)
    for i,val in enumerate(vals):m[i]+=np.bincount(group,weights=val,minlength=m.shape[1])
  assert count==rec['rows']
  stats['rows']+=count
  for j,c in fields.items():assert h[j].hexdigest()==H[k][c],(y,k,j,c)
 assert stats['rows']==N
 metrics=dict(zip(names,totals['country_id'].sum(axis=1)))
 assert metrics['grids']==N and metrics['osm_added']==int(globalstats[y]['new_osm_ways_located'])
 assert metrics['isa_added']==int(globalstats[y]['new_isa_pixels'] or 0)
 assert metrics['pop_grids']>0 and stats['country_id']>0 and stats['city_id']>0
 assert y>2024 or metrics['dn_sum']>0
 assert np.allclose(totals['country_id'].sum(axis=1),totals['city_id'].sum(axis=1))
 for key,arr in totals.items():
  df=pd.DataFrame(arr.T,columns=names)
  df.index.name=key;df=df[df.grids>0].reset_index()
  if key=='city_id':
   d=pd.read_csv(maps/f'city_{y//5*5}.csv',keep_default_na=False)[['city_id','name','iso3']]
   df['city_epoch']=y//5*5
  else:d=pd.read_csv(maps/'country.csv',keep_default_na=False)[['country_id','shapeName','shapeGroup']]
  assert set(df[key])<=(set(d[key])|{0})
  df=df.merge(d,on=key,how='left',validate='1:1')
  df['calendar_year']=y
  df['mean_dn']=df['dn_sum']/df['lit_valid'].replace(0,np.nan)
  df.loc[df.lit_valid==0,['dn_sum','lit_gt7']]=np.nan
  df.loc[df.isa_valid==0,'isa_added']=np.nan
  df.loc[df.pop_grids==0,'population_grid_sum']=np.nan
  df.to_parquet(results/f'{key}_{y}.parquet',index=False)
 metrics.update(stats);metrics['calendar_year']=y
 if y>2024:metrics['dn_sum']=metrics['lit_gt7']=None
 if y>2021:metrics['isa_added']=None
 f=results/f'checked_{y}.json'
 tmp=f.with_suffix('.tmp');tmp.write_text(json.dumps(metrics,indent=2));tmp.replace(f)
 print(time.ctime(),'audited',y,stats['rows'],metrics['population_grid_sum'],flush=True)
def run():
 assert len(base)==168 and len(list(grid.glob('*.parquet')))==720
 assert len(list(panel.glob('*/*.parquet')))==3360
 assert len(list(audit.glob('y*_k*.json')))==3360
 assert len(list((out/'overlap_2015').glob('*.parquet')))==168
 H=baselines()
 print(time.ctime(),'baseline checks passed')
 rows=[]
 for y in range(2007,2027):
  f=results/f'checked_{y}.json'
  if not f.exists():summarize(y,H)
  rows.append(json.loads(f.read_text()))
  assert rows[-1]['rows']==N and rows[-1]['calendar_year']==y
 for key in ['country_id','city_id']:
  df=pd.concat([pd.read_parquet(results/f'{key}_{y}.parquet') for y in range(2007,2027)])
  assert (df.groupby('calendar_year').grids.sum()==N).all()
  df.to_csv(out/(key+'_annual.csv'),encoding='utf-8-sig',index=False)
 pd.DataFrame(rows).to_csv(out/'global_annual.csv',encoding='utf-8-sig',index=False)
 report=dict(status='full_panel_read_and_checked',grids=N,rows=N*20,years=[2007,2026],layers=['country','city','population','night_lights'],ntl_coverage=[2007,2024],historical_borders=[2007,2019],population_overlap_year=2015,panel_parts=3360,completed=time.ctime())
 t=out/'verified.tmp';t.write_text(json.dumps(report,indent=2));t.replace(out/'VERIFIED.json')
 print(report)
if __name__=='__main__':run()
