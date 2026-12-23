-- DuckDB. Run from the project root when outputs/COMPLETE.json exists.
SET TimeZone='UTC';
SET temp_directory='work/tmp/duck_query';
SET memory_limit='1GB';
SET threads=2;
CREATE OR REPLACE VIEW atlas AS SELECT * FROM read_parquet('outputs/atlas/*.parquet');
CREATE OR REPLACE VIEW events AS SELECT * FROM read_parquet('outputs/annual/*.parquet');
CREATE OR REPLACE VIEW panel AS
SELECT a.grid_id,a.latitude,a.longitude,y.calendar_year,
CASE WHEN y.calendar_year<=2021 AND a.has_gisa_tile THEN coalesce(e.isa_new_px,0) END isa_new_px,
coalesce(e.osm_new_ways,0) osm_new_ways,
CASE WHEN y.calendar_year<=2021 AND a.has_gisa_tile THEN coalesce(a.isa_year<=y.calendar_year,false) END reached_isa_threshold,
coalesce(a.osm_year<=y.calendar_year,false) ever_osm,
CASE WHEN a.isa_year>=2007 AND a.isa_year<=y.calendar_year AND (a.osm_year IS NULL OR a.osm_year>y.calendar_year) THEN true ELSE false END waiting_for_osm,
y.calendar_year=2007 OR y.calendar_year=2026 AS partial_osm_year
FROM atlas a CROSS JOIN range(2007,2027) y(calendar_year)
LEFT JOIN events e ON e.grid_id=a.grid_id AND e.event_year=y.calendar_year;
-- Example: SELECT * FROM panel WHERE grid_id=19945395819 ORDER BY calendar_year;
