from pathlib import Path as P
import json,hashlib,subprocess as sp
d=P(__file__).parent
l=P('C:/Users/joaop/Projetos/Lancador')
n=P('C:/Sant-VI-dev/Sant-VI-Next')
def load(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,v):p.write_text(json.dumps(v,indent=2,ensure_ascii=False)+'\n','utf8')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
raw=sp.check_output(['pwsh','-NoProfile','-File','jogar-versao.ps1','-Versao','sant-vi-next','-Seco'],cwd=l).decode('utf-8-sig')
plan=json.loads(raw[raw.index('{'):])
assert plan['cacheShadersPreparado'] and plan['manifestoAnteriorEncontrado']
assert plan['build']=='04982b546388b15bc5ca16c11e41bfb490541210'
save(d/'before.json',plan)
dest=d/'backup-04982b54'
dest.mkdir()
idx={}
targets={**{'launcher/'+key:l/key for key in ['versoes.json','capacidades-builds.json','Sant Launcher.exe']},**{key:n/key for key in ['bin/vodka.exe','suporte/build.json','suporte/perfil.json','suporte/NOTICE']}}
for key,f in targets.items():
 out=dest/key;out.parent.mkdir(exist_ok=True,parents=True);out.write_bytes(f.read_bytes());idx[key]=sha(f);assert sha(out)==idx[key]
save(dest/'index.json',idx)
save(d/'settings-before.json',{'sha':sha(P(plan['settings']))})
m=n/'partida/cache/pipelines/blobs/warm-manifest-v1.bin'
(dest/m.name).write_bytes(m.read_bytes());assert sha(m)==sha(dest/m.name)
for k,h in load(n/'suporte/build.json')['files'].items():assert sha(n/k)==h,k
print(plan['build'],plan['console'],plan['streamBudget'],len(idx),sha(m))
