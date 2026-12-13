from pathlib import Path
p=Path('src/crates/larp-gpu/src/rt.rs')
s=p.read_text()
a=s.index('    let align = |a: u64|',s.index('fn write_copies(')); b=s.index('    let mut previous_views',a)
align=s[a:b];s=s[:a]+s[b:]
a=s.index('        let job = &jobs[*k];',s.index('fn write_copies('))
b=s.index('        l.hold(Box::new(range.clone()));',a)
body=s[a:b].split('\n',1)[1]
body=body.replace('job.geometries','descs').replace('*indexed','indexed').replace('copies.gpu','pool').replace('let output = pool + range.at;', 'let output = pool + offset;').replace('range.len','len').replace('l.list.','list.').replace('&mut previous_views','previous_views')
body='\n'.join(l[4:] for l in body.splitlines())
s=s[:a]+'''        let first = record_positions(&l.list, copies.gpu, range.at, range.len, &jobs[*k].geometries, *indexed, &mut previous_views);
'''+s[b:]
a=s.index('fn position_groups')
s=s[:a]+'''/// Shared with the standalone D3D12 equivalence test. The caller has bound
/// the selected pass. All addresses stay alive through queue completion.
fn record_positions(
    list: &ID3D12GraphicsCommandList,
    pool: u64,
    offset: u64,
    len: u64,
    descs: &[D3D12_RAYTRACING_GEOMETRY_DESC],
    indexed: bool,
    previous_views: &mut Option<[u64; 4]>,
) -> u32 {
'''+align+body+'''    first
}

'''+s[a:]
p.write_bytes(s.encode())

