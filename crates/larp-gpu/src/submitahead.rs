//! Opt-in `LARP_SUBMIT_AHEAD=1`: offloads the title's queue submissions and
//! subsequent queue `Signal`/`Wait` calls onto a dedicated layer thread
//! (`larp-submit-ahead`), preserving strict call order while letting the
//! title's `ExecuteCommandLists` return as soon as host-side command lists are
//! detached.
//!
//! Ported from LarpCity PR #5706 (`LARP_SUBMIT_AHEAD`, GPL-3.0-or-later) and
//! adapted to VODKA's queue (`VecDeque<Held>`, `WAITING_LEN` mirror,
//! `Releaser::Queue` pass accounting).
//!
//! What runs where:
//! - On the title's thread, at `ExecuteCommandLists`: what touches the title's
//!   lists (`crate::list::detach`, `detach_parts` from the first list cut at a
//!   memory-value wait, and frame-generation's note of an upscaler dispatch).
//!   The title may reset its lists immediately once the call returns: the
//!   detached host sides (`crate::list::Detached`: its `HostList`, upload
//!   memory and draw state) are owned by the queued call, exactly as with a
//!   submission a waiting queue holds (`Held::Run`, "the title may reset the
//!   list meanwhile").
//! - On `larp-submit-ahead`, in the order of the title's calls across all
//!   queues: submission preparation and host `ExecuteCommandLists`
//!   (`crate::queue::Ahead::run`), plus any queue `Signal` or `Wait` made while
//!   queued calls are still pending.
//!
//! Drain points ([`drain`]) where the title thread waits until every call
//! queued so far has executed: `PresentX`, final queue `Release`, blocking
//! `SetEventOnCompletion` with no event handle, and a null-queue
//! `ExecuteCommandLists`. (Upstream also drains on queue `Suspend`; this tree
//! has no queue suspend method, so there is no such drain point here.)
//! Fences still signal when their flights land after the worker submits them,
//! so title fence waits remain ordered.
//!
//! Lease lifetimes are thread-independent: [`keep_small`](crate::host)'s
//! `(lease, list)` holds and `Deferred::copies_held` travel with the
//! detached lists and are kept until the flight the worker's `execute_late`
//! starts lands, whichever thread started it. `cardzones::frame()` runs on
//! the title's present after the present drain, so no detached list can race
//! it.
//!
//! Disabled automatically when `LARP_GPU_TIMING` is enabled (no late flights).
//! Logs a periodic summary line alongside the frame line ([`line`]).

use std::cell::Cell;
use std::collections::VecDeque;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::{Condvar, Mutex, OnceLock};
use std::time::Instant;

/// Maximum queued calls before the title thread waits for room (counted).
const MOST_QUEUED: usize = 64;

/// Whether an opt-in switch value enables the feature (`1`, `on`, `true`).
fn opted_value(v: &str) -> bool {
    let v = v.trim();
    v == "1" || v.eq_ignore_ascii_case("on") || v.eq_ignore_ascii_case("true")
}

/// Whether `LARP_SUBMIT_AHEAD=1` is active (opt-in, default off).
pub(crate) fn on() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        if !std::env::var("LARP_SUBMIT_AHEAD").is_ok_and(|v| opted_value(&v)) {
            return false;
        }
        if !crate::host::late() {
            tracing::warn!("submit ahead (LARP_SUBMIT_AHEAD): requires late submission, and LARP_GPU_TIMING is set; off");
            return false;
        }
        tracing::info!(
            "submit ahead (LARP_SUBMIT_AHEAD=1): title queue calls run in order on larp-submit-ahead; \
             ExecuteCommandLists returns once host lists are detached"
        );
        true
    })
}

/// A call queued for `larp-submit-ahead`.
enum Work {
    /// A detached title submission.
    Lists(crate::queue::Ahead),
    /// A queue `Signal` or `Wait`.
    Call(Box<dyn FnOnce() + Send>),
}

/// Pending calls in FIFO order, plus monotonic pushed/done counters.
struct Line {
    queue: VecDeque<(Work, Instant, crate::timeline::Context)>,
    pushed: u64,
    done: u64,
}

static LINE: Mutex<Line> = Mutex::new(Line {
    queue: VecDeque::new(),
    pushed: 0,
    done: 0,
});
/// Signalled when work is pushed to [`LINE`].
static GIVEN: Condvar = Condvar::new();
/// Signalled when the worker completes work (wakes drains and full-queue waiters).
static RAN: Condvar = Condvar::new();

thread_local! {
    /// True on the `larp-submit-ahead` worker thread.
    static WORKER: Cell<bool> = const { Cell::new(false) };
}

fn lock() -> std::sync::MutexGuard<'static, Line> {
    LINE.lock().unwrap_or_else(|e| e.into_inner())
}

/// Queue controls use the same admission lock as detached calls.
pub(crate) fn enqueue_fence() -> bool {
    // A busy() snapshot is not a queue lock: even an idle worker may
    // receive an Execute concurrently. Linearize through the same FIFO.
    on() && !WORKER.get()
}

/// Reason the title thread drained the worker ([`drain`]).
#[derive(Clone, Copy)]
pub(crate) enum Drain {
    Present = 0,
    Fence = 1,
    Release = 2,
    Other = 3,
}

// Per-interval telemetry counters.
const CALLS: usize = 0;
const LISTS: usize = 1;
const OTHER: usize = 2;
const TAKE_US: usize = 3;
const RUN_US: usize = 4;
const DELAY_US: usize = 5;
const DELAY_MOST_US: usize = 6;
const QUEUED_MOST: usize = 7;
const FULL: usize = 8;
const FULL_US: usize = 9;
const RUNS: usize = 10;
/// Drains that waited, and their microseconds, by [`Drain`] (2 slots each).
const DRAINS: usize = 11;
/// Runs begun more than [`LATE_US`] after enqueue.
const LATE: usize = DRAINS + 8;
const N: usize = LATE + 1;

/// Threshold (8 ms, half a 60 FPS frame) past which a queued run is counted late ([`LATE`]).
const LATE_US: u64 = 8_000;

static STATS: [AtomicU64; N] = [const { AtomicU64::new(0) }; N];

fn add(i: usize, n: u64) {
    STATS[i].fetch_add(n, Relaxed);
}

/// Spawns `larp-submit-ahead` once; returns false if spawning failed (calls run inline).
fn started() -> bool {
    static STARTED: OnceLock<bool> = OnceLock::new();
    *STARTED.get_or_init(|| match std::thread::Builder::new().name("larp-submit-ahead".into()).spawn(worker) {
        Ok(_) => true,
        Err(e) => {
            tracing::warn!(error = %e, "submit ahead (LARP_SUBMIT_AHEAD): failed to spawn worker thread; running inline");
            false
        }
    })
}

/// Enqueues `work` in FIFO order behind previously queued calls.
fn push(work: Work) {
    if WORKER.get() || !started() {
        run(work);
        return;
    }
    let mut line = lock();
    if line.queue.len() >= MOST_QUEUED {
        let _full = crate::submitzones::detail_span("fifo_backpressure", line.queue.len() as u64, 0);
        let began = Instant::now();
        while line.queue.len() >= MOST_QUEUED {
            line = RAN.wait(line).unwrap_or_else(|e| e.into_inner());
        }
        add(FULL, 1);
        add(FULL_US, began.elapsed().as_micros() as u64);
    }
    line.queue
        .push_back((work, Instant::now(), crate::timeline::context()));
    line.pushed += 1;
    STATS[QUEUED_MOST].fetch_max(line.queue.len() as u64, Relaxed);
    drop(line);
    GIVEN.notify_one();
}

/// Enqueues a detached title submission (taken starting at `began`).
pub(crate) fn push_lists(ahead: crate::queue::Ahead, began: Instant) {
    add(CALLS, 1);
    add(LISTS, ahead.lists() as u64);
    push(Work::Lists(ahead));
    add(TAKE_US, began.elapsed().as_micros() as u64);
}

/// Enqueues a queue `Signal` or `Wait` using the list FIFO.
pub(crate) fn push_call(call: impl FnOnce() + Send + 'static) {
    add(OTHER, 1);
    push(Work::Call(Box::new(call)));
}

/// Waits until every call enqueued before this point has run.
/// No-op on the worker thread itself or when the switch is off.
pub(crate) fn drain(why: Drain) {
    if !on() || WORKER.get() {
        return;
    }
    let _wait = crate::timeline::span("fifo_wait", why as u64, 0);
    wait_all(why);
}

fn wait_all(why: Drain) {
    let began = Instant::now();
    let mut line = lock();
    let target = line.pushed;
    if line.done >= target {
        return;
    }
    while line.done < target {
        line = RAN.wait(line).unwrap_or_else(|e| e.into_inner());
    }
    drop(line);
    add(DRAINS + 2 * why as usize, 1);
    add(
        DRAINS + 2 * why as usize + 1,
        began.elapsed().as_micros() as u64,
    );
}

fn run(work: Work) {
    match work {
        Work::Lists(ahead) => ahead.run(),
        Work::Call(call) => call(),
    }
}

/// Worker loop for `larp-submit-ahead`: executes queued calls in strict FIFO order.
fn worker() {
    WORKER.set(true);
    crate::host::frame_thread();
    // Match the title's submit thread priority so queued submissions are not delayed behind bulk workers.
    // SAFETY: GetCurrentThread returns a valid pseudo-handle for this thread.
    unsafe {
        use windows::Win32::System::Threading::*;
        let _ = SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_HIGHEST);
    }
    loop {
        let (work, at, origin) = {
            let mut line = lock();
            while line.queue.is_empty() {
                line = GIVEN.wait(line).unwrap_or_else(|e| e.into_inner());
            }
            let Some(job) = line.queue.pop_front() else {
                continue;
            };
            job
        };
        let delay = at.elapsed().as_micros() as u64;
        let _origin = crate::timeline::install(origin);
        crate::timeline::event("fifo_delay", 0, [delay, 0, 0, 0, 0, 0]);
        add(RUNS, 1);
        add(DELAY_US, delay);
        STATS[DELAY_MOST_US].fetch_max(delay, Relaxed);
        if delay > LATE_US {
            add(LATE, 1);
        }
        let began = Instant::now();
        let active = crate::submitzones::detail_span("fifo_active", delay, 0);
        if std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| run(work))).is_err() {
            // Mirror the title-thread FFI boundary where unwinding is impossible.
            tracing::error!(
                "submit ahead (LARP_SUBMIT_AHEAD): a queued title call panicked on larp-submit-ahead; aborting"
            );
            std::process::abort();
        }
        drop(active);
        add(RUN_US, began.elapsed().as_micros() as u64);
        {
            let mut line = lock();
            line.done += 1;
        }
        RAN.notify_all();
    }
}

/// Logs per-frame `LARP_SUBMIT_AHEAD` telemetry alongside the periodic frame line.
pub(crate) fn line(frames: f64) {
    if !on() || frames <= 0.0 {
        return;
    }
    let s: [u64; N] = std::array::from_fn(|i| STATS[i].swap(0, Relaxed));
    let per = |v: u64| v as f64 / frames;
    let ms = |us: u64| us as f64 / 1e3 / frames;
    let runs = s[RUNS].max(1);
    let drain = |d: Drain| {
        (
            per(s[DRAINS + 2 * d as usize]),
            ms(s[DRAINS + 2 * d as usize + 1]),
        )
    };
    let (present, fence, release, other) = (
        drain(Drain::Present),
        drain(Drain::Fence),
        drain(Drain::Release),
        drain(Drain::Other),
    );
    tracing::info!(
        "submit ahead (LARP_SUBMIT_AHEAD), a frame over {frames:.0} frames: {:.1} title submissions ({:.1} lists) \
         and {:.1} signals and waits behind them; on the title's threads {:.3} ms taking the lists, {:.3} ms waiting \
         at present ({:.1}), {:.3} at a fence ({:.1}), {:.3} at queue release ({:.1}), {:.3} elsewhere ({:.1}), \
         {:.3} for room in a full line ({:.1}); on larp-submit-ahead {:.3} ms running them, begun {:.3} ms after \
         enqueue on average and {:.3} at most, {} runs over 8 ms late; at most {} calls waiting",
        per(s[CALLS]),
        per(s[LISTS]),
        per(s[OTHER]),
        ms(s[TAKE_US]),
        present.1,
        present.0,
        fence.1,
        fence.0,
        release.1,
        release.0,
        other.1,
        other.0,
        ms(s[FULL_US]),
        per(s[FULL]),
        ms(s[RUN_US]),
        s[DELAY_US] as f64 / 1e3 / runs as f64,
        s[DELAY_MOST_US] as f64 / 1e3,
        s[LATE],
        s[QUEUED_MOST],
    );
}

#[cfg(test)]
mod tests {
    use super::{Drain, Work, opted_value, push, wait_all};
    use std::sync::{Arc, Mutex};

    #[test]
    fn opt_in_parsing_accepts_expected_values() {
        assert!(opted_value("1"));
        assert!(opted_value(" 1 "));
        assert!(opted_value("on"));
        assert!(opted_value("ON"));
        assert!(opted_value("true"));
        assert!(!opted_value("0"));
        assert!(!opted_value("off"));
        assert!(!opted_value("false"));
        assert!(!opted_value(""));
        assert!(!opted_value("2"));
    }

    #[test]
    #[ignore = "release FIFO A/B, CPU closures only"]
    fn fase25_fifo_completion_ab() {
        use std::hint::black_box;
        use std::time::Instant;

        // Warm the same persistent worker as production before opening a pair.
        push(Work::Call(Box::new(|| {})));
        wait_all(Drain::Other);
        for (case, count) in [("short", 5), ("wide", 32), ("bursty", 196)] {
            let mut reference = None;
            for rep in 0..12 {
                for fifo in [rep % 2 != 0, rep % 2 == 0] {
                    let seen = Arc::new(Mutex::new(Vec::with_capacity(count)));
                    let begin = Instant::now();
                    let mut calls = Vec::with_capacity(count);
                    for id in 0..count {
                        let at = Instant::now();
                        let seen = seen.clone();
                        let action = move || {
                            let started = at.elapsed().as_nanos();
                            let units = if id % 19 == 0 && count > 5 { 16_384 } else { 256 };
                            let mut hash = id as u64;
                            for _ in 0..units {
                                hash = black_box(hash).rotate_left(3).wrapping_mul(7).wrapping_add(17);
                            }
                            let finished = at.elapsed().as_nanos();
                            seen.lock().unwrap().push((id, started, finished, hash));
                        };
                        if fifo {
                            push(Work::Call(Box::new(action)));
                        } else {
                            action();
                        }
                        calls.push(at.elapsed().as_nanos());
                    }
                    let returns_ns = begin.elapsed().as_nanos();
                    let drain = Instant::now();
                    if fifo {
                        wait_all(Drain::Present);
                    }
                    let drain_ns = drain.elapsed().as_nanos();
                    let complete_ns = begin.elapsed().as_nanos();
                    let seen = seen.lock().unwrap();
                    assert!(seen.iter().map(|r| r.0).eq(0..count));
                    let hash = seen.iter().fold(0u64, |acc, r| acc.wrapping_mul(31).wrapping_add(r.3));
                    assert_eq!(hash, *reference.get_or_insert(hash));
                    let p95 = |mut samples: Vec<u128>| {
                        samples.sort_unstable();
                        samples[(samples.len() * 95).div_ceil(100) - 1]
                    };
                    let start_p95_ns = p95(seen.iter().map(|r| r.1).collect());
                    let finish_p95_ns = p95(seen.iter().map(|r| r.2).collect());
                    let return_p95_ns = p95(calls);
                    println!(r#"{{"suite":"fifo","case":"{case}","rep":{rep},"fifo":{fifo},"calls":{count},"returns_ns":{returns_ns},"complete_ns":{complete_ns},"drain_ns":{drain_ns},"return_p95_ns":{return_p95_ns},"start_p95_ns":{start_p95_ns},"finish_p95_ns":{finish_p95_ns},"hash":{hash}}}"#);
                }
            }
        }
    }

    /// Calls run in strict FIFO order even past a full line, and `wait_all` waits for completion.
    #[test]
    fn calls_run_in_order_and_a_drain_waits_for_them() {
        let seen = Arc::new(Mutex::new(Vec::new()));
        for i in 0..200u32 {
            let seen = Arc::clone(&seen);
            push(Work::Call(Box::new(move || {
                if i % 50 == 0 {
                    std::thread::sleep(std::time::Duration::from_millis(2));
                }
                seen.lock().unwrap().push(i);
            })));
        }
        wait_all(Drain::Other);
        assert_eq!(*seen.lock().unwrap(), (0..200).collect::<Vec<_>>());
    }
}

#[cfg(test)]
#[test]
#[ignore = "standalone direct queue, immutable 128-list batch"]
fn ordered_gpu_queue() {
    use crate::rt::gpu_test::{Device, resource};
    use windows::Win32::Graphics::Direct3D12::*;
    use windows::core::Interface;
    let dev = Device::new();
    let count = 128u64;
    let up = resource(
        &dev.d,
        4 * count,
        D3D12_HEAP_TYPE_UPLOAD,
        D3D12_RESOURCE_STATE_GENERIC_READ,
    );
    let read = resource(
        &dev.d,
        4 * (count + 1),
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let mut held = Vec::new();
    // SAFETY: this test holds all resources and allocators through the last
    // signal. A distinct output word proves each copy, plus one shared word
    // for the order. Consecutive lists use separate ExecuteCommandLists calls.
    unsafe {
        let mut ptr = std::ptr::null_mut();
        up.Map(0, None, Some(&mut ptr)).unwrap();
        for i in 0..count {
            ptr.cast::<u32>().add(i as usize).write(i as u32 + 7);
        }
        up.Unmap(0, None);
        for i in 0..count {
            let a: ID3D12CommandAllocator = dev
                .d
                .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
                .unwrap();
            let l: ID3D12GraphicsCommandList = dev
                .d
                .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &a, None)
                .unwrap();
            l.CopyBufferRegion(&read, 4 * i, &up, 4 * i, 4);
            l.CopyBufferRegion(&read, 4 * count, &up, 4 * i, 4);
            l.Close().unwrap();
            held.push((a, l));
        }
        let start = Instant::now();
        for (i, (_, list)) in held.iter().enumerate() {
            let q = dev.q.clone();
            let command: ID3D12CommandList = list.cast().unwrap();
            let fence = dev.fence.clone();
            let execute = move || {
                q.ExecuteCommandLists(&[Some(command)]);
                q.Signal(&fence, i as u64 + 1).unwrap();
            };
            if on() { push_call(execute) } else { execute() }
        }
        let returned = start.elapsed().as_micros();
        drain(Drain::Present);
        let drained = start.elapsed().as_micros();
        while dev.fence.GetCompletedValue() < count {
            assert!(start.elapsed().as_secs() < 15);
            std::thread::yield_now();
        }
        assert_eq!(dev.fence.GetCompletedValue(), count);
        let completed = start.elapsed().as_micros();
        read.Map(0, None, Some(&mut ptr)).unwrap();
        let result = std::slice::from_raw_parts(ptr.cast::<u32>(), count as usize + 1);
        for i in 0..count {
            assert_eq!(result[i as usize], i as u32 + 7);
        }
        assert_eq!(result[count as usize], count as u32 + 6);
        read.Unmap(0, Some(&D3D12_RANGE::default()));
        println!(
            "FIFO on={} returned_us={returned} drained_us={drained} completed_us={completed} words={}",
            on() as u8,
            count + 1
        );
    }
}
