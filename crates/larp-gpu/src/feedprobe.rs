//! Optional CPU intervals attached only to direct graphics submissions.
//! Use the duration of the unsent gap, anchored at the existing clock query.
//! No raw GPU tick is compared to a host timestamp.
use std::{
    cell::Cell,
    sync::{
        Mutex, OnceLock,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
    time::Instant,
};

#[inline]
pub(crate) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S01_FEED").is_some_and(|s| s == "1"))
}
pub(crate) fn now() -> u64 {
    static START: OnceLock<Instant> = OnceLock::new();
    START.get_or_init(Instant::now).elapsed().as_micros() as u64 + 2
}
#[derive(Clone, Copy, Default)]
struct Batch {
    enter: u64,
    closed: u64,
    last: u64,
    drained: u64,
    pending: u64,
    promoted: u64,
    slept: u64,
    stolen: u64,
}
thread_local! {static CURRENT: Cell<Option<Batch>> = const {Cell::new(None)};}
pub(crate) struct Scope(Option<Batch>);
impl Drop for Scope {
    fn drop(&mut self) {
        CURRENT.set(self.0);
    }
}
pub(crate) fn begin() -> Option<Scope> {
    enabled().then(|| {
        Scope(CURRENT.replace(Some(Batch {
            enter: now(),
            ..Batch::default()
        })))
    })
}
pub(crate) fn drained(
    closed: u64,
    last: u64,
    pending: usize,
    promoted: usize,
    slept: u64,
    stolen: usize,
) {
    if let Some(mut b) = CURRENT.get() {
        b.closed = closed;
        b.last = last;
        b.drained = now();
        b.pending = pending as u64;
        b.promoted = promoted as u64;
        b.slept = slept;
        b.stolen = stolen as u64;
        CURRENT.set(Some(b));
    }
}
// Do not associate a later release of held work with the current execute.
pub(crate) fn finish() {
    if enabled() {
        CURRENT.set(None);
    }
}

const CAP: usize = 4096;
#[derive(Default, Clone, Copy)]
struct Sample {
    id: u64,
    batch: Batch,
    before: u64,
    after: u64,
}
static RING: Mutex<Vec<Sample>> = Mutex::new(Vec::new());
pub(crate) fn sent(id: u64, before: u64) {
    if before == 0 {
        return;
    }
    let after = now();
    let Some(batch) = CURRENT.get().filter(|b| b.drained != 0) else {
        return;
    };
    let mut ring = RING.lock().unwrap_or_else(|e| e.into_inner());
    if ring.is_empty() {
        ring.resize(CAP, Sample::default());
    }
    ring[id as usize % CAP] = Sample {
        id,
        batch,
        before,
        after,
    };
}
fn overlap(start: u64, end: u64, lo: u64, hi: u64) -> u64 {
    end.min(hi).saturating_sub(start.max(lo))
}
fn split(s: Sample, gap: u64) -> [u64; 5] {
    let b = s.batch;
    // Conservative intersection over all possible calibration instants.
    let lo = s.after.saturating_sub(gap);
    let hi = s.before;
    let ready = b.last.clamp(b.enter, b.drained);
    [
        overlap(0, b.enter, lo, hi),
        overlap(b.enter, ready, lo, hi),
        overlap(ready, b.drained, lo, hi),
        overlap(b.drained, hi, lo, hi),
        gap.min(s.after - s.before),
    ]
}
static SUM: [AtomicU64; 17] = [const { AtomicU64::new(0) }; 17];
pub(crate) fn gap(id: u64, ticks: u64, hz: u64, valid: bool) {
    if !enabled() || ticks == 0 || hz == 0 {
        return;
    }
    let us = (u128::from(ticks) * 1_000_000 / u128::from(hz)) as u64;
    let s = RING
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .get(id as usize % CAP)
        .copied()
        .unwrap_or_default();
    if !valid || id == 0 || s.id != id {
        SUM[0].fetch_add(us, Relaxed);
        return;
    }
    let b = s.batch;
    let [pre, drain, tail, prep, error] = split(s, us);
    // Subsets of pre, never additional savings. No front means no attribution.
    if b.closed != 0 {
        let closed = b.closed.min(b.enter);
        let wait = overlap(closed, b.enter, s.after.saturating_sub(us), s.before);
        SUM[12].fetch_add(pre.saturating_sub(wait), Relaxed);
        SUM[14].fetch_add(wait, Relaxed);
    }
    for (v, n) in SUM[1..].iter().zip([
        1,
        pre,
        drain,
        tail,
        prep,
        error,
        b.pending,
        b.promoted,
        b.stolen,
        b.slept,
        b.drained - b.enter,
    ]) {
        v.fetch_add(n, Relaxed);
    }
}
pub(crate) fn made() {
    thread_local! {static LOCAL:Cell<u8>=const{Cell::new(0)};}
    let n = LOCAL.get().wrapping_add(1);
    LOCAL.set(n);
    if n == 0 {
        SUM[15].fetch_add(256, Relaxed);
    }
}
pub(crate) fn contention(start: Instant) {
    SUM[13].fetch_add(start.elapsed().as_nanos() as u64, Relaxed);
    SUM[16].fetch_add(1, Relaxed);
}
static WRITTEN: AtomicU64 = AtomicU64::new(0);
static DISTINCT: AtomicU64 = AtomicU64::new(0);
pub(crate) fn buffer_pass(marks: u64, distinct: usize) {
    WRITTEN.fetch_add(marks, Relaxed);
    DISTINCT.fetch_add(distinct as u64, Relaxed);
}
pub(crate) fn report(frames: f64) {
    if !enabled() {
        return;
    }
    let [
        unknown,
        hits,
        pre,
        drain,
        tail,
        prep,
        error,
        pending,
        promoted,
        stolen,
        slept,
        thin,
        before_last_close,
        made_ns,
        closed_to_enter,
        attempts_approx,
        contended,
    ] = SUM.each_ref().map(|v| v.swap(0, Relaxed));
    tracing::info!(
        slot_marks = WRITTEN.swap(0, Relaxed),
        slot_distinct = DISTINCT.swap(0, Relaxed),
        frames,
        unknown,
        hits,
        pre,
        drain,
        tail,
        prep,
        error,
        pending,
        promoted,
        stolen,
        slept,
        thin,
        before_last_close,
        made_ns,
        closed_to_enter,
        attempts_approx,
        contended,
        "S01 graphics gap us; counts and wait totals conditional on gaps, descriptor ns global"
    );
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s01_bounds_and_recycled_id() {
        let b = Batch {
            enter: 100,
            closed: 80,
            last: 120,
            drained: 130,
            ..Batch::default()
        };
        let s = Sample {
            id: 1,
            batch: b,
            before: 160,
            after: 163,
        };
        assert_eq!(split(s, 80), [17, 20, 10, 30, 3]);
        assert_eq!(split(s, 2), [0, 0, 0, 0, 2]);
        for last in [0, 100, 119, 130] {
            for dt in 0..=120 {
                let x = split(
                    Sample {
                        batch: Batch { last, ..b },
                        ..s
                    },
                    dt,
                );
                assert_eq!(x.iter().sum::<u64>(), dt);
            }
        }
        if enabled() {
            let _scope = begin();
            drained(0, 0, 1, 0, 0, 0);
            sent(1, now());
            sent(1 + CAP as u64, now());
            gap(1, 17, 1_000_000, true);
            assert_eq!(SUM[0].load(Relaxed), 17);
            gap(1 + CAP as u64, 23, 1_000_000, true);
            assert_eq!(SUM[1].load(Relaxed), 1);
            finish();
            assert!(CURRENT.get().is_none());
        }
    }
}
