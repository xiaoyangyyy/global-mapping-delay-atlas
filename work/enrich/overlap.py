from panel import *
dest=out/'overlap_2015';dest.mkdir(exist_ok=True)
def run():
 while not all((packs/f'{key}_2015.json').exists() for key in ['wp1','wp2']):time.sleep(60)
 for k,files in base.items():
  p=dest/f'k{k:03}.parquet'
  if p.exists():continue
  while not all(f.exists() for f in files):time.sleep(60)
  t=p.with_suffix('.tmp');w=None
  datasets=[axes(read(f'wp{v}_2015',k)) for v in (1,2)]
  count=0
  for g in files:
   for b in pq.ParquetFile(g).iter_batches(columns=['grid_id'],batch_size=300000):
    gid=b['grid_id'].to_numpy()
    if not len(gid):continue
    xx=(gid%360000).astype('i4');yy=(gid//360000).astype('i4')
    d=dict(grid_id=gid)
    for i,a in enumerate(datasets,1):
     d[f'wp{i}_cell'],d[f'wp{i}_grid'],d[f'wp{i}_support_pct']=population(a,xx,yy)
    table=pa.table(d)
    if w is None:w=pq.ParquetWriter(t,table.schema,compression='zstd',use_dictionary=['wp1_cell','wp2_cell','wp1_support_pct','wp2_support_pct'],write_page_checksum=True)
    w.write_table(table);count+=len(table)
  w.close();assert pq.ParquetFile(t).metadata.num_rows==count
  t.replace(p);print(time.ctime(),p.name,count)
 print('OVERLAP DONE')
if __name__=='__main__':run()
