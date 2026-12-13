from install import *
from collections import Counter
queued()
prior=stable()
rev=git('rev-parse','--short','HEAD')
check(git('rev-parse','HEAD^')==base and not git('status','--porcelain'),'head')
programs=['df4b2c7798c14c90','a6a6702e5c2a8ba9','adc5c689b0552cc2']
g=src/'crates/larp-gpu/src'
paths=git('diff','--name-only',base,'HEAD').splitlines()
check(all(p.startswith('crates/larp-gpu/src/pipeline') for p in paths) and len(paths)==8,paths)
report=read(lab/'evidence/gpu-matrix.json')
check(len(report)==6,'matrix')
corpus=lab/'gpu-matrix/095d38c/mesh-corpus'
source_log=(lab/'logs/shader-095d38c.log').read_text(encoding='utf8')
check(source_log.count('147 passed; 0 failed')==4 and source_log.count('S32_DXIL ')==24,'validator')
hostlog=(work/f'logs/host-{rev}.log').read_text(encoding='utf8')
native=read(work/'hashes.json')
vsh={}
for line in next((work/'logs').glob('mesh-seed2-*.log')).read_text(encoding='utf8').splitlines():
 if line.startswith('VSH1 '):
  _,key,stage,file=line.split()
  b=(old/file).read_bytes()
  _,s,size=struct.unpack_from('<4sII',b)
  check(s==int(stage)==(6 if key in programs else 5) and b[12:12+size]==(corpus/f'{key}.u0-i0.dxil').read_bytes(),key)
  vsh[key]=file
check(set(vsh)==set(report),'VSH1 sources')
exe=(work/'bin'/rev/'vodka.exe').read_bytes()
check(b'S32 mesh PSO ready' in exe and b'S32HOST ' not in exe and b's32_mesh_host_path' not in exe,'release strings')
modes=['B','UMAD','ISSUE','UMAD+ISSUE']
selected={};allids={}
def hostkey(kind,ms,state):
 h=blake3()
 for v in (kind.encode(),b'root',ms,b'pixel',state.encode()):h.update(struct.pack('<Q',len(v)));h.update(v)
 return h.hexdigest()[:32]
for k,v in report.items():
 check(blake3((corpus/f'{k}.container').read_bytes()).hexdigest().startswith(k),'shader identity')
 variants={}
 for idx,mode in enumerate(modes):
  tag=f'u{idx&1}-i{idx>>1}';p=corpus/f'{k}.{tag}.dxil'
  check(sha(p)==v[tag]['sha'] and p.stat().st_size==v[tag]['size'] and f'S32_DXIL {k} {tag} {p.stat().st_size}' in source_log,'validated matrix '+k)
  dx=p.read_bytes();changed=sha(p)!=v['u0-i0']['sha']
  check(changed==(k in programs and (idx>=2 or (idx==1 and k==programs[2]))),'unexpected diff')
  if changed:check(dx in exe,'missing embedded program')
  if k in programs:
   check(not list((old/'Jogar/bin/shader-replace').glob(k+'.mesh.*')),'replacement masked')
   kind=['mesh triangles','mesh triangles S32 U','mesh triangles S32 I','mesh triangles S32 UI'][idx if changed else 0]
   ids=[]
   for state in ('base','quad mask'):
    id=hostkey(kind,dx,state)
    check(f'S32HOST {k} {mode} {state} {id} {blake3(dx).hexdigest()}' in hostlog,'host '+k+' '+mode+' '+state)
    ids.append(id)
    if changed:check(id not in allids,'overlap')
    allids[id]=[mode,k,state]
  else:ids=[]
  variants[mode]=dict(changed=changed,sha256=sha(p),size=len(dx),fixture_keys=ids)
 selected[k]=variants
def records(filename,tag):
 with locked(old/'partida/cache/pipelines'/filename) as f:
  check(f.read(8)==tag,filename)
  while h:=f.read(4):
   n=int.from_bytes(h,'little');check(len(h)==4 and 0<n<64<<20,filename)
   blob=f.read(n);check(len(blob)==n,filename);yield blob
matches=Counter();catalog=Counter()
for b in records('created-shaders.bin',b'VICPSHD1'):
 k=blake3(b).hexdigest()[:16]
 if k in programs:
  check(b==(corpus/f'{k}.container').read_bytes(),k);matches[k]+=1
for b in records('created-pipelines.bin',b'VICPSOS1'):
 for j in range(b[0]):
  st,n=struct.unpack_from('<BQ',b,1+9*j);k=f'{n:016x}'
  if k in programs:
   check(st==7,'mesh stage');catalog[k]+=1
log=(cfg/'play.err').read_text(encoding='utf8',errors='replace')
log=re.sub(r'\x1b\[[0-9;]*m','',log)
hits={k:sum('draws: mesh '+k in x and 'cardzones:' in x for x in log.splitlines())for k in programs}
check(set(catalog)==set(matches)==set(programs),'not in actual catalogue')
check(len([x for x in hostlog.splitlines() if 'S32HOST ' in x])==24,'permutations')
data=dict(rev=rev,files=paths,exe=hashlib.sha256(exe).hexdigest(),source=base,lab='095d38c',vsh1=vsh,matched=matches,descriptions=catalog,cardzone_mentions=hits,matrix=selected,validation_log_sha256=sha(lab/'logs/shader-095d38c.log'),source_snapshot=sha(work/'hashes.json'))
store(work/'evidence/host-proof.json',data)
print('verified',data['exe'],catalog,hits,flush=True)

