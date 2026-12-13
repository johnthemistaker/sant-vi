from pathlib import Path
import re
root=Path(__file__).parent/'src/shaders/replace'
files=[f for f in root.glob('*.compute.hlsl') if 'uint rt_triangle(' in f.read_text(encoding='utf8')]
assert 0 <= len(files) <= 6
for f in files:
 s=f.read_text(encoding='utf8')
 a=s.index("// The pool address of triangle")
 b=s.index("// Diagnostic builds add",a)
 s=s[:a]+'#include "rt_positions.hlsli"\n'+s[b:]
 a=s.index("// a copy is dword 0")
 b=s.index("RWByteAddressBuffer rt_pool",a)
 s=s[:a]+'// Legacy and indexed layouts share the helpers in rt_positions.hlsli.\n'+s[b:]
 seen={}
 def fix(m):
  line,fn,t,expr=m.groups()
  ofs=sum(int(x) for x in re.findall(r'(\d+)u',expr))
  assert 0<=ofs<=32 and ofs%4==0
  var='pos_'+t
  prefix=''
  if t not in seen:
   prefix=line[:len(line)-len(line.lstrip())]+f'uint3 {var} = rt_vertices({t});\n'
   seen[t]=[]
  seen[t].append(ofs)
  return prefix+line+fn+'('+var+'.'+'xyz'[ofs//12]+' + '+str(ofs%12)+'u)'
 s=re.sub(r'(?m)([^\n]*?)(rt_pool\.Load3?)\((rq\d+_tri)([^)]*)\)',fix,s)
 assert seen and not re.search(r'rt_pool.Load\d?\(rq',s)
 for v in seen.values():assert sorted(v) in [list(range(0,28,4)),list(range(0,36,4))],v
 f.write_bytes(s.encode())
 print(f.name,seen)


