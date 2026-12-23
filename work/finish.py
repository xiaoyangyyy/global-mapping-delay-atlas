from pathlib import Path
import time,os,json,shutil,sys
import duckdb,pyarrow.parquet as pq
os.chdir(Path(__file__).resolve().parents[1])
out=Path('outputs')
def db():
 c=duckdb.connect()
 c.execute("""SET threads=2;SET memory_limit='1150MB'; SET preserve_insertion_order=false;
 SET temp_directory='work/tmp/duck';SET max_temp_directory_size='22GB';SET TimeZone='UTC'""")
 return c
def save(c,q,p):
 if p.exists():return
 if shutil.disk_usage('.').free<38e9:raise OSError('free space <38 GB')
 t=p.with_suffix('.writing')
 mode='CSV, HEADER' if p.suffix=='.csv' else "PARQUET, COMPRESSION ZSTD, ROW_GROUP_SIZE 64000"
 c.execute(f"COPY ({q}) TO '{t.as_posix()}' (FORMAT {mode})")
 t.replace(p)
def process(c,k,root=out):
 for name in ['annual','atlas']:(root/name).mkdir(parents=True,exist_ok=True)
 sp=root/'satellite'/f'sat_{k:03d}.parquet'
 o=(root/'osm'/'*.parquet').as_posix()
 key=f'k{k:03d}'
 flag=root/'atlas'/f'{key}.ok'
 if flag.exists():return
 has=sp.exists()
 ns=pq.ParquetFile(sp).metadata.num_rows if has else 0
 raw=root.parent/'work'/f'{key}_temp.parquet'
 raw.parent.mkdir(exist_ok=True,parents=True)
 save(c,f"""select grid_id,first_osm_s from read_parquet('{o}') where tile={k} and grid_id>=0""",raw)
 no=pq.ParquetFile(raw).metadata.num_rows
 if no+ns==0:
  flag.write_text('0');raw.unlink();return
 bands=1 if no+ns<4500000 else (5 if no+ns<17000000 else 20)
 print(time.ctime(),'tile',k,'rows',ns,no,'bands',bands,flush=True)
 for b in range(bands):
  y=10000+k//18*20000+b*(20000//bands)
  where=f'grid_id>={y*360000} AND grid_id<{(y+20000//bands)*360000}'
  p=root/'annual'/f'{key}_{b:02d}.parquet'
  a=root/'atlas'/p.name
  if p.exists() and a.exists():continue
  sat=f"select * from read_parquet('{sp.as_posix()}') where {where}" if has else 'select NULL::BIGINT grid_id,NULL::SMALLINT as "year", NULL::SMALLINT isa_new_px where false'
  save(c,f"""with s as ({sat}),m as
   (select grid_id,year(epoch_ms(first_osm_s*1000))::smallint yr,min(first_osm_s) first_osm_s,count(*)::integer osm_new_ways
   from read_parquet('{raw.as_posix()}') where {where} group by 1,2)
   select coalesce(s.grid_id,m.grid_id) grid_id,coalesce(s.year,m.yr) as event_year,
   case when {str(has)} and coalesce(s.year,m.yr) between 1985 and 2021 then coalesce(s.isa_new_px,0) else s.isa_new_px end isa_new_px,
   coalesce(m.osm_new_ways,0) osm_new_ways, m.first_osm_s
   from s full join m on s.grid_id=m.grid_id and s.year=m.yr order by 1,2""",p)
  save(c,f"""with u as (select *,sum(isa_new_px) over(partition by grid_id order by event_year rows unbounded preceding) px from read_parquet('{p.as_posix()}')),
   q as (select grid_id, min(event_year) filter(isa_new_px>0) as isa_first_pixel_year,
   min(event_year) filter(px>=3) as isa_year, max(px)::smallint as isa_px_2021,
   min(event_year) filter(osm_new_ways>0) as osm_year,min(first_osm_s) first_osm_s,
   sum(osm_new_ways)::integer osm_ways from u group by grid_id)
   select grid_id, round(90-(grid_id//360000+0.5)/1000,4) latitude,
   round((grid_id%360000+0.5)/1000-180,4) longitude, {str(has)} as has_gisa_tile,
   isa_first_pixel_year,isa_year,case when {str(has)} then coalesce(isa_px_2021,0) end isa_px_2021,
   osm_year,epoch_ms(first_osm_s*1000) first_osm_utc,osm_ways,
   case when isa_year>=2007 and osm_year>=2007 then osm_year-isa_year end delay_years,
   case when isa_year>=2007 and osm_year is null then 2025-isa_year end min_full_years_unmapped,
   case when not {str(has)} then 'outside_gisa'
     when isa_year is null then 'no_isa_threshold'
     when isa_year<2007 or osm_year<2007 then 'pre_2007'
     when osm_year is null then 'right_censored'
     when osm_year<isa_year then 'osm_earlier'
     when osm_year=isa_year then 'same_year' else 'osm_later' end status
   from q order by grid_id""",a)
 check=c.execute(f"""select sum(ways),sum(pixels) from
  (select sum(osm_ways) ways,sum(isa_px_2021) pixels from read_parquet('{root.as_posix()}/atlas/{key}_*.parquet'))""").fetchone()
 expected=c.execute(f"select sum(isa_new_px) from read_parquet('{sp.as_posix()}')").fetchone()[0] if has else 0
 assert (check[0] or 0)==no and (check[1] or 0)==(expected or 0),(k,check,no,expected)
 flag.write_text(json.dumps([ns,no,expected]))
 raw.unlink()
def finalize(c,root=out):
 a=(root/'atlas'/'*.parquet').as_posix()
 y=(root/'annual'/'*.parquet').as_posix()
 save(c,f"""with annual as (select event_year, sum(isa_new_px) pixels,sum(osm_new_ways) ways from read_parquet('{y}') group by 1),
   firsts as (select isa_year,count(*) n from read_parquet('{a}') group by 1),
   maps as (select osm_year,count(*) n from read_parquet('{a}') group by 1)
   select yr as calendar_year, case when yr<=2021 then coalesce(annual.pixels,0) end new_isa_pixels,
   case when yr<=2021 then coalesce(firsts.n,0) end new_isa_grids,
   coalesce(annual.ways,0) new_osm_ways_located, coalesce(maps.n,0) first_mapped_grids,
   case when yr=2007 then 'partial_history' when yr=2026 then 'through_2026-12-14T01:00:01Z' else 'full_calendar_year' end osm_window
   from range(2007,2027) t(yr) left join annual on yr=event_year left join firsts on yr=isa_year left join maps on yr=osm_year order by yr""",root/'global_annual.csv')
 save(c,f"""select isa_year,osm_year,status,delay_years,min_full_years_unmapped,count(*) grid_count
  from read_parquet('{a}') group by all order by 1,2,3""",root/'cohorts.csv')
 totals=c.execute(f"""select count(*),sum(osm_ways),count(*) filter(status='right_censored'),
   count(*) filter(delay_years is not null and delay_years<>osm_year-isa_year),
   count(*) filter(isa_year>2021 or osm_year>2026) from read_parquet('{a}')""").fetchone()
 assert totals[-2:]==(0,0)
 return totals
def main():
 assert len(list((out/'satellite').glob('sat_*.parquet')))==96
 s=json.loads(Path('work/refs/nodes.json').read_text());assert s['done']
 c=db()
 c.execute('SET parquet_metadata_cache=true')
 for k in range(-18,162):process(c,k)
 totals=finalize(c)
 assert totals[1]==s['matched'],(totals,s)
 report=dict(osm_until_utc='2026-12-14T01:00:01Z',gisa_end=2021,tiles_gisa=96,grids=totals[0],osm_located=totals[1],osm_unlocated=s['missing'],right_censored=totals[2],checks='passed',finished_local=time.ctime())
 (out/'COMPLETE.json').write_text(json.dumps(report,indent=2))
 print(report,flush=True)
if __name__=='__main__':main()
