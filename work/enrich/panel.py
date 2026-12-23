from cache import *
import pyarrow.parquet as pq,pyarrow.compute as pc
import functools,gc,collections,csv
grid=out/'grid';panel=out/'panel';panel.mkdir(exist_ok=True)
audit=out/'checks';audit.mkdir(exist_ok=True)
src=Path('outputs/atlas')
base=collections.defaultdict(list)
for p in sorted(src.glob('*.parquet')):base[int(p.stem.split('_')[0][1:])].append(grid/p.name)
def yearkeys(y):
 return ['wp1_'+str(y) if y<2015 else 'wp2_'+str(y)]+(['dn_'+str(y)] if y<=2024 else [])
def gyear(y):
 if y>2019:return None
 return max(i for i in (2007,2008,2011,2014) if i<=y)
@functools.lru_cache(12)
def axis(origin,step,count,lat):
 # Coordinates along positive east and positive south axes in degrees.
 if lat:origin=90-origin;step=-step
 else:origin+=180
 start=np.arange(180000 if lat else 360000,dtype='f8')*.001
 end=start+.001
 center=np.floor((start+.0005-origin)/step).astype('i4')
 ix=np.floor((start-origin)/step).astype('i4')
 a=origin+ix*step;b=a+step;c=b+step
 cut=np.minimum(b,end)
 if lat:
  measure=lambda v:-np.cos(np.deg2rad(v))
 else:measure=lambda v:v
 m1=measure(cut)-measure(start);m2=measure(end)-measure(cut)
 weights=(m1/(measure(b)-measure(a)),m2/(measure(c)-measure(b)))
 covers=(m1/(m1+m2),m2/(m1+m2))
 return center,ix,weights,covers
def axes(data):
 if data is None:return None
 t,l,u,a=data
 return axis(t[2],t[0],0,False),axis(t[5],t[4],0,True),l,u,a
def pixel(A,x,y):
 col,row,l,u,a=A
 i=col[0][x]-l;j=row[0][y]-u
 ok=(i>=0)&(j>=0)&(i<a.shape[1])&(j<a.shape[0])
 v=a[j.clip(0,a.shape[0]-1),i.clip(0,a.shape[1]-1)]
 return v,ok
def population(A,x,y):
 n=len(x)
 if A is None:return pa.nulls(n,pa.float32()),pa.nulls(n,pa.float32()),pa.array(np.zeros(n,'u1'))
 col,row,l,u,a=A
 v,ok=pixel(A,x,y)
 center=pa.array(v,mask=~(ok & np.isfinite(v)))
 pp=np.zeros(n,'f8');support=np.zeros(n,'f8')
 ix=col[1][x]-l;iy=row[1][y]-u
 for i in [0,1]:
  for j in [0,1]:
   sel=(ix+i>=0)&(iy+j>=0)&(ix+i<a.shape[1])&(iy+j<a.shape[0])
   if i:sel&=col[2][i][x]>0
   if j:sel&=row[2][j][y]>0
   r=np.flatnonzero(sel)
   if not len(r):continue
   z=a[iy[r]+j,ix[r]+i]
   good=np.isfinite(z)
   r=r[good];xx=x[r];yy=y[r]
   pp[r]+=z[good]*col[2][i][xx]*row[2][j][yy]
   support[r]+=col[3][i][xx]*row[3][j][yy]
 assert np.all(support<1.0000001) and np.all(pp>=0)
 good=support>1.e-8
 cov=np.where(good,np.maximum(1,np.rint(support*100)),0).astype('u1')
 return center,pa.array(pp.astype('f4'),mask=~good),pa.array(cov)
def lights(A,x,y):
 if A is None:return pa.nulls(len(x),pa.uint8())
 v,ok=pixel(A,x,y)
 return pa.array(v,mask=~(ok&(v!=255)))
def path(y,k):
 loc=panel/str(y)
 loc.mkdir(exist_ok=True)
 return loc/f'k{k:03}.parquet',audit/f'y{y}_k{k:03}.json'
def build(y,k):
 dst,check=path(y,k)
 if check.exists() and dst.exists():return
 if shutil.disk_usage(root).free<38e9:raise OSError('38 GB reserve reached')
 yc=y//5*5;gw=gyear(y);wp,nt=(yearkeys(y)+[None])[:2]
 a=axes(read(wp,k));b=axes(read(nt,k)) if nt else None
 names=['grid_id','country_id',f'city_{yc}','ucdb_2025',f'osm_new_{y}','osm_year','isa_year']
 if y<=2021:names.append(f'isa_new_{y}')
 if gw:names.append(f'gw_{gw}')
 tmp=dst.with_suffix('.tmp');w=None;stat=collections.Counter()
 for file in base[k]:
  pf=pq.ParquetFile(file,page_checksum_verification=True)
  for batch in pf.iter_batches(batch_size=300000,columns=names,use_threads=False):
   n=len(batch);g=batch['grid_id'];z=g.to_numpy()
   if not n:continue
   x=(z%360000).astype('i4');row=(z//360000).astype('i4')
   center,pg,cov=population(a,x,row)
   dn=lights(b,x,row)
   cols=dict(grid_id=g,calendar_year=pa.array(np.full(n,y,'i2')),country_id=batch['country_id'],
    gwcode=batch[f'gw_{gw}'] if gw else pa.nulls(n,pa.uint16()),city_epoch=pa.array(np.full(n,yc,'i2')),
    city_id=batch[f'city_{yc}'],ucdb_2025=batch['ucdb_2025'],
    population_cell=center,population_grid=pg,pop_support_pct=cov,ntl_dn=dn,
    isa_new_px=batch[f'isa_new_{y}'] if y<=2021 else pa.nulls(n,pa.uint8()),
    osm_new_ways=batch[f'osm_new_{y}'],
    ever_osm=pc.fill_null(pc.less_equal(batch['osm_year'],y),False),
    reached_isa=pc.fill_null(pc.less_equal(batch['isa_year'],y),False) if y<=2021 else pa.nulls(n,pa.bool_()))
   # No GISA tile means no observation even within the historic window.
   if y<=2021:cols['reached_isa']=pc.if_else(pc.is_valid(cols['isa_new_px']),cols['reached_isa'],None)
   t=pa.table(cols)
   if w is None:w=pq.ParquetWriter(tmp,t.schema,compression='zstd',compression_level=3,use_dictionary=[j for j in cols if j not in ['grid_id','population_grid']],write_page_checksum=True)
   w.write_table(t)
   stat['rows']+=n
   for col in ['country_id','gwcode','city_id','ucdb_2025','population_cell','population_grid','ntl_dn','isa_new_px']:
    stat[col]+=n-cols[col].null_count
   for col in ['population_grid','osm_new_ways','isa_new_px','ntl_dn']:
    stat[col+'_sum']+=pc.sum(cols[col]).as_py() or 0
   stat['first_osm']+=pc.sum(pc.equal(batch['osm_year'],y)).as_py() or 0
   stat['first_isa']+=pc.sum(pc.equal(batch['isa_year'],y)).as_py() or 0
 if not w:raise ValueError((y,k,'empty'))
 w.close()
 assert pq.ParquetFile(tmp).metadata.num_rows==stat['rows']
 tmp.replace(dst);stat['bytes']=dst.stat().st_size
 stat.update(year=y,tile=k)
 t=check.with_suffix('.tmp');t.write_text(json.dumps(stat));t.replace(check)
 print(time.ctime(),y,k,stat['rows'],stat['population_grid'],stat['ntl_dn'],stat['bytes'],flush=True)
def run():
 done={(int(p.stem[1:5]),int(p.stem[7:])) for p in audit.glob('y*_k*.json') if (panel/p.stem[1:5]/(p.stem[6:]+'.parquet')).exists()}
 total=len(base)*20
 while len(done)<total:
  ready={p.stem for p in grid.glob('*.parquet')}
  avail={p.stem for p in packs.glob('*.json')}
  tasks=[(y,k) for y in range(2007,2027) if set(yearkeys(y))<=avail for k,fp in base.items() if (y,k) not in done and all(p.stem in ready for p in fp)]
  if not tasks:time.sleep(30);continue
  for y,k in tasks:
   build(y,k);done.add((y,k))
  gc.collect()
 print(time.ctime(),'ALL PANEL DONE',len(done))
if __name__=='__main__':run()
