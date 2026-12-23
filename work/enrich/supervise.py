import os,sys,psutil,subprocess,msvcrt,json,shutil,time,collections,traceback
from pathlib import Path
root=Path(__file__).resolve().parents[2]
os.chdir(root)
work=Path('work/enrich');out=Path('enriched')
for k in ['TEMP','TMP','TMPDIR']:os.environ[k]=str(root/'work/tmp')
os.environ.update(PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
lock=open(work/'supervise.lock','a+b');lock.seek(0)
try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
except OSError:sys.exit('Already running')
names=['pop1','pop2','spatial','grid','cache','startpanel','overlap','audit']
attempts=collections.Counter()
def live():
 d={}
 for p in psutil.process_iter(['name']):
  try:
   if (p.info['name'] or '').lower() not in ['python.exe','pythonw.exe']:continue
   for arg in p.cmdline():
    if not arg.endswith('.py'):continue
    z=Path(arg)
    if z.stem in names and (Path(p.cwd())/z).resolve().parent==root/work:d[z.stem]=p.pid
  except (psutil.Error,OSError,ValueError):pass
 return d
def launch(s):
 with open(work/(s+'.log'),'ab') as f,open(work/(s+'.err'),'ab') as e:
  pr=subprocess.Popen([sys.executable,'-B','-u',str(work/(s+'.py'))],stdout=f,stderr=e,creationflags=subprocess.CREATE_NO_WINDOW)
  print(time.ctime(),s,pr.pid,flush=True)
  attempts[s]+=1
def step():
 jobs=live()
 n=lambda path,pat:sum(1 for p in Path(path).glob(pat))
 n1=n('raw/enrich/pop','wp1_*.tif.json');n2=n('raw/enrich/pop','wp2_*.tif.json')
 ns=n(out/'spatial','*.parquet');ng=n(out/'grid','*.parquet')
 nc=n(work/'packs','*.json');npan=n(out/'checks','y*_k*.json');no=n(out/'overlap_2015','*.parquet')
 ok=(out/'VERIFIED.json').exists()
 need=dict(pop1=n1<9,pop2=n2<12,spatial=ns<720,grid=ng<720,cache=nc<39,startpanel=npan<3360,overlap=no<168 and ng==720 and nc==39,audit=no==168 and npan==3360 and not ok)
 bad=[];free=shutil.disk_usage(root).free
 for s in names:
  if need[s] and s not in jobs:
   if free<39e9 or attempts[s]>=3 or not (work/(s+'.py')).exists():bad.append(s)
   else:launch(s)
 text=['全球地图时间差 • 国家、城市、人口与夜间灯光', time.strftime('%Y-%m-%d %H:%M:%S 本机时间'),
 '全量复核通过' if ok else ('部分任务待检查 '+str(bad) if bad else '处理中，尚未完成全量校验'),
 f'全球主库 276,011,317 个网格，20 年，目标 5,520,226,340 行',
 f'人口文件 {n1+n2}/21（含双版本 2015）；灯光已验证 18/18；栅格分区缓存 {nc}/39',
 f'多期边界匹配 {ns}/720；主表合并与事件对账 {ng}/720',
 f'年度面板 {npan}/3360；2015 人口可比性附表 {no}/168',
 'E 盘可用 %.1f GB'%(free/1e9),'运行进程 '+json.dumps(jobs),
 '确认完成须查看 enriched/VERIFIED.json。原库 outputs/COMPLETE.json 仅对应原版。']
 t=work/'progress.tmp';t.write_text('\n'.join(text),encoding='utf-8-sig');t.replace('时序匹配进度.txt')
 return ok
if __name__=='__main__':
 print(time.ctime(),live(),flush=True)
 while True:
  try:
   if step():break
  except Exception:traceback.print_exc()
  time.sleep(95)
