import os,time,hashlib,requests,shutil,json,sys,concurrent.futures as cf
from pathlib import Path
root=Path(__file__).resolve().parents[2]
os.chdir(root)
work=Path("work/enrich");raw=Path("raw/enrich");out=Path("enriched")
def get(f):
 p=raw/f['dest'];p.parent.mkdir(exist_ok=True,parents=True)
 meta=p.with_suffix(p.suffix+'.json')
 if p.exists() and meta.exists() and json.loads(meta.read_text())['bytes']==p.stat().st_size:return p
 t=p.with_suffix(p.suffix+'.part')
 for a in range(9):
  try:
   if shutil.disk_usage(root).free<35e9:raise OSError('disk')
   start=t.stat().st_size if t.exists() else 0
   with requests.get(f['url'],stream=True,timeout=(25,120),headers={'Range':f'bytes={start}-'} if start else {}) as r:
    if r.status_code==416: t.unlink();continue
    r.raise_for_status()
    if r.status_code==206:assert r.headers['Content-Range'].startswith('bytes '+str(start)+'-')
    else:start=0
    assert 'text/html' not in r.headers.get('Content-Type','')
    with t.open('ab' if start else 'wb') as w:
     for b in r.iter_content(1024**2):w.write(b)
    n=t.stat().st_size
    if r.headers.get('Content-Length'):assert n==start+int(r.headers['Content-Length'])
    if f.get('size'):assert n==f['size']
    md=hashlib.file_digest(t.open('rb'),'md5').hexdigest()
    if f.get('md5') and md!=f['md5']:t.unlink();raise ValueError('MD5 mismatch')
    data=dict(f,bytes=n,local_md5=md,etag=r.headers.get('ETag'),modified=r.headers.get('Last-Modified'))
    t.replace(p);meta.write_text(json.dumps(data,indent=2))
    print(time.ctime(),p,n,md,flush=True)
    return p
  except Exception as e:print('retry',p,str(e)[:130],flush=True);time.sleep(min(90,3*2**a))
 raise IOError(p)
def pool(files,n=3):
 with cf.ThreadPoolExecutor(n) as t:list(t.map(get,files))
if __name__=='__main__':
 files=[dict(dest='light/'+f['name'],url=f['download_url'],size=f['size'],md5=f['computed_md5']) for f in json.load(open(work/'fig.txt'))['files'] if f['name'].startswith('Harmonized_DN_NTL_') and int(f['name'].split('_')[3])>=2007]
 assert len(files)==18
 pool(files)
 print('LIGHT VERIFIED',len(files))
