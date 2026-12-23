from fetch import *
import numpy as np,pyarrow as pa,pyarrow.parquet as pq,gc
dest=out/'grid';dest.mkdir(exist_ok=True)
src=Path('outputs/atlas');sp=out/'spatial'
years=range(2007,2027)
def part(p):
 dst=dest/p.name
 if dst.exists():return
 # Aligned arrays, no join by row order without full key comparison
 atlas=pq.read_table(p,use_threads=False)
 s=pq.read_table(sp/p.name,use_threads=False)
 assert atlas['grid_id'].equals(s['grid_id'])
 gid=atlas['grid_id'].to_numpy()
 evt=pq.read_table(Path('outputs/annual')/p.name,columns=['grid_id','event_year','isa_new_px','osm_new_ways'],use_threads=False)
 ids=evt['grid_id'].to_numpy()
 idx=np.searchsorted(gid,ids).astype('i4')
 assert np.array_equal(gid[idx],ids)
 yr=evt['event_year'].to_numpy();isa=evt['isa_new_px'].fill_null(0).to_numpy();osm=evt['osm_new_ways'].to_numpy()
 assert np.all((ids[1:]>ids[:-1])|((ids[1:]==ids[:-1])&(yr[1:]>yr[:-1])))
 assert np.array_equal(np.bincount(idx,weights=osm,minlength=len(gid)),atlas['osm_ways'].to_numpy())
 assert np.array_equal(np.bincount(idx,weights=isa,minlength=len(gid)),atlas['isa_px_2021'].fill_null(0).to_numpy())
 cols={**dict(zip(atlas.column_names,atlas.columns)),**dict(zip(s.column_names,s.columns))}
 n=len(gid);has=atlas['has_gisa_tile'].to_numpy()
 for y in years:
  ok=yr==y;j=idx[ok]
  v=np.zeros(n,'i4');v[j]=osm[ok];cols['osm_new_'+str(y)]=v
  if y<=2021:
   v=np.zeros(n,'u1');v[j]=isa[ok]
   cols['isa_new_'+str(y)]=pa.array(v,mask=~has)
 t=pa.table(cols)
 tmp=dst.with_suffix('.tmp')
 pq.write_table(t,tmp,compression='zstd',row_group_size=300000,use_dictionary=[k for k in t.column_names if k not in ['grid_id','first_osm_utc']],data_page_version='2.0',write_page_checksum=True)
 assert pq.ParquetFile(tmp).metadata.num_rows==n
 tmp.replace(dst)
 print(time.ctime(),p.name,n)
if __name__=='__main__':
 files=sorted(src.glob('*.parquet'))
 assert len(files)==720
 for p in files:
  if (dest/p.name).exists():continue
  while not (sp/p.name).exists():time.sleep(10)
  part(p)
  gc.collect()
 print('GRID DONE')
