-- DuckDB. Working directory must be E:/GlobalMappingDelay_2007_2026 or its relocated root.
SET memory_limit='1250MB';
SET threads=2;
SET temp_directory='work/tmp/enriched_query';
SET preserve_insertion_order=false;
CREATE OR REPLACE VIEW mapping_grid AS SELECT * FROM read_parquet('enriched/grid/*.parquet');
CREATE OR REPLACE VIEW mapping_panel AS SELECT * FROM read_parquet(['enriched/panel/*/k020.parquet', 'enriched/panel/*/k-*.parquet', 'enriched/panel/*/k1*.parquet', 'enriched/panel/*/k0[013456789]*.parquet', 'enriched/panel/*/k02[1-9].parquet'],hive_partitioning=false);
CREATE OR REPLACE VIEW admin0 AS
SELECT country_id,shapeGroup AS iso3,shapeName AS country_name FROM read_csv_auto('enriched/boundaries/country.csv',header=true);
CREATE OR REPLACE VIEW cities AS
SELECT city_id,"Year" AS city_epoch,"name" AS city_name,iso3 AS city_reference_iso3,yr AS city_label_year
FROM read_csv_auto('enriched/boundaries/city_*.csv',header=true,union_by_name=true);
CREATE OR REPLACE VIEW reference_cities AS
SELECT ID_UC_G0 AS ucdb_2025,GC_UCN_MAI_2025 AS ucdb_name,GC_CNT_GAD_2025 AS ucdb_country FROM read_csv_auto('enriched/boundaries/UCDB_2025.csv',header=true);
CREATE OR REPLACE VIEW historical_admin AS
SELECT gwcode,cntry_name,hist_year FROM read_csv_auto('enriched/boundaries/CShapes.csv',header=true)
CROSS JOIN range(2007,2020) t(hist_year)
WHERE make_date(hist_year,12,31) BETWEEN CAST(gwsdate AS DATE) AND CAST(gwedate AS DATE);
CREATE OR REPLACE VIEW named_panel AS
SELECT p.*,round(90-(p.grid_id//360000+0.5)/1000,4) AS latitude,
round((p.grid_id%360000+0.5)/1000-180,4) AS longitude,
a.iso3,a.country_name,h.cntry_name AS historical_country,c.city_name,c.city_label_year,r.ucdb_name,
CASE WHEN p.calendar_year<2015 THEN 'WorldPop Global 1' ELSE 'WorldPop R2025A v1' END AS population_series,
CASE WHEN p.calendar_year<=2013 THEN 'calDMSP' WHEN p.calendar_year<=2024 THEN 'simVIIRS' END AS ntl_series
FROM mapping_panel p LEFT JOIN admin0 a ON a.country_id=p.country_id
LEFT JOIN cities c ON c.city_id=p.city_id AND c.city_epoch=p.city_epoch
LEFT JOIN reference_cities r ON r.ucdb_2025=p.ucdb_2025
LEFT JOIN historical_admin h ON h.gwcode=p.gwcode AND h.hist_year=p.calendar_year;
-- Examples
-- SELECT * FROM named_panel WHERE grid_id=19945395819 ORDER BY calendar_year;
-- SELECT * FROM mapping_grid WHERE delay_years>5 LIMIT 50;
-- SELECT * FROM read_parquet('enriched/panel/2015/k007.parquet') LIMIT 100;
-- SELECT calendar_year, sum(population_grid), avg(ntl_dn), sum(osm_new_ways)
-- FROM named_panel WHERE country_name='Kenya' GROUP BY 1 ORDER BY 1;
