from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read('shadow.rs')
a=(cl/'shadow.rs').read_text('utf8')
old=section(s,'fn changed_runs(now:','/// Host copies alive')
replace(old,'''// Clancy 12728795: exact byte ranges, including unaligned tails.
'''+section(a,'fn changed_runs_scalar(now:','/// Host copies alive'))
i=a.index('    fn changed_runs_matches_scalar_across_edge_cases_and_fuzz()')
s+='\n#[cfg(test)]\nmod next_shadow_diff {\n    use super::*;\n    #[test]\n'+a[i:a.index('\n    }',i)+6]+'\n}\n'
save()
read('rr/gbuffer.rs')
replace('    fn latest_for(&self,','''    fn reset(&mut self, keep_frame: Option<u64>) {
        self.entries.retain(|bound| Some(bound.frame) == keep_frame);
    }

    fn latest_for(&self,''')
replace('pub(crate) fn latest()','''pub(super) fn reset(keep_frame: Option<u64>) {
    LATEST.lock().unwrap_or_else(|e| e.into_inner()).reset(keep_frame);
}

pub(crate) fn latest()''')
s+='''
#[test]
fn next_reset_discards_previous_scene_but_preserves_current_bindings() {
    let mut cache = SizeCache::default();
    for frame in [7, 8, 9] {
        cache.record(Bound { frame, slots: vec![1], size: [frame as u32, 720] });
    }
    cache.reset(Some(8));
    assert_eq!(cache.entries.len(), 1);
    assert_eq!(cache.latest().unwrap().frame, 8);
    cache.reset(None);
    assert!(cache.latest().is_none());
}
'''
save()
read('rr.rs')
replace('static VIEW: Mutex<Option<View>>','static VIEW: Mutex<Option<(View, u64)>>')
replace('*VIEW.lock().unwrap_or_else(|e| e.into_inner()) = Some(view);','*VIEW.lock().unwrap_or_else(|e| e.into_inner()) = Some((view, crate::queue::presented() + 1));')
replace('pub(crate) fn view() -> Option<View> {','fn view(fresh: &std::ops::RangeInclusive<u64>) -> Option<View> {')
replace('    let mut v = (*VIEW.lock().unwrap_or_else(|e| e.into_inner()))?;','''    let (mut v, frame) = (*VIEW.lock().unwrap_or_else(|e| e.into_inner()))?;
    if !fresh.contains(&frame) { return None; }''')
replace('pub(crate) fn release_guides() {',section(u,'pub(crate) fn reset_guides(', 'pub(crate) fn release_guides() {')+'''pub(crate) fn release_guides() {
    reset_guides(None);''')
replace('if now.saturating_sub(bound.frame) > FRESH_FRAMES {','let fresh = now.saturating_sub(FRESH_FRAMES)..=now;\n    if !fresh.contains(&bound.frame) {')
replace('&& now.saturating_sub(frame) <= FRESH_FRAMES','&& fresh.contains(&frame)')
replace('let view = view();','let view = view(&fresh);')
save()
read('dlss.rs')
replace('    crate::slotfree::frame_reset();','    crate::slotfree::frame_reset();\n    crate::rr::reset_guides(None);')
replace('    let dispatch = ctx.dispatches.fetch_add(1, Relaxed) + 1;','''    let dispatch = ctx.dispatches.fetch_add(1, Relaxed) + 1;
    if reset {
        crate::rr::reset_guides(Some(crate::queue::presented() + 1));
    }''')
save()
read('mips.rs')
replace('static MIPS: Mutex<Option<Mips>> = Mutex::new(None);','''static MIPS: std::sync::RwLock<Option<Mips>> = std::sync::RwLock::new(None);
static KEPT_BYTES: AtomicU64 = AtomicU64::new(0);

// Read probes neither start an upload nor mutate slot ownership. A missing
// registry is indistinguishable from a registry with no registered handles.
fn read_mips<R>(f: impl FnOnce(&Mips) -> R) -> R {
    let g = MIPS.read().unwrap_or_else(|e| e.into_inner());
    if let Some(m) = g.as_ref() { return f(m); }
    drop(g);
    with_mips(|m| f(m))
}

fn record_ref(m: &Mips, handle: u64) -> Result<&Record, usize> {
    let (index, generation) = parts(handle).ok_or(UNKNOWN)?;
    let slot = m.slots.get(index as usize).ok_or(UNKNOWN)?;
    if generation == 0 { return Err(UNKNOWN); }
    if slot.generation != generation { return Err(STALE); }
    slot.record.as_ref().ok_or(STALE)
}

fn mip_record_ref(m: &Mips, handle: u64) -> Result<&Record, usize> {
    record_ref(m, handle).and_then(|r| if r.loaded.is_some() { Err(OTHER_KIND) } else { Ok(r) })
}''')
replace('    let mut g = MIPS.lock().unwrap_or_else(|e| e.into_inner());\n    f(g.get_or_insert_with(Mips::default))','''    let mut g = MIPS.write().unwrap_or_else(|e| e.into_inner());
    let m = g.get_or_insert_with(Mips::default);
    let result = f(m);
    KEPT_BYTES.store(m.store.kept_bytes, Relaxed);
    result''')
replace('MIPS.try_lock()', 'MIPS.try_write()')
replace('        compact(m, selected, bounded);','        compact(m, selected, bounded);\n        KEPT_BYTES.store(m.store.kept_bytes, Relaxed);')
replace("/// The bytes of the kept textures ("+chr(96)+"crate::hostmem"+chr(96)+"'s line), under the\n/// handles' lock.","/// Last committed count for memory telemetry. Never used for slot lifetime.")
replace('    with_mips(|m| m.store.kept_bytes)','    KEPT_BYTES.load(Relaxed)')
replace('unsafe impl Send for Unsent {}','''unsafe impl Send for Unsent {}
// SAFETY: detile completes before publication. The retained buffer pins
// immutable upload bytes. Only exclusive registry access can remove it.
unsafe impl Sync for Unsent {}''')
assert s.count('with_mips(|m| match mip_record(m, handle)')==3
s=s.replace('with_mips(|m| match mip_record(m, handle)','read_mips(|m| match mip_record_ref(m, handle)')
assert s.count('with_mips(|m| match record(m, handle)')==2
s=s.replace('with_mips(|m| match record(m, handle)','read_mips(|m| match record_ref(m, handle)')
replace('let found = with_mips(|m| {\n        let before = m.buffers','let found = read_mips(|m| {\n        let before = m.buffers')
replace('if with_mips(|m| record(m, handle).is_ok())','if read_mips(|m| record_ref(m, handle).is_ok())')
replace('with_mips(|m| record(m, handle).is_ok_and','read_mips(|m| record_ref(m, handle).is_ok_and')
save()