"""Check all rewritten consumers against phase 1, including each address and component."""
from pathlib import Path
import re, subprocess,hashlib,json
root=Path(__file__).resolve().parent
def original(f):
 return subprocess.check_output(['git','-C',root/'src','show','8edf6cd:'+str(f)]).decode()
def check():
 f='crates/larp-gpu/src/rt.rs'
 old=original(f).split('const TRIANGLES: &str = r"',1)[1].split('";',1)[0]
 new=(root/'src/crates/larp-gpu/src/rt/vertex.hlsli').read_text(encoding='utf8')+(root/'src'/f).read_text(encoding='utf8').split('const TRIANGLES: &str = concat!(include_str!("rt/vertex.hlsli"), r"',1)[1].split('");',1)[0]
 assert old==new
 checked={}
 for p in (root/'reader-dxil').glob('*.dxil'):
  f='shaders/replace/'+p.stem+'.hlsl'
  base=original(f)
  post=(root/'src'/f).read_text(encoding='utf8')
  stock=Path('C:/Sant-VI-dev/pso-20261211/candidata/bin/shader-replace')/p.name
  assert stock.read_bytes()==(root.parent/'pso-20261211/src/target/shader-replace'/p.name).read_bytes()
  hits=[]
  def fix(m):
   name=m[1];off='xyz'.index(m[2])*12+int(m[3]);hits.append((name,off))
   return name+' + '+str(off)+'u'
  dec=re.findall(r'uint3 pos_(rq\d+_tri) = rt_vertices\((rq\d+_tri)\);',post)
  assert all(a==b for a,b in dec)
  post=re.sub(r'(?m)^[ \t]*uint3 pos_rq\d+_tri = rt_vertices\(rq\d+_tri\);\n','',post)
  post=re.sub(r'pos_(rq\d+_tri)\.([xyz]) \+ (\d+)u',fix,post)
  base=re.sub(r'(rq\d+_tri) \+ (\d+)u \+ (\d+)u',lambda m:m[1]+' + '+str(int(m[2])+int(m[3]))+'u',base)
  a=base.index('// The pool address of triangle')
  b=base.index('// Diagnostic builds add',a)
  base=base[:a]+'#include "rt_positions.hlsli"\n'+base[b:]
  a=base.index('// a copy is dword 0');b=base.index('RWByteAddressBuffer rt_pool',a)
  base=base[:a]+'// Legacy and indexed layouts share the helpers in rt_positions.hlsli.\n'+base[b:]
  assert base==post,p.name
  assert sorted(set(x for x,_ in hits))==sorted(k for k,_ in dec)
  checked[p.name]=dict(groups=len(dec),loads=len(hits),reference=hashlib.sha256(stock.read_bytes()).hexdigest())
 assert len(checked)==6
 return dict(readers=checked,total_loads=sum(c['loads'] for c in checked.values()),legacy_writer_unchanged=True)
if __name__=='__main__':print(json.dumps(check(),indent=2))

