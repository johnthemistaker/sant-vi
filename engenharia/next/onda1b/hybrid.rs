use std::sync::atomic::{AtomicU64,Ordering};
static DRAWN: AtomicU64=AtomicU64::new(0);
static DISPATCHED: AtomicU64=AtomicU64::new(0);
static DROPPED: AtomicU64=AtomicU64::new(0);
/// Cache-line-padded per-thread counter shards so concurrent `larp-list-*`
/// worker threads never ping-pong a shared cache line on every draw/dispatch.
const DRAW_COUNTER_SHARDS: usize = 16;

#[repr(align(128))]
struct DrawCounterShard {
    drawn: AtomicU64,
    dispatched: AtomicU64,
}

static DRAW_COUNTERS: [DrawCounterShard; DRAW_COUNTER_SHARDS] = [const {
    DrawCounterShard { drawn: AtomicU64::new(0), dispatched: AtomicU64::new(0) }
}; DRAW_COUNTER_SHARDS];

#[inline]
fn my_counter_shard() -> &'static DrawCounterShard {
    static NEXT: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
    thread_local! {
        static IDX: std::cell::Cell<usize> = const { std::cell::Cell::new(usize::MAX) };
    }
    let idx = IDX.with(|c| {
        let mut v = c.get();
        if v == usize::MAX {
            v = NEXT.fetch_add(1, Ordering::Relaxed) & (DRAW_COUNTER_SHARDS - 1);
            c.set(v);
        }
        v
    });
    &DRAW_COUNTERS[idx]
}

#[inline]
fn inc_drawn() {
    my_counter_shard().drawn.fetch_add(1, Ordering::Relaxed);
}

#[inline]
fn inc_dispatched() {
    my_counter_shard().dispatched.fetch_add(1, Ordering::Relaxed);
}

/// Draws run on the host so far.
pub(crate) fn drawn() -> u64 {
    DRAW_COUNTERS.iter().map(|s| s.drawn.load(Ordering::Relaxed)).sum()
}

/// One list's draws, dispatches and drops since its last close, added into
/// the totals ([`drawn`], [`dispatched`], [`take_dropped`]) when it closes.
/// Totals bumped on every draw would be one cache line that every recording
/// thread pulls back and forth; a list's own counts sit on a line of their
/// own that only its recording thread writes.
///
/// A D3D12 list is not free-threaded: one thread records it at a time, and
/// whatever hands it to another thread orders the two. So a bump is a load
/// and a store, not a locked add: no two bumps of one list overlap.
///
/// What a reader of the totals sees: a list's counts at its first reading
/// after the list's close, none before. A list is closed before it is
/// submitted, so at a present the totals hold every list submitted for that
/// frame. A reader on a timer (the frame line, the profiler's plots) can
/// read while a list is still being recorded and then counts it one reading
/// later. No count is lost or counted twice: sums over readings are exact.
#[repr(align(64))]
pub(crate) struct ListDrawCounts {
    drawn: AtomicU64,
    dispatched: AtomicU64,
    dropped: AtomicU64,
}

impl ListDrawCounts {
    pub(crate) const fn new() -> Self {
        Self { drawn: AtomicU64::new(0), dispatched: AtomicU64::new(0), dropped: AtomicU64::new(0) }
    }

    /// Bumps a counter only the list's recording thread writes.
    #[inline]
    fn bump(counter: &AtomicU64) {
        counter.store(counter.load(Ordering::Relaxed) + 1, Ordering::Relaxed);
    }

    /// A draw (or mesh dispatch) run on the host.
    #[inline]
    pub(crate) fn drew(&self) {
        Self::bump(&self.drawn);
    }

    /// A dispatch run on the host.
    #[inline]
    pub(crate) fn dispatched(&self) {
        Self::bump(&self.dispatched);
    }

    /// A draw, mesh dispatch or dispatch recorded but not run on the host.
    #[inline]
    pub(crate) fn dropped(&self) {
        Self::bump(&self.dropped);
    }

    /// The counts since the last take (drawn, dispatched, dropped), zeroed.
    fn take(&self) -> [u64; 3] {
        [&self.drawn, &self.dispatched, &self.dropped].map(|c| { let v = c.load(Ordering::Relaxed); if v != 0 { c.store(0, Ordering::Relaxed); } v })
    }

    /// Adds the counts into `totals` (drawn, dispatched, dropped) and zeroes them.
    fn flush_into(&self, totals: [&AtomicU64; 3]) {
        for (total, n) in totals.into_iter().zip(self.take()) {
            if n != 0 {
                total.fetch_add(n, Ordering::Relaxed);
            }
        }
    }

    /// Adds the counts into the totals and zeroes them: at the list's close,
    /// on the thread that closes it, and when the list is dropped.
    pub(crate) fn flush(&self) {
        let shard=my_counter_shard(); self.flush_into([&shard.drawn, &shard.dispatched, &DROPPED]);
    }
}

impl Drop for ListDrawCounts {
    /// A list dropped with counts not yet flushed (never closed since its
    /// last draws) still has them in the totals.
    fn drop(&mut self) {
        self.flush();
    }
}

#[cfg(test)]
mod list_draw_counts_tests {
    use std::sync::atomic::{AtomicU64, Ordering};

    use super::ListDrawCounts;

    fn totals() -> [AtomicU64; 3] {
        [const { AtomicU64::new(0) }; 3]
    }

    fn read(t: &[AtomicU64; 3]) -> [u64; 3] {
        t.each_ref().map(|c| c.load(Ordering::Relaxed))
    }

    #[test]
    fn list_draws_reach_the_total_at_close() {
        let t = totals();
        let list = ListDrawCounts::new();
        for _ in 0..5 {
            list.drew();
        }
        for _ in 0..3 {
            list.dispatched();
        }
        list.dropped();
        list.dropped();
        // Nothing reaches the totals before the close.
        assert_eq!(read(&t), [0, 0, 0]);
        list.flush_into(t.each_ref());
        assert_eq!(read(&t), [5, 3, 2], "drawn, dispatched, dropped after the first close");
        // A second close with nothing new adds nothing; a reused list adds
        // only what it recorded since.
        list.flush_into(t.each_ref());
        assert_eq!(read(&t), [5, 3, 2], "a close with no new draws adds nothing");
        list.drew();
        list.flush_into(t.each_ref());
        assert_eq!(read(&t), [6, 3, 2], "only the draws since the last close are added");
    }

    #[test]
    fn lists_closed_on_many_threads_sum_to_every_draw() {
        const THREADS: u64 = 8;
        const DRAWS: u64 = 10_000;
        let t = totals();
        std::thread::scope(|s| {
            for _ in 0..THREADS {
                s.spawn(|| {
                    let list = ListDrawCounts::new();
                    for i in 0..DRAWS {
                        list.drew();
                        if i % 10 == 0 {
                            list.dropped();
                        }
                    }
                    list.flush_into(t.each_ref());
                });
            }
        });
        assert_eq!(read(&t), [THREADS * DRAWS, 0, THREADS * DRAWS / 10]);
    }

}

fn main(){
 for n in [8u64,32,128,512] {
 let mut times=[Vec::new(),Vec::new()];
 for rep in 0..10 {
 let new=rep%2==1;
 let pre=drawn()+DRAWN.load(Ordering::Relaxed);
 let now=std::time::Instant::now();
 std::thread::scope(|s|{for _ in 0..8 {s.spawn(|| {
 let list=ListDrawCounts::new();
 for _ in 0..(1048576/n) {
 if new {for _ in 0..n {std::hint::black_box(&list).drew();}list.flush();}
 else {for _ in 0..n {inc_drawn();}}
 }
 });}});
 times[new as usize].push(now.elapsed().as_micros());
 assert_eq!(drawn()+DRAWN.load(Ordering::Relaxed)-pre,8388608);
 }
 for t in &mut times{t.sort();}
 println!("draws/list={n} 16 shards vs per-list, us for 8x1048576: {times:?}");
 }
}

