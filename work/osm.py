import os,time,ctypes as ct,json,shutil,sys,concurrent.futures as cf
from pathlib import Path
import numpy as np,pyarrow as pa,pyarrow.parquet as pq
from pbf import blobs,fields,kind,unpack,locate
from download import dest,size
os.chdir(Path(__file__).resolve().parents[1])
lib=ct.CDLL(str(Path('work/decode.dll').resolve()))
P=ct.c_void_p;U=ct.c_uint64
lib.ways.argtypes=[ct.c_char_p,U,P,U,P,P,U]
lib.nodes.argtypes=[ct.c_char_p,U,P,U]
lib.match.argtypes=[P,U,P,U,P,P];lib.match.restype=U
capacity=2000000
buf=np.empty((capacity,3),'u8');codes=np.empty(4000000,'u1')
refsdir=Path('work/refs');refsdir.mkdir(exist_ok=True)
events=Path('outputs/osm');events.mkdir(exist_ok=True,parents=True)
BUCKET=60000000
def decode(raw,k,last):
 if k==3:n=lib.ways(raw,len(raw),buf.ctypes.data,len(buf),last.ctypes.data,codes.ctypes.data,len(codes))
 else:n=lib.nodes(raw,len(raw),buf.ctypes.data,len(buf))
 if n<0:raise RuntimeError(('decode',n))
 return buf[:n]
def blocks(f,limit):
 with cf.ThreadPoolExecutor(3) as pool:
  pending=[]
  for pos,t,b in blobs(f):
   if pos>=limit:break
   if t!=b'OSMData':continue
   pending.append((pos,f.tell(),pool.submit(unpack,b)))
   if len(pending)>=7:
    p,end,job=pending.pop(0);yield p,end,job.result()
  for p,end,job in pending:yield p,end,job.result()
def match(r,v,g,prev):
 return lib.match(r.ctypes.data,len(r),v.ctypes.data,len(v),g.ctypes.data,prev.ctypes.data)
def boundary(f):
 # Type_then_ID sorted planet. Locate a late node block, then scan to first way.
 lo,hi=0,size
 while hi-lo>32000000:
  p,k=locate(f,(lo+hi)//2)
  if k==2:lo=p
  elif k in (3,4):hi=p
  else:raise ValueError(k)
 f.seek(lo)
 for p,t,b in blobs(f):
  if t==b'OSMData' and kind(unpack(b))==3:return p
 raise RuntimeError('no ways')
def savejson(p,d):
 t=p.with_suffix('.writing');t.write_text(json.dumps(d));t.replace(p)
def space():
 if shutil.disk_usage('.').free<40e9:raise OSError('free space < 40 GB')
def indexways(f,begin):
 checkpoint=refsdir/'ways.json'
 state=json.loads(checkpoint.read_text()) if checkpoint.exists() else dict(next=begin,last=[0,0,0],parts=0,total=0,done=False)
 if state['done']:return state
 f.seek(state['next']);last=np.array(state['last'],'u8')
 acc=[];num=0
 def flush(end,done):
  nonlocal acc,num
  space()
  if acc:
   a=np.concatenate(acc);acc=[]
   bins=(a[:,0]//BUCKET).astype('i4')
   assert bins.max()<500
   idx=np.argsort(bins,kind='stable')
   p=refsdir/str(state['parts'])
   a[idx].tofile(p.with_suffix('.bin'))
   np.save(p.with_suffix('.npy'),np.r_[0,np.cumsum(np.bincount(bins))])
   state['parts']+=1;state['total']+=num;num=0
  state.update(next=end,last=last.tolist(),done=done)
  savejson(checkpoint,state);print(time.ctime(),'ways',state,flush=True)
 for pos,end,raw in blocks(f,size):
  k=kind(raw)
  if k==4:flush(pos,True);return state
  assert k==3
  a=decode(raw,3,last)
  if len(a):acc.append(a.copy());num+=len(a)
  if num>=3500000 or end-state['next']>1200000000:flush(end,False)
 raise RuntimeError('no relations')
def getrefs(indices,b):
 arr=[]
 for i,x in enumerate(indices):
  if b+1<len(x) and x[b+1]>x[b]:
   with open(refsdir/f'{i}.bin','rb') as f:
    f.seek(int(x[b])*24)
    arr.append(np.fromfile(f,'u8',int(x[b+1]-x[b])*3).reshape(-1,3))
 if not arr:return np.empty((0,3),'u8')
 a=np.concatenate(arr);del arr
 return a[np.lexsort((a[:,1],a[:,0]))]
def output(r,g,b):
 p=events/f'osm_{b:03d}.parquet'
 part=p.with_suffix('.tmp')
 schema=pa.schema([('tile',pa.int16()),('grid_id',pa.int64()),('first_osm_s',pa.int64()),('way_id',pa.int64()),('node_id',pa.int64())])
 with pq.ParquetWriter(part,schema,compression='zstd',use_dictionary=['tile']) as w:
  for off in range(0,len(r),3000000):
   a=r[off:off+3000000].view('i8');grid=g[off:off+3000000].astype('i8')-1
   tile=((grid//360000-10000)//20000*18+grid%360000//20000).astype('i2')
   tile[grid<0]=-100
   idx=np.argsort(tile,kind='stable')
   ordered=tile[idx]
   edges=np.r_[0,np.flatnonzero(np.diff(ordered))+1,len(idx)]
   for lo,hi in zip(edges[:-1],edges[1:]):
    j=idx[lo:hi]
    w.write_table(pa.Table.from_arrays([tile[j],grid[j],a[j,1],a[j,2],a[j,0]],schema=schema),row_group_size=100000)
 part.replace(p)
def joinnodes(f,begin,state):
 checkpoint=refsdir/'nodes.json'
 s=json.loads(checkpoint.read_text()) if checkpoint.exists() else dict(bucket=0,pos=0,matched=0,missing=0,done=False)
 if s['done']:return
 indices=[np.load(refsdir/f'{i}.npy') for i in range(state['parts'])]
 nb=max(map(len,indices))-1
 f.seek(s['pos']);it=blocks(f,begin)
 sentinel=np.array([[2**62,0,0]],dtype='u8')
 pos=0;v=None
 for b in range(s['bucket'],nb):
  space()
  r=getrefs(indices,b);g=np.zeros(len(r),'u8');prev=np.zeros(3,'u8');i=0
  while i<len(r):
   if v is None:
    item=next(it,None)
    if item is None:pos=begin;v=sentinel
    else:
     pos,end,raw=item
     assert kind(raw)==2
     v=decode(raw,2,None)
   i+=match(r[i:],v,g[i:],prev)
   if i<len(r):v=None
  if len(r):
   output(r,g,b)
   s['matched']+=int(np.count_nonzero(g));s['missing']+=int(len(g)-np.count_nonzero(g))
  s.update(bucket=b+1,pos=pos)
  savejson(checkpoint,s)
  print(time.ctime(),'nodes',s,flush=True)
  del r,g
 assert s['matched']+s['missing']==state['total'] and s['matched']>0
 s['done']=True;savejson(checkpoint,s)
def main():
 assert dest.stat().st_size==size
 with dest.open('rb') as f:
  hdr=dict(fields(unpack(next(blobs(f))[2])))
  assert hdr[32]==1797210001
  begin=boundary(f)
  print(time.ctime(),'first way block',begin,flush=True)
  state=indexways(f,begin)
  joinnodes(f,begin,state)
 print(time.ctime(),'OSM OK',flush=True)
if __name__=='__main__':main()
