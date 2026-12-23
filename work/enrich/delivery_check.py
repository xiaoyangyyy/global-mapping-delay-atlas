from fetch import *
import csv,math,collections
def rows(p):
 with p.open(encoding='utf-8-sig') as r:return list(csv.DictReader(r))
years=set(range(2007,2027));N=276011317
data={int(r['calendar_year']):r for r in rows(out/'global_annual.csv')}
orig={int(r['calendar_year']):r for r in rows(Path('outputs/global_annual.csv'))}
stats=rows(out/'panel_inventory.csv')
assert len(stats)==3360 and len(set(r['file'] for r in stats))==3360
assert {str(p) for p in (out/'panel').glob('*/*.parquet')}=={r['file'] for r in stats}
assert set(data)==years==set(orig)
for y,r in data.items():
 q=orig[y]
 s=[k for k in stats if int(k['year'])==y]
 assert len(s)==168 and int(r['rows'])==N==sum(int(a['rows']) for a in s)
 for key,nm in [('population_grid','population_grids'),('ntl_dn','nightlight_grids'),('country_id','country_grids'),('city_id','city_grids')]:
  assert int(r[key])==sum(int(a[nm]) for a in s)
 assert int(r['population_grid'])>0
 assert int(float(r['osm_added']))==int(q['new_osm_ways_located'])
 assert int(float(r['isa_added'] or 0))==int(q['new_isa_pixels'] or 0)
 assert (int(r['gwcode'])>0)==(y<=2019)
 assert (int(r['ntl_dn'])>0)==(y<=2024)
 assert (int(r['isa_new_px'])>0)==(y<=2021)
for k in ['country_id','city_id']:
 s=rows(out/(k+'_annual.csv'))
 assert len(set((a['calendar_year'],a[k]) for a in s))==len(s)
 assert set(int(a['calendar_year']) for a in s)==years
 for y,r in data.items():
  part=[a for a in s if int(a['calendar_year'])==y]
  for col in ['grids','population_grid_sum','osm_added','isa_added','dn_sum','lit_valid','ever_osm','pop_grids']:
   assert math.isclose(math.fsum(float(a[col] or 0) for a in part),float(r[col] or 0),rel_tol=1e-10,abs_tol=1e-5),(k,y,col)
 print(k,len(s),'OK')
cov=rows(out/'boundary_coverage.csv')
assert len(cov)==11 and all(int(a['grids'])==N and int(a['mismatches'])==0 for a in cov)
assert len(rows(out/'input_manifest.csv'))==177
print('validated 20 years, annual totals, coverage, 3360 parts',sum(int(r['bytes']) for r in stats))
