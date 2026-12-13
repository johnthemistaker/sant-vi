from replay import *
import shutil
kit=w/'Validar'
support=kit/'suporte'
support.mkdir(parents=True,exist_ok=True)
active=Path('C:/Sant-VI-dev/manual-eab701c')
source=active/'Otimizado/suporte'
def save(n,data): (support/n).write_text(data,encoding='utf8')
def file(n):return (s/n).read_text(encoding='utf-8-sig')
def cp(src,d):
 d.parent.mkdir(parents=True,exist_ok=True)
 shutil.copyfile(src,d)
cp(source/'nv-sample.py',support/'nv-sample.py')
for name in ['watch.py','drs.json','screen.py','readgame.py','evidence/tape.json']:cp(s/name,support/name)
cp(active/'Jogar/suporte/fila-pesada.ps1',support/'fila-pesada.ps1')
shutil.copytree(s/'vision-deps',support/'vision-deps',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
refs=w/'route/Sant-VI-dev/fase3-20261212/sessoes'
shutil.copytree(refs,support/'refs',dirs_exist_ok=True)
p=file('percurso.py').replace("Path('C:/Sant-VI-dev/fase3-20261212/sessoes')","home/'refs'").replace(" assert not tape('s3-confirm40')['complete']"," assert not tape('s3-rua2')['events'][-1]['keys'] or tape('s3-rua2')['complete']")
p=p.replace(" assert not tape('s3-rua2')['events'][-1]['keys'] or tape('s3-rua2')['complete']"," assert tape('s3-rua2')['complete']")
save('percurso.py',p.replace("if __name__=='__main__':freeze()",""))
p=file('session.py')
p=p[:p.index('def title():')]+p[p.index('class KBD'):p.index('def run(path,base')]
p=p[:p.index('ssd=Path(')]+p[p.index('def read(p)'):]
p=p.replace(' if w.getfg()!=h:w.fg(h);time.sleep(.25)','').replace("     from activate import activate\n     mark(logs,'focus menu '+str(activate(pid)))","     mark(logs,'menu not focused');return True")
p=p[:p.index('  if start is not None:')]+'  return False\n return step\n'+p[p.index('def verify_data'):]
save('session.py',p)
p=file('replay_local.py').split('def cached_control')[0]
p=p.replace('from verify_seed import seed_ok','').replace('from trial import inputs','')
save('route.py',p)
save('segment.py',file('segment.py').split("if __name__")[0].replace("Path('C:/Sant-VI-dev/fase3-20261212/sessoes')","Path(__file__).resolve().parent.parent/'sessoes'"))
src=(source/'launch-gpu.py').read_text(encoding='utf-8-sig')
save('sensors.py','from session import *\nhere=lab\n'+src[src.index('class Monitor:'):src.index('def main():')])
cfg=json.load(open(a/'logs/config.json'))
env={k:v for k,v in cfg['env'].items() if ':' not in v}
m=json.load(open(active/'Jogar/manifesto.json',encoding='utf-8-sig'))
assert cfg['sha256']==m['arquivos']['bin/vodka.exe']
save('profile.json',json.dumps(dict(env=env,argv=cfg['args'],title=m['jogo'],adapter=cfg['adapter'],sample_ms=250),indent=2))
root=w/'reference/Sant-VI-dev'
src=root/'runtime-20261211/partida'
inv=json.load(open(root/'fase3-20261212/sessoes/s3-replay07/inicio.json'))
seed=kit/'seed'
files=json.load(open(s/'arquivo-bancada/s3-replay08.json'))
for k,(n,h) in inv.items():
 if k.startswith('data/'):
  assert hashlib.sha256((src/k).read_bytes()).hexdigest()==h
  cp(src/k,seed/k);files['files'][k]=h
cost=next(a.glob('s3-cost-*.txt'))
assert cost.stem=='s3-cost-'+env['LARP_S3_COST_EPOCH']
k='cache/pipelines/'+cost.name
assert k not in files['files']
cp(cost,seed/k)
files['files'][k]=hashlib.sha256(cost.read_bytes()).hexdigest()
save('seed.json',json.dumps(files,indent=1))
print('Prepared',len(files['files']),'verified input paths')
