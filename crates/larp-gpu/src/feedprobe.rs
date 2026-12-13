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
        // The conservative interval also loses any prefix before the
        // probe clock existed. Preserve that uncertainty in the total.
        gap - hi.saturating_sub(lo),
    ]
}
// List identity and submission linkage are different dimensions. Keep both
// for misses. A zero-list layer with a valid link has its own phase totals.
#[derive(Default)]
struct Totals {
    linked: [[u64; 14]; 2],
    missing: [u64; 2],
    misses: [u64; 2],
}
impl Totals {
    fn add(&mut self, list: u64, id: u64, s: Sample, us: u64, valid: bool) {
        let i = usize::from(list != 0);
        if !valid || id == 0 || s.id != id {
            self.missing[i] += us;
            self.misses[i] += 1;
            return;
        }
        let b = s.batch;
        let [pre, drain, tail, prep, error] = split(s, us);
        // No close timestamp (or auto-close during Execute) is not evidence
        // of an interval waiting for Execute after a producer close.
        let (before, wait) = if b.closed != 0 && b.closed <= b.enter {
            let wait = overlap(b.closed, b.enter, s.after.saturating_sub(us), s.before);
            (pre.saturating_sub(wait), wait)
        } else {
            (0, 0)
        };
        for (dst, x) in self.linked[i].iter_mut().zip([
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
            before,
            wait,
            pre - before - wait,
        ]) {
            *dst += x;
        }
    }
}
static SUM: Mutex<Totals> = Mutex::new(Totals {
    linked: [[0; 14]; 2],
    missing: [0; 2],
    misses: [0; 2],
});
pub(crate) fn gap(list: u64, id: u64, ticks: u64, hz: u64, valid: bool) {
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
    SUM.lock()
        .unwrap_or_else(|e| e.into_inner())
        .add(list, id, s, us, valid);
}
static MADE: [AtomicU64; 3] = [const { AtomicU64::new(0) }; 3];
pub(crate) fn made() {
    thread_local! {static LOCAL:Cell<u8>=const{Cell::new(0)};}
    let n = LOCAL.get().wrapping_add(1);
    LOCAL.set(n);
    if n == 0 {
        MADE[0].fetch_add(256, Relaxed);
    }
}
pub(crate) fn contention(start: Instant) {
    MADE[1].fetch_add(start.elapsed().as_nanos() as u64, Relaxed);
    MADE[2].fetch_add(1, Relaxed);
}

// Only diagnostic heaps receive process-local numbers. No addresses in logs.
// Attribute changes to their drain, on either side of the present marker.
#[derive(Default)]
struct Heap {
    id: u64,
    open: [u64; 3],
    marks: u64,
    drains: u64,
    distinct_sum: u64,
    frame_sum: u64,
    seen: std::collections::HashSet<u32>,
}
impl Heap {
    fn pass(&mut self, marks: u64, slots: &[u32]) {
        self.open[0] += marks;
        self.open[1] += 1;
        self.open[2] += slots.len() as u64;
        self.seen.extend(slots);
    }
    fn frame(&mut self) {
        let [marks, drains, distinct] = std::mem::take(&mut self.open);
        self.marks += marks;
        self.drains += drains;
        self.distinct_sum += distinct;
        self.frame_sum += self.seen.len() as u64;
        self.seen.clear();
    }
}
static HEAPS: Mutex<Vec<Heap>> = Mutex::new(Vec::new());
static OMITTED: AtomicU64 = AtomicU64::new(0);
pub(crate) fn new_heap() -> u64 {
    static NEXT: AtomicU64 = AtomicU64::new(1);
    if enabled() {
        NEXT.fetch_add(1, Relaxed)
    } else {
        0
    }
}
pub(crate) fn buffer_pass(id: u64, marks: u64, slots: &[u32]) {
    let mut heaps = HEAPS.lock().unwrap_or_else(|e| e.into_inner());
    if let Some(h) = heaps.iter_mut().find(|h| h.id == id) {
        h.pass(marks, slots);
    } else if heaps.len() < 32 {
        let mut h = Heap {
            id,
            ..Default::default()
        };
        h.pass(marks, slots);
        heaps.push(h);
    } else {
        OMITTED.fetch_add(1, Relaxed);
    }
}
pub(crate) fn frame() {
    if enabled() {
        for h in HEAPS.lock().unwrap_or_else(|e| e.into_inner()).iter_mut() {
            h.frame();
        }
    }
}
pub(crate) fn report(frames: f64) {
    if !enabled() {
        return;
    }
    let t = std::mem::take(&mut *SUM.lock().unwrap_or_else(|e| e.into_inner()));
    static BLOCK: AtomicU64 = AtomicU64::new(1);
    let block = BLOCK.fetch_add(1, Relaxed);
    for (i, class) in ["zero", "named"].into_iter().enumerate() {
        let [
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
            closed_to_enter,
            unplaced,
        ] = t.linked[i];
        tracing::info!(
            block,
            class,
            frames,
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
            closed_to_enter,
            unplaced,
            missing_us = t.missing[i],
            misses = t.misses[i],
            "S01R2 gap"
        );
    }
    // A pass can arrive between frame() and report(). Carry the open frame
    // into the next block instead of counting it twice.
    let mut rows = Vec::new();
    {
        let mut heaps = HEAPS.lock().unwrap_or_else(|e| e.into_inner());
        heaps.retain_mut(|h| {
            if h.drains != 0 || h.frame_sum != 0 {
                rows.push((h.id, h.marks, h.drains, h.distinct_sum, h.frame_sum));
            }
            h.marks = 0;
            h.drains = 0;
            h.distinct_sum = 0;
            h.frame_sum = 0;
            h.open[1] != 0
        });
    }
    let [attempts_approx, made_ns, contended] = MADE.each_ref().map(|x| x.swap(0, Relaxed));
    tracing::info!(
        block,
        frames,
        attempts_approx,
        made_ns,
        contended,
        heaps = rows.len() as u64,
        omitted = OMITTED.swap(0, Relaxed),
        "S01R2 totals"
    );
    for (heap, marks, drains, distinct_sum, frame_sum) in rows {
        tracing::info!(
            block,
            heap,
            marks,
            drains,
            distinct_sum,
            frame_sum,
            "S01R2 heap"
        );
    }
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
        assert_eq!(split(s, 500), [100, 20, 10, 30, 340]);
        for last in [0, 100, 119, 130] {
            for dt in 0..=500 {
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
            gap(99, 1, 17, 1_000_000, true);
            gap(0, 1 + CAP as u64, 23, 1_000_000, true);
            gap(99, 1 + CAP as u64, 31, 1_000_000, true);
            let t = std::mem::take(&mut *SUM.lock().unwrap());
            assert_eq!(t.missing, [0, 17]);
            assert_eq!(t.linked[0][1..6].iter().sum::<u64>(), 23);
            assert_eq!(t.linked[1][1..6].iter().sum::<u64>(), 31);
            finish();
            assert!(CURRENT.get().is_none());
        }
    }
    #[test]
    fn s01_auxiliary_link_and_absence() {
        let mut t = Totals::default();
        let mut s = Sample {
            id: 9,
            batch: Batch {
                enter: 100,
                closed: 90,
                last: 120,
                drained: 130,
                ..Default::default()
            },
            before: 160,
            after: 163,
        };
        t.add(0, 9, s, 80, true);
        t.add(12, 9, s, 80, true);
        t.add(0, 9, s, 15, false);
        t.add(12, 0, Sample::default(), 19, true);
        t.add(12, 7, s, 5, true);
        assert_eq!(t.missing, [15, 24]);
        assert_eq!(t.misses, [1, 2]);
        for row in t.linked {
            assert_eq!(&row[..6], &[1, 17, 20, 10, 30, 3]);
            assert_eq!(&row[11..], &[7, 10, 0]);
        }
        for closed in [0, 102] {
            s.batch.closed = closed;
            t.add(0, 9, s, 80, true);
        }
        assert_eq!(&t.linked[0][11..], &[7, 10, 34]);
    }
    #[test]
    fn s01_heap_repeat_and_frame() {
        let mut a = Heap::default();
        a.pass(4, &[1, 2]);
        a.pass(2, &[1, 3]);
        a.pass(0, &[]);
        a.frame();
        assert_eq!(
            (a.marks, a.drains, a.distinct_sum, a.frame_sum),
            (6, 3, 4, 3)
        );
        a.pass(1, &[1]);
        assert_eq!(
            (a.marks, a.drains, a.distinct_sum, a.frame_sum),
            (6, 3, 4, 3)
        );
        a.frame();
        assert_eq!(a.frame_sum, 4);
    }
}
