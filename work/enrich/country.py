from fetch import *
f=next(e for e in json.load(open(work/'gb8.txt'))['globalFiles'] if e['path'].endswith('ADM0.gpkg'))
get(dict(dest='country.gpkg',url=f['url']))
