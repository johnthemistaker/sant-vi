from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read('barriers.rs')
i='fn record(list7: &ID3D12GraphicsCommandList7, globals: &[Global], textures: &[Texture]) {'
assert 'const LAYOUT_UNDEFINED:' in s and 'const ACCESS_NO_ACCESS:' in s
code=section(u,'// Adapted from Whiskey v0.1.1. Join consecutive rectangles','    let mut groups = [D3D12_BARRIER_GROUP::default()')
code=code.replace('a.ordering_boundary()', '''a.flags != 0 || a.layout.contains(&LAYOUT_UNDEFINED)
        || a.access.contains(&ACCESS_NO_ACCESS) || a.sync.iter().any(|s| s & SYNC_SPLIT != 0)''')
replace(i, code.rstrip())
helpers=section(u,'    fn transition(mip: u32, slice: u32)', '    fn folded(')
tests=section(u,'    fn transition_runs_join_only_complete_mip_and_slice_rectangles()', '    fn transition_runs_never_bridge_gaps_scopes_or_ambiguous_ranges()')
k=u.index('    fn transition_runs_never_bridge_gaps_scopes_or_ambiguous_ranges()')
tests+=u[k:u.index('\n    }',k)+6]
s+='\n#[cfg(test)]\nmod next_transition_tests {\n    use super::*;\n'+helpers+'    #[test]\n'+tests+'\n}\n'
save()
read('pipeline/manifest.rs')
replace('const RUNTIME_ONLY: [&str; 57] = [','const RUNTIME_ONLY: [&str; 58] = [\n    "LARP_TRANSITION_RUNS",')
save()