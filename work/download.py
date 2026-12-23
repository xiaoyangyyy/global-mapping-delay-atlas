from pathlib import Path
import os,sys,time,shutil,hashlib,requests,concurrent.futures as cf,threading
base=Path(__file__).resolve().parents[1]
os.chdir(base)
url="https://osm-planet-eu-central-1.s3.dualstack.eu-central-1.amazonaws.com/planet-full-history/pbf/2026/history-261214.osm.pbf"
size=166278180203
digest="7790e9992ebc3a49f79dd67ba25aca23"
dest=Path('raw/history-261214.osm.pbf')
tmp=Path('raw/history-261214.part')
chunk=64*1024**2
local=threading.local()
def fetch(start):
    end=min(start+chunk,size)-1
    if not hasattr(local,'s'):local.s=requests.Session()
    for attempt in range(20):
        try:
            with local.s.get(url,headers={'Range':f'bytes={start}-{end}'},stream=True,timeout=(20,90)) as r:
                if r.status_code!=206 or r.headers.get('Content-Range')!=f'bytes {start}-{end}/{size}':raise IOError(str(r.status_code))
                data=r.content
                if len(data)!=end-start+1:raise IOError('truncated')
                return data
        except Exception as e:
            print(time.ctime(),'retry',start,str(e)[:200],flush=True)
            time.sleep(min(3*2**attempt,120))
    raise IOError(start)
def main():
    if dest.exists() and dest.stat().st_size==size:return
    offset=tmp.stat().st_size if tmp.exists() else 0
    if offset!=size:offset-=offset%chunk
    if shutil.disk_usage(base).free<size-offset+55*10**9: raise OSError('Insufficient space to download + reserve')
    md=hashlib.md5()
    print(time.ctime(),'resume',offset,flush=True)
    with tmp.open('r+b' if tmp.exists() else 'w+b') as f, cf.ThreadPoolExecutor(5) as pool:
        for i in range(0,offset,chunk):md.update(f.read(min(chunk,offset-i)))
        f.truncate(offset)
        starts=iter(range(offset,size,chunk))
        queue=[pool.submit(fetch,s) for s in [next(starts,None) for _ in range(7)] if s is not None]
        t=time.time()
        while queue:
            data=queue.pop(0).result()
            if shutil.disk_usage(base).free<55*10**9:raise OSError('low space')
            f.write(data);f.flush();md.update(data)
            s=next(starts,None)
            if s is not None:queue.append(pool.submit(fetch,s))
            n=f.tell()
            print(time.ctime(),n,round(100*n/size,3),'%',round((n-offset)/1e6/(time.time()-t),2),'MB/s',flush=True)
    if md.hexdigest()!=digest:raise ValueError('MD5 mismatch '+md.hexdigest())
    tmp.replace(dest)
    print(time.ctime(),'MD5 OK',digest,flush=True)
if __name__=='__main__':main()
