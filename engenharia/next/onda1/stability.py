from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
for commit,paths in [('df5c08d2',[]),('f903b8d7',[]),('cfb21b3f',[]),('50eb1f7a',[]),('4434c3fc',['descriptor.rs','descriptor/stage.rs']),('da609f05',['texevents.rs'])]:
 sp.run(['git','-C',str(repo),'apply','--ignore-space-change',*['--include=crates/larp-gpu/src/'+p for p in paths],str(v/(commit+'.patch'))],check=True)
read('shadow.rs')
replace('    if crate::pieces::holds(address, len) {','    if crate::pieces::meets(address, end) {')
# Publish under the registry write lock. No thread that scans CARDED
# should acquire the buffer map lock, including via a last-Arc destructor.
for ref,marker in [('copy','            entry.shadow = Some(copy.clone());'),('replacement','        let old = entry.shadow.replace(replacement.clone())')]:
 line='CARDED.lock().unwrap_or_else(|e| e.into_inner()).push(Arc::downgrade(&'+ref+'));'
 if ref=='copy':
  move='            if copy.card.is_some() {\n                '+line+'\n            }\n'
 else:move='        '+line+'\n'
 replace(move,'')
 replace(marker,move+marker)
save()
read('resource.rs')
line='        crate::descriptor::forget(std::ptr::from_ref::<Resource>(self) as usize);\n'
replace(line,'')
idx=s.index('        let made = self',s.index('impl Drop for Resource {'))
s=s[:idx]+line+s[idx:]
save()
read('sparse.rs')
replace('    let mut geometry = false;', '''    let mut geometry = false;
    let mut ended_geometry = false;''')
replace('            let Some(k) = e.chunks.remove(&c) else { continue };','''            let Some(k) = e.chunks.remove(&c) else { continue };
            // Copy writes to another part of the live buffer must not
            // overlap an idle unmap either (Clancy 0149d095).
            geometry |= e.class == Class::Geometry;''')
replace('            for (c, k) in e.chunks {','''            ended_geometry |= e.class == Class::Geometry && !e.chunks.is_empty();
            for (c, k) in e.chunks {''')
replace('    if !unmaps.is_empty() {','''    // Drain only previously signalled copies. Future copy submissions
    // wait on the tile fence signalled below, never the other way round.
    if geometry || ended_geometry {
        host.tiles_behind_copies();
    }
    if !unmaps.is_empty() {''')
save()
read('host.rs')
marker="    /// A send mapped chunks of the pieces' buffers on the graphics queue"
replace(marker,'''    /// Under the submission lock, before a change to geometry mappings.
    pub(crate) fn tiles_behind_copies(&self) {
        self.behind_copies(crate::queues::GRAPHICS);
    }

'''+marker)
save()
read('bvh.rs')
replace('let ib = crate::pieces::readable(ib, 12, crate::pieces::Reader::PackedIndices);','let (ib, piece) = crate::pieces::readable_live(ib, 12, crate::pieces::Reader::PackedIndices);')
replace('''    let (Some(d0), Some(d1)) = (read::<u32>(ib), read::<u32>(ib + 4)) else {
        return 0;
    };''','''    let header = || Some((read::<u32>(ib)?, read::<u32>(ib.checked_add(4)?)?));
    let Some((d0, d1)) = (match piece {
        Some(p) => p.read(ib as usize, 12, header).flatten(),
        None => header(),
    }) else { return 0 };''')
replace('    if !records.is_empty() && !crate::host::read_into((ib + 12) as *const u8, &mut records) {','''    let Some(start) = ib.checked_add(12) else { return 0 };
    let len = records.len();
    let mut scan = || crate::host::read_into(start as *const u8, &mut records);
    if len != 0 && !match piece {
        Some(p) => p.read(start as usize, len, scan).unwrap_or(false),
        None => scan(),
    } {''')
save()
f=root.parent/'d3d12ma/D3D12MemAlloc.cpp'
s=f.read_text('utf8');eol='\r\n' if b'\r\n' in f.read_bytes() else '\n'
replace('''    if (g_LarpTlsfNarrowSearch.load(std::memory_order_relaxed))
    {
        const UINT32 lowest = GetListIndex(allocSize);
        if (nextListIndex + 1 < lowest)
            nextListIndex = lowest - 1;
        UINT32 upperIndex = 0;''','''    // Clancy 8ae3a244: lower bins cannot hold allocSize, independently
    // of the optional tighter upper bound.
    const UINT32 lowest = GetListIndex(allocSize);
    if (lowest > 0 && nextListIndex < lowest - 1)
        nextListIndex = lowest - 1;
    if (g_LarpTlsfNarrowSearch.load(std::memory_order_relaxed))
    {
        UINT32 upperIndex = 0;''')
save()