from panel import *
import urllib.parse
rows=[]
for p in sorted(raw.rglob('*.json')):
 info=json.loads(p.read_text())
 if 'dest' not in info: continue
 fn=raw/info['dest']
 assert fn.stat().st_size==info['bytes']
 if 'size' in info:assert info['size']==info['bytes']
 if 'md5' in info:assert info['md5']==info['local_md5']
 if 'wp' in fn.name and info.get('etag'):
  a=info['etag'].replace('"','').split('-')[0]
  if len(a)<=12:assert int(a,16)==info['bytes']
 rows.append([str(fn),info['bytes'],info.get('md5',''),info['local_md5'],info['url']])
assert len(rows)==42
for p in sorted((raw/'cities').glob('*.geojson')):
 _,y,off=p.stem.split('_')
 z=y!='0'
 u=json.load(open(work/('MTUC.json' if z else 'Urban_Center_Database_2025.json')))['results'][0]['url']+('/1/query' if z else '/0/query')
 fields='FID,ID_MTUC,Year,ID_UC_G0' if z else 'OBJECTID,ID_UC_G0,GC_UCN_MAI_2025,GC_CNT_GAD_2025,GC_POP_TOT_2025'
 params=dict(f='geojson',where=f'Year={y}' if z else '1=1',orderByFields=fields.split(',')[0]+' ASC',outFields=fields,outSR=4326,resultOffset=int(off),resultRecordCount=500)
 rows.append([str(p),p.stat().st_size,'',hashlib.md5(p.read_bytes()).hexdigest(),u+'?'+urllib.parse.urlencode(params)])
with (out/'input_manifest.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['input_path','bytes','published_md5','local_md5','download_url']);w.writerows(rows)
print('inputs',len(rows))
with (out/'panel_inventory.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.writer(f);w.writerow(['file','year','tile','rows','bytes','population_grids','nightlight_grids','country_grids','city_grids'])
 for y in range(2007,2027):
  count=0
  for k in base:
   p,ck=path(y,k);rec=json.loads(ck.read_text())
   assert rec['bytes']==p.stat().st_size and rec['year']==y and rec['tile']==k
   count+=rec['rows']
   w.writerow([str(p),y,k,rec['rows'],rec['bytes'],rec['population_grid'],rec['ntl_dn'],rec['country_id'],rec['city_id']])
  assert count==276011317
print('panel per year checked')
