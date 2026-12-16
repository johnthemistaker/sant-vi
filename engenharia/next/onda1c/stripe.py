from pathlib import Path
p=Path('crates/larp-gpu/src/descriptor/stage.rs')
s=p.read_text('utf8')
a=s.index('/// Every [`SWEEP_FRAMES`] frames: lets go')
b=s.index('    let mut ended: Vec<Ended>',a)
s=s[:a]+'''/// Whiskey 0.1.1 via PIVO: one page/shard stripe per frame. When a
/// submission is skipped, cover the intervening stripes exactly once.
struct SweepWindow {
    first: u64,
    count: u64,
}

impl SweepWindow {
    fn claim(last: &AtomicU64, frame: u64) -> Option<Self> {
        let previous = last.load(Relaxed);
        if frame <= previous { return None; }
        last.compare_exchange(previous, frame, Relaxed, Relaxed).ok()?;
        Some(Self {
            first: (previous + 1) % SWEEP_FRAMES,
            count: (frame - previous).min(SWEEP_FRAMES),
        })
    }

    fn visits(&self, index: usize) -> bool {
        (index as u64 + SWEEP_FRAMES - self.first) % SWEEP_FRAMES < self.count
    }
}

/// A maker may have installed a fresh generation since the cheap age
/// check. Hold the same lock as put_kept before resetting its key.
fn claim_idle_entry(e: &Entry, now: u64) -> Option<std::sync::MutexGuard<'_, Option<Arc<Kept>>>> {
    let held = e.kept.try_lock().ok()?;
    let key = e.key.load(Acquire);
    if key != 0 {
        if now.saturating_sub(e.used.load(Relaxed)) <= IDLE_FRAMES
            || e.key.compare_exchange(key, 0, AcqRel, Relaxed).is_err()
        {
            return None;
        }
        moved_now();
    }
    Some(held)
}

/// Retire idle views outside the range and shard locks. Preserve the
/// per-page cadence and the original cadence of per-thread cleanup.
pub(crate) fn sweep() {
    static SWEPT: AtomicU64 = AtomicU64::new(0);
    let frame = crate::frame::current();
    let Some(window) = SweepWindow::claim(&SWEPT, frame) else { return };
    let now = frame.saturating_add(1);
'''+s[b:]
a=s.index('pub(crate) fn sweep()')
b=s.index('/// What [`carry`]',a)
f=s[a:b]
f=f.replace('            let Some(page) = page.get()', '            if !window.visits(p) { continue; }\n            let Some(page) = page.get()')
i=f.index('                let key = e.key.load(Acquire);')
j=f.index('                e.used.store(0, Relaxed);',i)
f=f[:i]+'''                if now.saturating_sub(used) <= IDLE_FRAMES && e.key.load(Acquire) != 0 {
                    continue;
                }
                let Some(mut held) = claim_idle_entry(e, now) else { continue };
'''+f[j:]
f=f.replace('    for shared in &SHARED {','    for (index, shared) in SHARED.iter().enumerate() {\n        if !window.visits(index) { continue; }')
i=f.index('            let idle: Vec<u64>')
j=f.index('                if gone.iter().any',i)
f=f[:i]+'''            gone.extend(shared.extract_if(|_, view| now.saturating_sub(view.used.load(Relaxed)) > IDLE_FRAMES)
                .map(|(_, view)| view));
            if !gone.is_empty() {
'''+f[j:]
f=f.replace('    retire_all(ended);','    retire_all(ended);\n    if !window.visits(0) { return; }')
s=s[:a]+f+'''#[cfg(test)]
mod wave1c_sweep {
    use super::*;

    #[test]
    fn each_cycle_covers_pages_and_shards_once_even_across_gaps() {
        let last = AtomicU64::new(0);
        assert!(SweepWindow::claim(&last, 0).is_none());
        for schedule in [[1, 2, 3, 4], [5, 5, 7, 8], [10, 10, 9, 12]] {
            let mut hits = [0; PAGES];
            for frame in schedule {
                if let Some(window) = SweepWindow::claim(&last, frame) {
                    for (i, n) in hits.iter_mut().enumerate() {
                        *n += usize::from(window.visits(i));
                    }
                }
            }
            assert!(hits.iter().all(|&v| v == 1));
        }
        let all = SweepWindow::claim(&last, 100).unwrap();
        assert!((0..PAGES.max(SHARDS)).all(|i| all.visits(i)));
        let one = SweepWindow::claim(&last, 101).unwrap();
        assert_eq!((0..PAGES).filter(|&i| one.visits(i)).count(), PAGES / 4);
        assert_eq!((0..SHARDS).filter(|&i| one.visits(i)).count(), SHARDS / 4);
    }

    #[test]
    fn stale_observation_cannot_clear_busy_or_renewed_entry() {
        let e = Entry::default();
        e.used.store(1, Relaxed);
        e.key.store(7, Release);
        let busy = e.kept.lock().unwrap();
        assert!(claim_idle_entry(&e, 20).is_none());
        assert_eq!(e.key.load(Acquire), 7);
        e.used.store(20, Relaxed);
        e.key.store(8, Release);
        drop(busy);
        assert!(claim_idle_entry(&e, 20 + IDLE_FRAMES).is_none());
        assert_eq!(e.key.load(Acquire), 8);
        assert!(claim_idle_entry(&e, 21 + IDLE_FRAMES).is_some());
        assert_eq!(e.key.load(Acquire), 0);
    }

    #[test]
    fn concurrent_claims_visit_the_same_frame_only_once() {
        let frame = AtomicU64::new(0);
        std::thread::scope(|scope| {
            let workers: Vec<_> = (0..8).map(|_| scope.spawn(|| SweepWindow::claim(&frame, 9))).collect();
            assert_eq!(workers.into_iter().filter_map(|w| w.join().unwrap()).count(), 1);
        });
    }
}

'''+s[b:]
p.write_bytes(s.encode())
