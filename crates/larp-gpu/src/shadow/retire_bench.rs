//! CPU-only proxy. Exercise the real retire path with no GPU flight outstanding.
use super::{Entry, unregister_from};
use std::{
    collections::BTreeMap,
    hint::{black_box, spin_loop},
    sync::{
        Arc, Barrier, RwLock,
        atomic::{AtomicBool, AtomicUsize, Ordering},
    },
    time::Instant,
};

struct Payload(usize, Arc<AtomicUsize>);
impl Drop for Payload {
    fn drop(&mut self) {
        for _ in 0..self.0 {
            spin_loop();
        }
        self.1.fetch_add(1, Ordering::Relaxed);
    }
}

#[test]
#[ignore = "CPU-only retirement and reader contention benchmark"]
fn measure_retirement() {
    for (n, spins, reader) in [
        (32, 0, false),
        (8192, 0, false),
        (8192, 0, true),
        (4096, 96, true),
    ] {
        for pair in 0..12 {
            for outside in [pair % 2 != 0, pair % 2 == 0] {
                let drops = Arc::new(AtomicUsize::new(0));
                let table = RwLock::new(
                    (0..n)
                        .map(|i: usize| {
                            let obj = Arc::new(Payload(spins, drops.clone()));
                            (
                                (i as u64, i),
                                Entry {
                                    end: i as u64 + 1,
                                    shadow: Some(obj),
                                    taken: false,
                                    upload: false,
                                    object: None,
                                },
                            )
                        })
                        .collect::<BTreeMap<_, _>>(),
                );
                let stop = AtomicBool::new(false);
                let ready = Barrier::new(1 + reader as usize);
                let mut samples = Vec::with_capacity(n * 2);
                let mut changed = 0u64;
                let elapsed = std::thread::scope(|scope| {
                    if reader {
                        scope.spawn(|| {
                            ready.wait();
                            while !stop.load(Ordering::Acquire) {
                                let t = Instant::now();
                                let map = table.read().unwrap();
                                let wait = t.elapsed().as_nanos() as u64;
                                black_box(map.len());
                                drop(map);
                                samples.push(wait);
                            }
                        });
                    }
                    ready.wait();
                    let t = Instant::now();
                    for i in 0..n {
                        let mut invalidate = |lo, hi| changed += black_box(hi) - black_box(lo);
                        if outside {
                            unregister_from(
                                || table.write().unwrap(),
                                i,
                                i as u64,
                                invalidate,
                                crate::host::retire,
                            );
                        } else {
                            let mut locked = table.write().unwrap();
                            if let Some(entry) = locked.remove(&(i as u64, i)) {
                                invalidate(i as u64, entry.end);
                            }
                        }
                    }
                    let elapsed = t.elapsed().as_nanos();
                    stop.store(true, Ordering::Release);
                    elapsed
                });
                assert_eq!(changed, n as u64);
                assert_eq!(drops.load(Ordering::Relaxed), n);
                assert!(table.read().unwrap().is_empty());
                samples.sort_unstable();
                let p95 = samples.get(samples.len() * 95 / 100).copied().unwrap_or(0);
                println!(
                    "RETIRE n={n} spins={spins} reader={} pair={pair} fast={} ns={elapsed} reads={} p95ns={p95}",
                    reader as u8,
                    outside as u8,
                    samples.len()
                );
            }
        }
    }
}
