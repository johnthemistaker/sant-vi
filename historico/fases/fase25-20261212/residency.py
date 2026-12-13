p='pipeline/make/ahead.rs'
s=read(p)
old=section(s,'/// Runs on the existing serialized writer','    let history = p.history.lock()')
drain=old[old.index('    let mut expired = 0;'):]
drain=drain.replace('            if n != 0 {\n                p.dirty.store(true, Ordering::Release);\n            }\n','').replace('        for (item, _) in retained {','        let mut bytes = 0u64;\n        for (item, charge) in retained {').replace('                expired += usize::from(value.is_some());','                if value.is_some() { expired += 1; bytes += charge; }')
drain=drain.rstrip()[:-1]+'''    if expired > 0 {
            tracing::info!(expired, estimated_bytes=bytes, "PSO shelf reclaimed");
        }
    }
    expired
}

'''
sub(p,old,'''/// Residency checks are separate from disk checkpoints. The sweep
/// only queues work. All COM releases run on the writer, outside locks.
pub(in crate::pipeline) fn resident() -> bool {
    super::adaptive::enabled() && open() && plan().is_some_and(|p| {
        p.shelf.try_lock().is_ok_and(|s| !s.is_empty())
    })
}

pub(in crate::pipeline) fn trim() -> usize {
    let Some(p) = plan() else { return 0 };
'''+drain+'''pub(in crate::pipeline) fn save() {
    super::adaptive::save();
    let Some(p) = plan() else { return };
    let expired = trim();
    if !p.dirty.swap(false, Ordering::AcqRel) {
        return;
    }
''')
sub(p,'                crate::f2::Pso::outcome(&mut event, "dxil_ready_deferred");','''                plan.elapsed_us.fetch_add(start.elapsed().as_micros() as u64, Ordering::Relaxed);
                crate::f2::Pso::outcome(&mut event, "dxil_ready_deferred");''')
p='pipeline/blobs.rs'
sub(p,'    Created,\n}', '    Created,\n    TrimShelf,\n}')
sub(p,'        Job::Created => 0,','        Job::Created | Job::TrimShelf => 0,')
sub(p,'        if let Job::Entry { name, blob, replace } = job {','''        if matches!(&job, Job::TrimShelf) {
            super::make::ahead::trim();
            TRIM_PENDING.store(false, Release);
        }
        if let Job::Entry { name, blob, replace } = job {''')
sub(p,"/// Called once a second by the host's sweep: at most",'''static TRIM_PENDING: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);

/// Called once a second by the host's sweep: at most''')
sub(p,'    if now < LAST.load(Relaxed) + 20_000 {','''    if super::make::ahead::resident() && !TRIM_PENDING.swap(true, AcqRel)
        && !send(Job::TrimShelf) {
        TRIM_PENDING.store(false, Release);
    }
    if now < LAST.load(Relaxed) + 20_000 {''')
p='pipeline/make/adaptive.rs'
sub(p,'"retained" | "published" | "handoff" | "retention_limit"','"retained" | "published" | "handoff" | "retention_limit" | "dxil_ready_deferred"')
sub(p,'''        e.attempts = e.attempts.saturating_add(1);''','''        // A later take() publishes an existing object. A deferred
        // translation has not reached Create yet. Count physical creates.
        if source != "retained" && action != "dxil_ready_deferred" {
            e.attempts = e.attempts.saturating_add(1);
        }''')
sub(p,'    fn unknown_limits_fail_closed() {','''    fn count_create_once_and_preserve_deferred_translation() {
        let key = "0123456789abcdef0123456789abcdef";
        for (action,source,dxil,cached) in [
            ("dxil_ready_deferred","",57000,0),
            ("retained","disk",3,312000),
            ("published","retained",0,0),
        ] {
            observed(key,true,action,source,[dxil,0,0,0,cached,0,0]);
        }
        let row = ROWS.lock().unwrap().remove(&(key.to_owned(),true)).unwrap();
        assert_eq!((row.attempts,row.cached,row.dxil,row.hit),(1,312000,57000,true));
    }

    #[test]
    fn unknown_limits_fail_closed() {''')
p='pipeline/replay.rs'
sub(p,'pub(super) fn memory_for_probe() -> Option<crate::cardmem::Figures> {','''static AFTER_FILL: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
pub(super) fn memory_for_probe() -> Option<crate::cardmem::Figures> {
    if AFTER_FILL.load(Relaxed) != 0 {
        return Some(crate::cardmem::Figures { used: 8 << 30, budget: 7 << 30, system: 8 << 30 });
    }''')
sub(p,'        let mem1 = memory(&adapter);','''        if param("SANT_AFTER_FILL", 0) > 0 {
            assert!(make::ahead::resident());
            super::save_pipeline_cache();
            AFTER_FILL.store(1, Relaxed);
            let n = make::ahead::trim();
            assert!(n > 0 && n <= 16);
            assert!(make::ahead::resident());
            let mut total = n;
            for _ in 0..16 { total += make::ahead::trim(); }
            assert_eq!(make::ahead::trim(),0);
            assert!(make::ahead::resident());
            println!("AFTER_FILL first={n} total={total}");
            AFTER_FILL.store(0, Relaxed);
        }
        let mem1 = memory(&adapter);''')
