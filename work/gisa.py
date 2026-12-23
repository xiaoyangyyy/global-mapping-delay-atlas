import requests,os,time,json,hashlib,shutil,concurrent.futures as cf
from pathlib import Path
os.chdir(Path(__file__).resolve().parents[1])
out=Path("raw/GISA");out.mkdir(exist_ok=True)
files=json.loads(Path("work/14848113.json").read_text())["files"]
def download(f):
 p=out/f['key']
 if p.exists() and p.stat().st_size==f['size']:return
 for a in range(12):
  try:
   if shutil.disk_usage(out).free<55e9:raise IOError('space')
   t=p.with_suffix('.part')
   url=f['links']['self'] if a%2==0 else 'https://zenodo.org/records/14848113/files/'+p.name+'?download=1'
   h=hashlib.md5()
   with requests.get(url,stream=True,timeout=(20,100)) as r:
    r.raise_for_status()
    with t.open('wb') as w:
     for b in r.iter_content(1024**2):h.update(b);w.write(b)
   assert t.stat().st_size==f['size'] and 'md5:'+h.hexdigest()==f['checksum']
   t.replace(p)
   print(time.ctime(),p.name,f['size'],'MD5 OK',flush=True)
   return
  except Exception as ex: print('retry',repr(ex)[:150],flush=True);time.sleep(min(120,5*2**a))
 raise IOError(p)
if __name__=='__main__':
 with cf.ThreadPoolExecutor(3) as pool:list(pool.map(download,sorted(files,key=lambda f:abs(f['size']-15e6))))
 print('OK 99',flush=True)
