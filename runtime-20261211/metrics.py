from pathlib import Path
base=Path('src/crates/larp-gpu/src')
f=base/'rt.rs'
s=f.read_text(encoding='utf8')
s=s.replace('/// The bytes of an expanded copy of \x60geometries\x60, with their triangles.', '''/// The bytes, triangle count and representation. Tiny geometries were
/// slower in the standalone test, even when their storage was smaller.
fn production_plan(geometries: &[D3D12_RAYTRACING_GEOMETRY_DESC], allow_indexed: bool) -> (u64,u64,bool) {
    let (len,tri,indexed)=copy_plan(geometries,allow_indexed);
    if indexed && tri < 512 * geometries.len() as u64 {
        return (4 * (geometries.len() as u64 + 2) + 36 * tri,tri,false);
    }
    (len,tri,indexed)
}

static LAYOUT: [AtomicU64; 5] = [const { AtomicU64::new(0) }; 5];

/// Once per timing block. Bytes written over the interval and bytes still
/// reserved are separate quantities. Keep logging out of the allocator locks.
pub(crate) fn layout_line() {
    if !crate::cardzones::times() { return; }
    let Some(c) = made() else {return};
    let [copies,indexed,triangles,expanded,payload] = LAYOUT.each_ref().map(|v|v.swap(0,Ordering::Relaxed));
    let (pool_live,pool_peak) = ranges().as_ref().map_or((0,0), |p| (p.used,p.most));
    let (held,refused) = crate::sparse::position_memory();
    let (heap_bytes,heap_free,largest_free) = crate::heaps::card_pieces();
    tracing::info!(enabled=c.copies.indexed.is_some(), copies, indexed, triangles, expanded, payload,
        pool_live,pool_peak,held,refused,heap_bytes,heap_free,largest_free,"Sant-VI RT positions and DEFAULT heap bytes");
}

''')
s=s.replace('copy_plan(&job.geometries, ready.copies.indexed.is_some())','production_plan(&job.geometries, ready.copies.indexed.is_some())')
s=s.replace('        POS[X_WRITTEN].fetch_add','''        if crate::cardzones::times() {
            let g=jobs[*k].geometries.len() as u64;
            let expanded=4 * (g+2) + 36 * u64::from(first);
            let payload=if *indexed{
                let vertices=jobs[*k].geometries.iter().filter(|d| triangles_of(d)>0)
                    .map(|d| u64::from(unsafe{ d.Anonymous.Triangles.VertexCount })).sum::<u64>();
                4 + 8*g + 8*u64::from(first) + 12*vertices
            }else{expanded};
            for (counter,value) in LAYOUT.iter().zip([1,u64::from(*indexed),u64::from(first),expanded,payload]) {
                counter.fetch_add(value,Ordering::Relaxed);
            }
        }
        POS[X_WRITTEN].fetch_add''')
# Carry the already calculated length into the recorder, avoiding another geometry walk.
s=s.replace('Vec<(usize, Arc<Range>, bool)>','Vec<(usize, Arc<Range>, bool, u64)>').replace('writes.push((k, r.clone(), indexed));','writes.push((k, r.clone(), indexed, len));')
s=s.replace('writes: &[(usize, Arc<Range>, bool)]','writes: &[(usize, Arc<Range>, bool, u64)]').replace('for (k, range, indexed) in writes','for (k, range, indexed, payload) in writes')
a=s.index('            let payload=if *indexed{');b=s.index('            for (counter,value)',a)
s=s[:a]+s[b:];s=s.replace('u64::from(first),expanded,payload])','u64::from(first),expanded,*payload])')
f.write_bytes(s.encode())
f=base/'heaps.rs'
s=f.read_text(encoding='utf8')+'''
/// Backing, free bytes and largest contiguous hole, including the single spare.
pub(crate) fn card_pieces() -> (u64,u64,u64) {
    let mut result=(0,0,0);
    for h in pools()[Kind::Card as usize].heaps.iter().flatten(){
        result.0+=h.capacity;
        result.1+=h.free_bytes;
        result.2=result.2.max(h.free.values().copied().max().unwrap_or(0));
    }
    result
}
'''
f.write_bytes(s.encode())
f=base/'sparse.rs';s=f.read_text(encoding='utf8')+'''
/// Tile bytes held (including the idle grace interval) and cumulative allocation failures.
pub(crate) fn position_memory() -> (u64, u64) {
    let i=Class::Positions as usize;
    (HELD[i].load(Ordering::Relaxed), REFUSED[i].load(Ordering::Relaxed))
}
'''
f.write_bytes(s.encode())
f=base/'host.rs';s=f.read_text(encoding='utf8').replace('        crate::heapfeed::line(frames);','        crate::heapfeed::line(frames);\n        crate::rt::layout_line();');f.write_bytes(s.encode())
f=base/'rt/gpu_test.rs';s=f.read_text(encoding='utf8').replace('    assert_eq!(plan(0, 0),', '''    assert_eq!(production_plan(&[desc(80,128,6,16,16,0,false)],true),(4620,128,false));
    assert!(production_plan(&[desc(320,512,6,16,16,0,false)],true).2);
    assert_eq!(plan(0, 0),''');f.write_bytes(s.encode())
f=base/'rt/composed.rs';s=f.read_text(encoding='utf8').replace('copy_plan(&descs, indexed)','production_plan(&descs, indexed)');f.write_bytes(s.encode())

