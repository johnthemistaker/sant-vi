exec(open('repair1.py',encoding='utf8').read().split("load('shadow')")[0])
load('pipeline/make')
x('    if !workers() {\n        if p.queue_state.swap(MAKING, Ordering::Relaxed) == NOT_QUEUED {','''    if !workers() {
        if claim_inline(p) {''')
x('/// How many pipeline workers may run concurrently during active gameplay','''// No worker started. Serialize the claim with release_if_unasked even
// in this mode. Never call into the driver with QUEUE held.
fn claim_inline(p: &Pending) -> bool {
    let _queue = QUEUE.lock().unwrap_or_else(|e| e.into_inner());
    p.queue_state.compare_exchange(NOT_QUEUED, MAKING, Ordering::Relaxed, Ordering::Relaxed).is_ok()
}

#[test]
fn inline_promotion_racing_release_has_a_producer() {
    for _ in 0..128 {
        let p = Pending::new(Vec::new(), None);
        assert!(claim_inline(&p));
        std::thread::scope(|s| {
            let waiter = s.spawn(|| {
                p.asked.store(7, Ordering::Relaxed);
                claim_inline(&p)
            });
            let released = p.release_if_unasked();
            assert_eq!(released, waiter.join().unwrap());
            assert_eq!(p.queue_state.load(Ordering::Relaxed), MAKING);
        });
    }
}

/// How many pipeline workers may run concurrently during active gameplay''')
x('    if !p.computes() && (wants.base.is_some() || prior_draws().contains(p.key())) {','''    let requested = wants.base.is_some() || wants.quad.is_some();
    if !p.computes() && (requested || prior_draws().contains(p.key())) {''')
x('|| (selective && (wants.base.is_some() || p.preload_tier()', '|| (selective && (requested || p.preload_tier()')
x('            let q = shared(Pending::quad_of(&p));','''            if !requested {
                p.mark_preload_drawn();
                queue(&p);
            }
            let q = shared(Pending::quad_of(&p));''')
save()
