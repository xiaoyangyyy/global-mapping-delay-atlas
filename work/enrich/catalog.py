from fetch import *
import duckdb
def run():
 report=json.loads((out/'VERIFIED.json').read_text())
 assert report['rows']==5520226340
 dst=out/'Atlas.duckdb';tmp=out/'Atlas_build.duckdb'
 if tmp.exists():raise RuntimeError('catalog temp file already exists')
 c=duckdb.connect(str(tmp))
 s=(out/'query.sql').read_text(encoding='utf-8-sig').replace("'enriched/","'"+out.resolve().as_posix()+"/")
 for v in ['admin0','cities','reference_cities','historical_admin']:
  s=s.replace('VIEW '+v+' AS','TABLE '+v+' AS')
 c.execute(s)
 for key in ['global_annual','country_id_annual','city_id_annual','population_2015_comparison','boundary_coverage']:
  c.execute("create table "+key+" as from read_csv_auto(?,header=true,sample_size=-1)",[str(out/(key+'.csv'))])
 for key,source in [('city_series','boundaries/WUP_years.parquet'),('wp2015','overlap_2015/*.parquet')]:
  c.execute(f"create view {key} as from read_parquet('{out.resolve().as_posix()}/{source}')")
 for y in range(2007,2027):
  c.execute(f"create view panel_{y} as from read_parquet('{out.resolve().as_posix()}/panel/{y}/*.parquet',hive_partitioning=false)")
 for t,cols in [('admin0','country_id'),('cities','city_id,city_epoch'),('historical_admin','hist_year,gwcode'),('reference_cities','ucdb_2025')]:
  assert c.execute(f'select count(*)=count(distinct ({cols})) from {t}').fetchone()[0]
 c.execute('checkpoint')
 c.close()
 tmp.replace(dst)
 c=duckdb.connect(str(dst),read_only=True)
 c.execute('set threads=2;set memory_limit=\'1GB\'')
 print(c.execute('show tables').fetchall())
 for t in ['mapping_grid','mapping_panel','wp2015','global_annual','country_id_annual','city_id_annual','cities','admin0','city_series']:
  print(t,c.execute('select count(*) from '+t).fetchone())
 print(c.execute('select * from named_panel where country_id is not null and city_id is not null limit 2').fetchall())
 print('CATALOG REOPENED')
 c.close()
if __name__=='__main__':run()
