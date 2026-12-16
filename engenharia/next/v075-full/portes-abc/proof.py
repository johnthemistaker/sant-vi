from verify import read,save
from compile import *
from collections import Counter
import re
old=read(work/'original.json')
dx=read(work/'new.json')
assert len(dx)==2 and len(old)==196 and inventory(installed)==old
assert inventory(p.Path('target/shader-replace').resolve())==old|dx
summary={}
for n in names:
 assert sha(target/n)==dx[n]
 src=p.Path('shaders/replace')/n.replace('.dxil','.hlsl')
 oldsrc=sp.check_output(['git','show','d0f1dc52:'+src.as_posix()]).decode()
 new=src.read_text()
 dumped=(work/(n+'.txt')).read_text()
 base=sp.check_output([os.environ['DXC'],'-dumpbin',installed/n]).decode().replace("\r","")
 def count(text):
  return dict(barriers=text.count('call void @dx.op.barrier('),threads=re.findall(r'NumThreads=[^\n]+',text),stores=text.count('call void @dx.op.textureStore.'),wave=re.findall(r'WaveSize=[^\n]+',text),exponent_tests=len(re.findall(r'icmp ult i32 .*, 2139095040',text)))
 a,b=count(base),count(dumped)
 for k in ('barriers','threads','stores','wave'):
  assert a[k]==b[k],(k,a,b)
 for token in ['GroupMemoryBarrierWithGroupSync()', 'ResourceDescriptorHeap[','Interlocked','register(', '999999u','606783u','606782u','2147483584u','134217727u']:
  assert oldsrc.count(token)==new.count(token),token
 if n.startswith('4e'):
  assert 'waveActiveAllEqual.i32' in dumped and 'tile_halves' in dumped
  assert len([x for x in dumped.splitlines() if 'tile_halves' in x and 'load i32' in x])==8
  import struct
  assert 'phi i32 [ '+str(struct.unpack('<I',struct.pack('<f',1/64))[0])+',' in dumped
  assert 'bool _7549 = true;' in new and '_6306' not in new
  assert 'GroupMemoryBarrierWithGroupSync();' in new.split('tile_halves[_6305')[1].split('half0 = tile_halves')[0]
 else:
  assert b['exponent_tests']>a['exponent_tests']
  assert new.count('if (inc)')==oldsrc.count('if (inc)')
  assert 'int z = max(lo, 0);' in new and '!(count > 0.0f)' in new
  assert all(new.count(line)==oldsrc.count(line) for line in ['v1e0[uint3','v200[uint3','o260[uint2','o240[uint2','o1c0[uint2','o220[uint2'])
 summary[n]={'before':a,'after':b,'old':old[n],'new':dx[n]}
print(summary)
save(work/'proof.json',summary)




