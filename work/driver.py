import os,sys,subprocess,psutil,time,json,shutil,msvcrt,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[1]
os.chdir(root)
for e in ['TMP','TEMP','TMPDIR']:os.environ[e]=str(root/'work/tmp')
os.environ.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
lock=open('work/running.lock','a+b')
lock.seek(0)
try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
except OSError:sys.exit('Pipeline already running')
from download import size,tmp,dest
from gisa import files
def alive():
 running={}
 for pr in psutil.process_iter(['pid','name']):
  try:
   if 'python' not in pr.info['name'].lower():continue
   if Path(pr.cwd())!=root:continue
   for arg in pr.cmdline():
    if arg.endswith('.py') and Path(arg).stem in tasks:running[Path(arg).stem]=pr.pid
  except (psutil.Error,PermissionError,TypeError,OSError):pass
 return running
tasks=['download','gisa','satellite','osm','finish']
starts={k:0 for k in tasks}
def start(k):
 if starts[k]>=4:return
 with open('work/'+k+'.log','ab') as o,open('work/'+k+'.err','ab') as e:
  pr=subprocess.Popen([sys.executable,'-B','-u','work/'+k+'.py'],stdout=o,stderr=e,creationflags=subprocess.CREATE_NO_WINDOW)
  starts[k]+=1;print(time.ctime(),'started',k,pr.pid,flush=True)
def read(p):
 return json.loads(p.read_text()) if p.exists() else {}
def update():
 running=alive()
 total=dest.stat().st_size if dest.exists() else (tmp.stat().st_size if tmp.exists() else 0)
 ng=sum(1 for f in files if (Path('raw/GISA')/f['key']).exists() and (Path('raw/GISA')/f['key']).stat().st_size==f['size'])
 ns=len(list(Path('outputs/satellite').glob('sat_*.parquet')))
 sw=read(Path('work/refs/ways.json'));sn=read(Path('work/refs/nodes.json'))
 ok=Path('outputs/COMPLETE.json').exists()
 needed={'download':not dest.exists(),'gisa':ng<len(files),'satellite':ns<96,'osm':dest.exists() and not sn.get('done'),'finish':sn.get('done') and ns==96 and ng==len(files) and not ok}
 failed=[]
 for k in tasks:
  if needed[k] and k not in running:
   if starts[k]>=4:failed.append(k)
   else:start(k)
 nout=len(list(Path('outputs/atlas').glob('k*.ok')))
 lines=['全球地图记录时间差 | '+time.strftime('%Y-%m-%d %H:%M:%S')+' 本机时间',
 '全量校验已通过' if ok else ('任务异常，查看 work 下对应的 .err 文件 '+str(failed) if failed else '处理中，临时产物不能用于全球结论'),
 f'OSM 下载 {total/1e9:.3f} / {size/1e9:.3f} GB ({total/size:.2%})   MD5 '+('已通过' if dest.exists() else '待完成'),
 f'GISA 文件校验 {ng}/{len(files)}   遥感分块已处理 {ns}/96',
 '已提取的建筑轮廓数 '+str(sw.get('total',0)),
 '已按时间定位的轮廓数 '+str(sn.get('matched',0))+'   无法定位 '+str(sn.get('missing',0)),
 f'完成核对的全球分区 {nout}/180（含空白分区）',
 '硬盘剩余 %.1f GB'%(shutil.disk_usage(root).free/1e9),
 '当前进程 '+json.dumps(running),
 '只有 outputs/COMPLETE.json 存在时，才表示此口径的全量结果已完成。']
 t=Path('work/status.tmp');t.write_text('\n'.join(lines),encoding='utf-8-sig');t.replace('进度.txt')
 return ok or bool(failed)
if __name__=='__main__':
 print(time.ctime(),'supervising',alive(),flush=True)
 while True:
  try:
   if update():break
  except Exception:traceback.print_exc()
  time.sleep(45)
