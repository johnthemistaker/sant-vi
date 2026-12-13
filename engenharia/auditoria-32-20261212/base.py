import re,json,csv,os,hashlib,shutil,sys,math,statistics as st,datetime as dt,collections as co
from pathlib import Path
root=Path.cwd()
base=Path('C:/Sant-VI-dev')
names=['R1','R2x','R2','B','UI1','UI2','UIW','U','I']
sessions=sorted([p for pack in ('reflex-32','experimentos-32') for p in (base/pack/'perfis').glob('*/sessoes/20261212-*-gpu-*') if '191137'<=p.name.split('-')[1]<='201853'],key=lambda p:p.name)
assert len(sessions)==9
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def utc(us):return dt.datetime.fromtimestamp(us/1e6).strftime('%H:%M:%S.%f')[:-3]
def tm(l):return round(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6)
def read(p):
 return re.sub(r'\x1b\[[0-9;]*m','',p.read_text(encoding='utf8',errors='replace')).splitlines()
def logs(n):return read(root/n/'play.err')
def csvrows(n,f):
 with (root/n/f).open(encoding='utf-8-sig') as fh:return list(csv.DictReader(fh))
def snap():
 allhash={}
 for n,p in zip(names,sessions):
  out=root/n;out.mkdir()
  src=p/'logs'
  for f in src.iterdir():
   if not f.is_file():continue
   shutil.copy2(f,out/f.name)
   h=sha(f);assert h==sha(out/f.name)
   allhash[str(f)]=h
  cfg=load(out/'config.json');v=cfg['env'];x=load(out/'exit.json')
  assert sha(Path(cfg['exe']))==cfg['sha256']
  print(n,p.name, cfg.get('journal_rows'),[(k[5:],v[k]) for k in ['LARP_S32_UMAD','LARP_S32_ISSUE','LARP_S31_WATCH_BATCH','LARP_FRAME_WARP'] if v.get(k)=='1'], x['exit'],x['before']==x['after'],len(csvrows(n,'gpu-blocos.csv')) if (out/'gpu-blocos.csv').exists() else 0,load(out/'gpu-fim.json')['partial'])
  for f in (p.parent.parent/'fila').glob('*.log'):
   if abs(f.stat().st_mtime-dt.datetime.fromisoformat(x['end']).timestamp())<10:shutil.copy2(f,out/'fila.log')
 (root/'origens.json').write_text(json.dumps(allhash,indent=1))

