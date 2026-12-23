import os,zlib,struct,datetime,sys
from pathlib import Path
from google.protobuf.internal.decoder import _DecodeVarint
def fields(b):
 i=0
 while i<len(b):
  tag,i=_DecodeVarint(b,i);v,i=_DecodeVarint(b,i)
  if tag%8==2:v,i=b[i:i+v],i+v
  elif tag%8!=0:raise ValueError(tag)
  yield tag>>3,v
def blobs(f):
 while True:
  offset=f.tell();head=f.read(4)
  if not head:break
  n=int.from_bytes(head,'big')
  if not 0<n<65536:raise ValueError((offset,n))
  h=dict(fields(f.read(n))); b=f.read(h[3])
  if len(b)!=h[3]:raise EOFError(offset)
  yield offset,h[1],b
def unpack(b):
 a=dict(fields(b))
 if 1 in a:return a[1]
 data=zlib.decompress(a[3]);assert len(data)==a[2]
 return data
def kind(raw):
 return next(next(fields(v))[0] for k,v in fields(raw) if k==2)
def locate(f,start,span=12000000):
 f.seek(start);buf=f.read(span); i=0
 while True:
  i=buf.find(b'\x0a\x07OSMData\x18',i+1)
  if i<0: raise ValueError(start)
  if i<4 or not 11<=int.from_bytes(buf[i-4:i],'big')<=14:continue
  f.seek(start+i-4)
  pos,t,b=next(blobs(f));return pos,kind(unpack(b))
if __name__=='__main__':
 import download,requests
 with open('work/check.pbf','rb') as f:
  it=blobs(f);hdr=dict(fields(unpack(next(it)[2])));print(hdr,datetime.datetime.fromtimestamp(hdr[32],datetime.timezone.utc))
  data=unpack(next(it)[2]);print(kind(data),[(k,len(v) if type(v)==bytes else v) for k,v in fields(data)][:12]);print([(k,len(v)) for k,v in fields(next(fields(dict(fields(data))[2]))[1])][:9])
 for pct in [86,94,76]:
  start=download.size*pct//100
  p=Path(f'work/sample{pct}.pbf')
  if not p.exists():
   r=requests.get(download.url,headers={'Range':f'bytes={start}-{start+7999999}'},timeout=60)
   assert r.status_code==206
   p.write_bytes(r.content)
  with p.open('rb') as f: print(pct,locate(f,0))
