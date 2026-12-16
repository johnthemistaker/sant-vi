from pathlib import Path
exec((Path(__file__).parent/'tune.py').read_text('utf-8-sig').split("get('heaps')")[0])
get('mips')
sub('''    let figures = crate::cardmem::figures().map(|f| (f.used, f.target()));
    let Some(card_over)''','''    static PRESSURE: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    let bounded = *PRESSURE.get_or_init(|| std::env::var("LARP_COMPACT_TEXTURES").as_deref() == Ok("pressure"));
    let frame = crate::frame::current();
    if bounded && !frame.is_multiple_of(8) {
        return;
    }
    let figures = crate::cardmem::figures().map(|f| (f.used, f.target()));
    if bounded && !figures.is_some_and(|(used, target)| used > target) {
        return;
    }
    let Some(card_over)''')
sub('    // Under pressure we can retry on the next frame if a worker is','''    // Scan just one sparse heap per tick. Rotate over the candidates rather
    // than trying the same blocked texture every time the budget is tight.
    let selected = if bounded {
        let start = (frame / 8) as usize % sparse.len();
        &sparse[start..=start]
    } else {
        &sparse[..]
    };
    // Under pressure we can retry on the next tick if a worker is''')
sub('compact(m, &sparse);','compact(m, selected, bounded);')
sub('fn compact(m: &mut Mips, sparse: &[u64]) {','''// Don't copy fragments of a heap pinned by unmovable resources. Both the
// bytes and number of exchanges are bounded even for shared mip handles.
fn evacuable(taken: u64, size: u64, tracked: Option<u64>, handles: usize) -> bool {
    taken != 0 && taken <= size / 2 && taken <= 8 << 20
        && tracked == Some(taken) && (1..=24).contains(&handles)
}

#[test]
fn pressure_move_needs_complete_sparse_heap_and_bounded_work() {
    let m = 1 << 20;
    assert!(evacuable(8*m, 16*m, Some(8*m), 24));
    assert!(!evacuable(8*m, 16*m, Some(7*m), 24));
    assert!(!evacuable(8*m, 16*m, None, 1));
    assert!(!evacuable(0, 16*m, Some(0), 1));
    assert!(!evacuable(9*m, 32*m, Some(9*m), 1));
    assert!(!evacuable(5*m, 8*m, Some(5*m), 1));
    assert!(!evacuable(m, 16*m, Some(m), 25));
}

fn compact(m: &mut Mips, sparse: &[u64], bounded: bool) {''')
sub('''    order.sort_by_key(|g| g.rank);
    let (mut moved''','''    let mut reserved = Vec::new();
    if bounded {
        let Some(source) = order.first().and_then(|g| g.hosted.made()) else { return };
        let Some((heap, taken, size)) = crate::texheap::occupancy(source) else { return };
        let tracked = order.iter().try_fold(0u64, |sum, g| sum.checked_add(g.hosted.bytes()?));
        let handles = order.iter().map(|g| g.handles.len()).sum();
        if sparse != [heap] || !evacuable(taken, size, tracked, handles) {
            return;
        }
        // Find places for the largest first. No changes to the handle table
        // or copy queue until the whole plan fits in existing denser heaps.
        // A failure here drops every temporary reference with the plan.
        order.sort_unstable_by_key(|g| std::cmp::Reverse(g.hosted.bytes()));
        for g in &order {
            let Some(old) = g.hosted.made() else { return };
            if single_plane_subresources(g.hosted.desc()).is_none() { return; }
            let Some(pair) = crate::texheap::relocate(host, old) else {
                COMPACTED[3].fetch_add(1, Relaxed);
                return;
            };
            if Some(pair.1) != g.hosted.bytes() { return; }
            reserved.push(pair);
        }
        // Other producers can allocate concurrently. This last check avoids
        // spending a copy on a heap that has already refilled.
        if crate::texheap::occupancy(source) != Some((heap, taken, size)) { return; }
    } else {
        order.sort_by_key(|g| g.rank);
    }
    let mut staged = reserved.into_iter();
    let (mut moved''')
sub('''        let Some((texture, size)) = crate::texheap::relocate(host, old) else {''','''        let destination = if bounded { staged.next() } else { crate::texheap::relocate(host, old) };
        let Some((texture, size)) = destination else {''')
sub('''        let Some(source) = order.first().and_then(|g| g.hosted.made()) else { return };''','''        let Some(source) = order.first().and_then(|g| g.hosted.made()).cloned() else { return };''')
sub('crate::texheap::occupancy(source)','crate::texheap::occupancy(&source)',2)
save()