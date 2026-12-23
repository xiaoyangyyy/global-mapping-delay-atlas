from panel import *
import pandas as pd
p=panel/'2025/k007.parquet'
df=pq.read_table(p).to_pandas()
city=pd.read_csv(out/'boundaries/city_2025.csv')
id=int(city.loc[city.name=='Reykjavík','city_id'].iloc[0])
ii=df[(df.city_id==id)&df.country_id.notna()&(df.population_grid>1)]
gid=int(ii.grid_id.iloc[len(ii)//2]);rows=[]
for y in range(2007,2027):
 p=panel/str(y)/'k007.parquet'
 q=pq.read_table(p,filters=[('grid_id','=',gid)]).to_pylist()
 assert len(q)==1
 r=q[0]
 r['lat']=round(90-(gid//360000+.5)/1000,4);r['lon']=round((gid%360000+.5)/1000-180,4)
 rows.append(r)
df=pd.DataFrame(rows)
print(gid,df[['calendar_year','city_id','population_grid','ntl_dn']].iloc[[0,7,8,17,18,19]])
df.to_csv(out/'example_grid_20years.csv',index=False,encoding='utf-8-sig')
