from fetch import *
pool([dict(url=f'https://data.worldpop.org/GIS/Population/Global_2000_2020/{y}/0_Mosaicked/ppp_{y}_1km_Aggregated.tif',dest=f'pop/wp1_{y}.tif') for y in range(2007,2016)])
print('WorldPop 1 done')
