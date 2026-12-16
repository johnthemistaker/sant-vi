from common import *
save(work/'commit.py',r'''from install import *
import re
paths=['apps/larp/src/heap_events.rs','apps/larp/src/run.rs','crates/larp-gpu/Cargo.toml','crates/larp-gpu/tests/v072_cache_compat.rs','crates/larp-shader/tests/texture_repairs.rs']
for crate,files in [
 ('larp-gpu','cardmem descriptor descriptor/host descriptor/stage hags host hudless lib pipeline/host residency resource respriority texevents xefg'),
 ('larp-loader','crash fixup_miss hooks lib'),
 ('larp-hle','modules/gameinput/sdl settings settings/menu/fov settings/menu/view')]:
 paths.extend('crates/'+crate+'/src/'+n+'.rs' for n in files.split())
paths.extend('shaders/replace/'+n.replace('.dxil','.hlsl') for n in names)
assert git('rev-parse','HEAD')==old and git('branch','--show-current')=='sant/v075-full'
assert not git('diff','--cached','--name-only')
assert sorted(paths)==sorted(git('diff','--name-only').splitlines()+git('ls-files','--others','--exclude-standard').splitlines())
assert not git('diff','--check')
assert inventory(target/'debug/shader-replace')==read(work/'original.json')|read(work/'new.json')
assert set(read(work/'proof.json'))==set(names)
for name in ['compat','atlas','records','final','repairs']:
 text=(work/(name+'.log')).read_text(encoding='utf-8-sig')
 assert 'test result: ok.' in text and 'test result: FAILED.' not in text and 'error:' not in text, name
 if name=='final':
  for check in ['rapid_replacement_does_not_inherit_rumble','local_shadow_pool_uses_effective_boot_level_and_saves_a_restart','bindless_slot_publishes_after_paging_even_if_fence_was_pruned','the_fixup_trap_is_armed_only_where_both_known_byte_runs_are_found','repeated_promotion_invalidates_identical_placed_addresses']:
   assert check+' ... ok' in text,check
  assert len(re.findall(r'test result: ok\. \d+ passed; 0 failed; \d+ ignored; 0 measured; 0 filtered out;',text))==3
sp.run(['git','add','--',*paths],check=True)
assert not git('diff','--cached','--check')
assert sorted(git('diff','--cached','--name-only').splitlines())==sorted(paths)
sp.run(['git','commit','-m','Bound texture paging and republish SRVs, guard local RT and repair two compute replacements','-m','Adapt LMB v0.6.0 paging, fixup and HAGS diagnostics and Darner device removal, record and shader checks. Keep the VSH5 translator, descriptor ABI and local shadow atlas intact. Cover DS4 slot reuse, deferred publication and shader reductions offline.'],check=True)
assert not git('status','--porcelain') and git('rev-parse','HEAD~1')==old
head=git('rev-parse','HEAD')
(work/'commit.txt').write_text(head+'\n')
print(head)
''')

