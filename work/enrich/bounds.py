from fetch import *
import geopandas as gp, pandas as pd, shapely as sh,numpy as np,duckdb
from shapely.geometry import shape
maps=out/'boundaries';maps.mkdir(exist_ok=True)
def clean(g):
 g=g[~g.geometry.is_empty & ~g.geometry.isna()].copy()
 bad=~g.geometry.is_valid
 if bad.any():g.loc[bad,'geometry']=g.loc[bad,'geometry'].make_valid()
 print('geometries',len(g),bad.sum(),g.geom_type.value_counts().to_dict(),'wide',((g.bounds.maxx-g.bounds.minx)>180).sum())
 return g
if __name__=='__main__':
 c=duckdb.connect()
 c.execute("SET memory_limit='800MB'; SET threads=2;SET temp_directory='work/tmp/cityname'")
 c.execute("""create table wup as select City_Code::int as city_id, City_Name as name,ISO3_Code as iso3,Location as country,Year::int as yr,PWCent_Latitude as lat,PWCent_Longitude as lon,Pop as pop_thousands,AREA_km2 as km2 from read_csv_auto('raw/enrich/WUP_Cities.csv.gz',quote='"',escape='"',sample_size=-1)""")
 print(c.sql("select min(city_id),max(city_id),count(distinct city_id),min(yr),max(yr) from wup").fetchall())
 c.execute("copy (select * from wup where yr between 2007 and 2026 order by city_id,yr) to 'enriched/boundaries/WUP_years.parquet' (FORMAT PARQUET,COMPRESSION ZSTD)")
 names=c.sql('select * from wup qualify row_number() over(partition by city_id order by abs(yr-2025),yr)=1').df()
 c.close()
 print(names.sort_values('city_id').head())
 for y,n in [(2005,9745),(2010,10442),(2015,11130),(2020,11440),(2025,12140),(0,11422)]:
  rows=[]
  for file in sorted((raw/'cities').glob(f'city_{y}_*.geojson')):
   for r in json.loads(file.read_bytes())['features']:
    rows.append({**r['properties'],'geometry':shape(r['geometry'])})
  g=clean(gp.GeoDataFrame(rows,crs=4326))
  print(y,len(g),g.ID_UC_G0.nunique())
  assert len(g)==n
  if y:
   g=g.rename(columns={'ID_UC_G0':'city_id'}).merge(names,on='city_id',how='left',validate='m:1')
   print('name missing',g.name.isna().sum(),'ids',g.city_id.min(),g.city_id.max())
   if y==2025:
    q=g[g.yr==2025];pts=sh.points(q.lon.to_numpy(),q.lat.to_numpy())
    print('centroids inside',np.sum(sh.intersects(q.geometry.array,pts)),len(q))
    print(q[q.name.isin(['London','Paris','Beijing','Tokyo'])][['name','iso3','city_id','lon','lat']])
   dest=maps/f'city_{y}.parquet'
  else:dest=maps/'UCDB_2025.parquet'
  g.to_parquet(dest,compression='zstd')
  g.drop(columns=['geometry']).to_csv(dest.with_suffix('.csv'),index=False,encoding='utf-8-sig')
 countries=clean(gp.read_file(raw/'country.gpkg'))
 countries=countries.sort_values(['shapeGroup','shapeName']).reset_index(drop=True);countries['country_id']=countries.index+1
 countries.to_parquet(maps/'country.parquet',compression='zstd')
 countries.drop(columns=['geometry']).to_csv(maps/'country.csv',index=False,encoding='utf-8-sig')
 print('DONE')
