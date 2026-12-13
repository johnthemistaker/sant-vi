from pathlib import Path
import hashlib,json,re,subprocess as sp
def git(d,*a):return sp.check_output(['git','-C',d,*a]).decode('utf8').strip()
s='S:/Sant-VI-dev/fase3-20261212/p0'
p='crates/larp-gpu/src/'
l=Path('C:/Sant-VI-dev/manual-5c6e86d/partida/sessoes/20261212-174050-332887-gpu-B/logs')
a=Path('S:/Sant-VI-dev/variantes-5c6e86d/evidence')
def sh(b):return hashlib.sha256(b).hexdigest()
def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def body(d,r,f,fn):
 text=git(d,'show',r+':'+p+f)
 m=re.search(r'\bfn '+fn+r'\b',text)
 return text[m.start():text.index('\n}',m.start())+2]
refs={};deltas={}
for d,tags in [('v','v0.6.1 v0.6.2 v0.6.3 v0.7.0'),('c','v1.7.5 v1.7.6 v1.8.0 v1.8.1'),(s,'5c6e86d 0175fa2')]:
 for tag in tags.split():
  h=git(d,'rev-parse',tag+'^{commit}');refs[tag]=h
  if d!=s:assert h in Path(d+'-refs.txt').read_text()
 for x,y in zip(tags.split(),tags.split()[1:]):
  deltas[y]=git(d,'diff','--name-only',x,y).splitlines()
for name in ('9be9ccfce900','b51bd24aae2f','6944a2d','848fdc1','02fa805','c154b59'):
 refs[name]=git('c','rev-parse',name+'^{commit}')
 assert sp.run(['git','-C','c','merge-base','--is-ancestor',name,'v1.8.1']).returncode==0
for name in ('v0.7.0','v1.8.1'):assert refs[name]==git('v' if name=='v0.7.0' else 'c','rev-parse','HEAD')
keys={}
for f,fn in [('pipeline/make.rs','key_of'),('pipeline/make.rs','quad_key'),('pipeline/blobs.rs','name'),('pipeline/host.rs','format_description'),('shader_cache.rs','build')]:
 keys[fn]={t:sh(body(d,t,f,fn).encode()) for d,t in [('v','v0.6.1'),(s,'5c6e86d'),(s,'0175fa2'),('v','v0.7.0')]}
 print(fn,len(set(keys[fn].values())))
log=(l/'play.err').read_text(encoding='utf8',errors='replace')
lines=[re.sub(r'\x1b\[[0-9;]*m','',x) for x in log.splitlines()]
config=load(l/'config.json')
raw=[x for x in (l/'play.log').read_text(encoding='utf8',errors='replace').splitlines() if x.startswith(('console ','resolution ','settings '))][:4]
evidence={str(i):lines[i-1] for i in [58,235,3883]}
print([len([x for x in lines if word in x])for word in ['DLSS: feature made','max_render=','DLSS: dispatch']])
manifest=load(Path('C:/Sant-VI-dev/experimentos-32/Jogar/manifesto.json'))
assert manifest['revisao']==refs['0175fa2']
assert manifest['arquivos']['bin/vodka.exe']==load(a/'verified.json')['sha256']
data=dict(refs=refs,changes=deltas,normalized_function_sha256=keys,session=l.parent.name,interferencia=True,log=raw,err=evidence,driver=load(l/'gpu.json')['driver'],modes={k:{i:j for i,j in v.items() if i in ['LARP_S32_UMAD','LARP_S32_ISSUE','LARP_S31_WATCH_BATCH','LARP_COMPACT_TEXTURES','LARP_TEX_BLOCK_MB','LARP_S32_FRONTIER','LARP_UPSCALER_SCALE','LARP_S32_PIN_CACHE']} for k,v in manifest['perfis'].items()},files={str(x):sh(x.read_bytes()) for x in (l/'config.json',l/'play.err',l/'play.log',a/'host-proof.json',a/'verified.json',a/'usage.json',Path('S:/Sant-VI-dev/fase32-20261212/evidence/gpu-matrix.json'))})
Path('evidencias.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
