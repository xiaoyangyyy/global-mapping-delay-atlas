from fetch import *
outdir=raw/'cities';outdir.mkdir(exist_ok=True)
def getyear(pair):
 y,n=pair
 u=json.load(open(work/('MTUC.json' if y else 'Urban_Center_Database_2025.json')))['results'][0]['url']+('/1/query' if y else '/0/query')
 fields='FID,ID_MTUC,Year,ID_UC_G0' if y else 'OBJECTID,ID_UC_G0,GC_UCN_MAI_2025,GC_CNT_GAD_2025,GC_POP_TOT_2025'
 session=requests.Session()
 seen=set()
 for off in range(0,n,500):
  target=outdir/f'city_{y}_{off:05}.geojson'
  params=dict(f='geojson',where=f'Year={y}' if y else '1=1',orderByFields=fields.split(',')[0]+' ASC',outFields=fields,outSR=4326,resultOffset=off,resultRecordCount=500)
  if not target.exists():
   for a in range(8):
    try:
     r=session.get(u,params=params,timeout=100)
     d=r.json();assert len(d['features'])==min(500,n-off),str(d)[:120]
     target.write_bytes(r.content);break
    except Exception as ex:print('retry',y,off,str(ex)[:130]);time.sleep(2+3*a)
  d=json.loads(target.read_bytes())
  for f in d['features']:
   m=f['properties'];id=m[fields.split(',')[0]]
   assert id not in seen and f['geometry'] and (not y or m['Year']==y)
   seen.add(id)
  print(time.ctime(),y,len(seen),n,flush=True)
 assert len(seen)==n
if __name__=='__main__':
 with cf.ThreadPoolExecutor(3) as t:list(t.map(getyear,[(2025,12140),(0,11422),(2005,9745),(2010,10442),(2015,11130),(2020,11440)]))
 print('ALL CITY FILES OK')
