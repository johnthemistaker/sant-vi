from pathlib import Path as P
b=P(__file__).parent
gpu=P('crates/larp-gpu/src')
def replace(t,a,z,n=1):
 assert t.count(a)==n,(a,t.count(a))
 return t.replace(a,z)
def save(p,t):p.write_bytes(t.encode())
p=gpu/'draw.rs'
t=p.read_text()
a=t.index('#[inline]\nfn inc_drawn()')
e=t.index('/// Draws run on',a)
part=(b/'counts.rs').read_text().replace('self.flush_into([&DRAWN, &DISPATCHED, &DROPPED]);','''// Unlike a single global total, this also scales for short lists.
        let shard = my_counter_shard();
        self.flush_into([&shard.drawn, &shard.dispatched, &DROPPED]);''').replace('{ let v = c.load(Ordering::Relaxed); if v != 0 { c.store(0, Ordering::Relaxed); } v }','''{
            let v = c.load(Ordering::Relaxed);
            if v != 0 {
                c.store(0, Ordering::Relaxed);
            }
            v
        }''').replace('    }\n\n}\n','    }\n}\n')
t=t[:a]+part+'\n'+t[e:]
t=replace(t,'inc_drawn();','list.draw_counts.drew();',4)
t=replace(t,'inc_dispatched();','list.draw_counts.dispatched();',2)
t=replace(t,'DROPPED.fetch_add(1, Ordering::Relaxed);','list.draw_counts.dropped();',7)
save(p,t)
p=gpu/'host.rs'
t=p.read_text()
for k,r in [('pub(crate) zones: crate::cardzones::OnList,','pub(crate) draw_counts: crate::draw::ListDrawCounts,'),('zones: crate::cardzones::OnList::default(),','draw_counts: crate::draw::ListDrawCounts::new(),')]:
 indent=' '* (4 if 'pub' in k else 16)
 t=replace(t,k,k+'\n'+indent+r)
t=replace(t,'    fn prepare_close(&self) {','''    fn prepare_close(&self) {
        // Both native close and the title's deferred close finish recording here.
        self.draw_counts.flush();''')
t=replace(t,'        self._alive.used();\n        self.id.store(fresh_id()', '''        // A list discarded without close still contributes its recorded counts.
        self.draw_counts.flush();
        self._alive.used();
        self.id.store(fresh_id()''')
save(p,t)
p=gpu/'pager.rs'
t=p.read_text().replace('the category budgets in its ratio to the console pool. Where the','large category budgets in its ratio to the console pool. Where the')
t=replace(t,'/// Lowers category targets without restricting the admission of required loads.', '''/// Small categories can hold mission-critical pages. Do not shrink them
/// or charge the extra space to other categories. The native total stays intact.
fn category_target(native: u64, asked: u64, own: u64) -> u64 {
    if native < 64 << 20 || asked == 0 || asked >= own {
        return native;
    }
    ((u128::from(native) * u128::from(asked) / u128::from(own)) as u64) & !0xFFFF
}

/// Lowers category targets without restricting the admission of required loads.''')
t=replace(t,'((u128::from(c[0]) * u128::from(asked) / u128::from(own)) as u64) & !0xFFFF','category_target(c[0], asked, own)')
t=replace(t,'10485760, 5242880, 10485760, 655360, 0,','16 * MIB, 8 * MIB, 16 * MIB, MIB, 0,')
t=replace(t,'    fn category_scaling_leaves_default_and_nonreducing_targets_alone() {','''    fn small_categories_keep_every_byte_below_the_cutoff() {
        let cutoff = 64 << 20;
        for n in [0, 1, 65535, 16 << 20, cutoff - 1] {
            assert_eq!(category_target(n, 1, 2), n);
        }
        assert_eq!(category_target(cutoff, 1, 2), cutoff / 2);
        assert_eq!(category_target(cutoff + 65535, 1, 2), cutoff / 2);
        assert_eq!(category_target(cutoff, 1, 0), cutoff);
    }

    #[test]
    fn category_scaling_leaves_default_and_nonreducing_targets_alone() {''')
save(p,t)
p=gpu/'rt.rs'
t=p.read_text()
t=replace(t,'/// Maps `s` at `at`.\nfn put(m: &mut BTreeMap<u64, Structure>, at: u64, s: Structure) {','''/// A previously recorded list may still trace the old TLAS bytes even after
/// the CPU map names the new generation. Retire from submission, not recording.
fn previous<T>(old: &Option<Arc<T>>, new: &Option<Arc<T>>) -> Option<Arc<T>> {
    old.as_ref().filter(|o| new.as_ref().is_none_or(|n| !Arc::ptr_eq(o, n))).cloned()
}

#[test]
fn previous_generation_survives_replacement_but_is_not_pinned_when_shared() {
    let old = Some(Arc::new(7));
    let weak = Arc::downgrade(old.as_ref().unwrap());
    assert!(previous(&old, &old.clone()).is_none());
    assert!(previous(&None, &old).is_none());
    assert!(previous(&old, &None).is_some());
    let retained = previous(&old, &Some(Arc::new(7)));
    drop(old);
    assert!(weak.upgrade().is_some());
    drop(retained);
    assert!(weak.upgrade().is_none());
}

fn put(l: &HostList, m: &mut BTreeMap<u64, Structure>, at: u64, s: Structure) {
    if s.top && let Some(old) = m.get(&at).filter(|o| o.top) {
        let kept = (previous(&old.holds, &s.holds), previous(&old.span, &s.span));
        if kept.0.is_some() || kept.1.is_some() {
            l.defer_host(move || crate::host::retire(kept.clone()));
        }
    }''')
for i in (8,12):
 t=replace(t,'\n'+' '*i+'put(\n'+' '*(i+4)+'m,','\n'+' '*i+'put(\n'+' '*(i+4)+'l,\n'+' '*(i+4)+'m,')
a=t.index('    {\n        let mut s = heap_slots();',t.index('fn shown_built('))
e=t.index('    let shown = Shown {',a)
t=t[:a]+'''    let replaced = {
        let mut slots = heap_slots();
        slots.as_mut().filter(|s| s.built.get(&dest).is_some_and(|b| b.gpu == gpu)).map(|s| {
            let shown = s.built.get_mut(&dest).into_iter().chain(
                s.by_handle.values_mut().filter(|(t, _)| *t == dest).filter_map(|(_, now)| now.as_mut()),
            );
            let mut kept = Vec::new();
            for now in shown.filter(|n| n.gpu == gpu) {
                let old = (previous(&now.holds, holds), previous(&now.span, span));
                if old.0.is_some() || old.1.is_some() {
                    kept.push(old);
                }
                now.holds.clone_from(holds);
                now.span.clone_from(span);
            }
            kept
        })
    };
    if let Some(kept) = replaced {
        // Take the list lock only after releasing the descriptor slots lock.
        if !kept.is_empty() {
            l.defer_host(move || crate::host::retire(kept.clone()));
        }
        return;
    }
'''+t[e:]
t=replace(t,"// Scoped to this dispatch's writes: the pool instance array, the\n                // instances buffer, and (bound on the first dispatch) the counts.","// Order the title's writes globally unless the decoder already did.")
save(p,t)
