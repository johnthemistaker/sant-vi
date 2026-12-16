from install import *
import re
for log,n,ignored in [('atlas',8,0),('compat',5,0),('pipeline-serial',141,2),('subrender',27,0)]:
 text=(work/(log+'.log')).read_text(encoding='utf-8-sig')
 assert f'test result: ok. {n} passed; 0 failed; {ignored} ignored;' in text, log
assert git('rev-parse','HEAD')==old and git('branch','--show-current')=='sant/v075-full'
assert not git('diff','--cached','--name-only')
allowed=['crates/larp-gpu/src/pipeline.rs','crates/larp-gpu/tests/v072_cache_compat.rs','crates/larp-shader/tests/shadow_atlas.rs','shaders/replace/trace_shadow_rays.hlsli']+['shaders/replace/'+n.replace('.dxil','.hlsl') for n in names]
assert sorted(allowed)==sorted(git('diff','--name-only').splitlines())
assert not git('ls-files','--others','--exclude-standard')
assert not git('diff','--check')
assert inventory(target/'debug/shader-replace')==read(work/'original.json')|read(work/'new.json')
assert set(read(work/'proof.json'))==set(names)
for n in names:
 path='shaders/replace/'+n.replace('.dxil','.hlsl')
 oldsrc=git('show',old+':'+path)
 new=type(exe)(path).read_text()
 for term in ['+ 384u','+ 672u','mad(63.0f','+ 512u']:
  def matching(s): return [l.strip() for l in s.splitlines() if term in l]
  assert matching(oldsrc)==matching(new) and matching(new), (path,term)
 assert new.count('uint tile_entry = 0u;')==1
 leader=new.split('uint tile_entry = 0u;')[1].strip().splitlines()
 assert 'if (0u ==' in leader[0] and '+ 512u' in leader[2]
sp.run(['git','add','--',*allowed],check=True)
assert not git('diff','--cached','--check')
sp.run(['git','commit','-m','Fix local RT shadow votes and tile reductions, reserve 32 MiB for native workers','-m','Vote on both pixels in every lane, reduce interleaved tile statistics with Wave32 shuffles and publish each filter parameter once. Preserve the history path, atlas format and shader translation keys.'],check=True)
assert not git('status','--porcelain') and git('rev-parse','HEAD~1')==old
head=git('rev-parse','HEAD')
(work/'commit.txt').write_text(head+'\n')
print(head)
