from fetch import *
pool([dict(url=f'https://data.worldpop.org/GIS/Population/Global_2015_2030/R2025A/{y}/0_Mosaicked/v1/1km/constrained/global_pop_{y}_CN_1km_R2025A_v1.tif',dest=f'pop/wp2_{y}.tif') for y in range(2015,2027)],2)
print('WorldPop 2 done')
