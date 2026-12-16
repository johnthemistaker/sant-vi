from install import *
import re
check_shaders(target/'debug/shader-replace')
assert git('branch','--show-current')=='sant/v075-full' and git('rev-parse','HEAD')==old
assert not git('diff','--cached','--name-only')
files=['README.md','docs/visual-regression.md','apps/larp/src/subrender.rs','crates/larp-gpu/src/pieces.rs','crates/larp-gpu/src/pipeline/host.rs','crates/larp-gpu/src/pipeline/manifest.rs','crates/larp-gpu/tests/v072_cache_compat.rs','crates/larp-shader/tests/shadow_atlas.rs','shaders/replace/trace_shadow_rays.hlsli']+['shaders/replace/'+n.replace('.dxil','.hlsl') for n in names]
assert sorted(files)==sorted(git('diff','--name-only').splitlines())
stats={}
for k in ['subrender','shadow_atlas','v072_cache_compat','pipelinehost','pipelinemanifest','pieces','framewarp','rt']:
 log=(work/f'{k}.log').read_text(encoding='utf-8-sig')
 result=re.search(r'test result: ok. (\d+) passed; 0 failed; (\d+) ignored',log)
 assert result and int(result[1])>0,k
 stats[k]=[int(result[1]),int(result[2])]
assert 'dynamic_pop_full_keeps_b_before_c_after_a2_was_popped ... ok' in (work/'subrender.log').read_text()
save(work/'tests.json',stats)
print(stats)
git('diff','--check')
git('add','--',*files)
git('diff','--cached','--check')
print(git('commit','-m','Fix RT shadow atlas and Lighting/P11 split ordering, track geometry reservations and add lean diagnostics'))
assert git('rev-parse','HEAD~1')==old and not git('status','--porcelain')
print(git('rev-parse','HEAD'))
