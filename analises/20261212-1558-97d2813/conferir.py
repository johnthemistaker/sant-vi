"""Replay the previous analysis with its writes replaced by exact comparisons."""
import hashlib,json,sys,io,contextlib
from pathlib import Path
base=Path(__file__).resolve().parent
lab=base.parent.parent/'fase31-20261212'
manual=Path('C:/Sant-VI-dev/manual-97d2813')
sys.path.insert(0,str(lab.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def verify():
 assert __debug__
 migration=load(lab/'manual-1519/migration.json')
 found={};cache=manual/'partida/cache/pipelines'
 for n in ['B1','B2','CPU']:
  d=base/n;src=manual/'partida/sessoes'/(d/'origin.txt').read_text().strip()/'logs'
  assert src.is_dir()
  files=list(src.iterdir())
  assert all(x.is_file() for x in files)
  for p in files:
   check=sha(p);assert sha(d/p.name)==check,p
   found[n+'/'+p.name]=check
  cfg=load(d/'config.json')
  assert sha(Path(cfg['exe']))==cfg['sha256'] and cfg['journal_found']
  assert migration['target_epochs'][cfg['profile']]==cfg['env']['LARP_S3_COST_EPOCH']
  assert migration['adapter']==cfg['adapter'] and migration['driver']==load(d/'gpu.json')['driver']
  print(n,len(files),'origin log files match')
 assert migration['plan']==sha(base/'resident.s3')==sha(manual/'Jogar/resident.s3')
 assert sha(base/('s3-cost-'+migration['source_epoch']+'.txt'))==migration['source_sha256']
 for p in base.glob('*.txt'):
  assert sha(cache/p.name)==sha(p),p.name
  if p.name.startswith('s3-cost-'):
   h,b=p.read_bytes().split(b'\n',1)
   assert h.decode()=='S3C1 '+p.stem[8:]+' '+blake3(b).hexdigest()
   rows=[r.split() for r in b.splitlines()];assert len(set((r[0],r[1]) for r in rows))==len(rows)
  found[p.name]=sha(p)
 assert (lab/'manual-1519/selection-B.tsv').read_bytes()==(lab/'manual-1519/selection-CPU.tsv').read_bytes()
 f=base/'analise.py';code=f.read_text(encoding='utf-8-sig')
 line,=[l for l in code.splitlines() if l.startswith('def save(')]
 code=code.replace(line,"def save(n,d):\n assert read(root/n)==d,n\n replayed.append(n)")
 assert 'write_text(' not in code and 'write_bytes(' not in code
 replayed=[]
 with contextlib.redirect_stdout(io.StringIO()):exec(compile(code,str(f),'exec'),dict(__file__=str(f),replayed=replayed))
 assert len(replayed)==10 and 'resultados.json' in replayed
 for name in replayed+['analise.py','resident.s3']:found[name]=sha(base/name)
 print('outputs verified',len(replayed))
 (base/'integridade.json').write_text(json.dumps(found,indent=2),encoding='utf8')
if __name__=='__main__':verify()
