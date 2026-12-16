//! CPU-only regression. Run in an isolated process (global queue and worker).
use super::*;
use std::ptr::null;
use std::sync::{Barrier, Mutex};

pub(super) static POP: Mutex<Vec<u64>> = Mutex::new(Vec::new());

static WATCH: std::sync::atomic::AtomicUsize = std::sync::atomic::AtomicUsize::new(0);
pub(super) fn observe(q: usize, value: u64) {
    if WATCH.load(Ordering::Acquire) == q {
        lock(&POP).push(value);
    }
}

fn make_fence() -> This {
    let mut f = null();
    assert_eq!(crate::fence::create(null(), 0, 0, &crate::fence::FENCE_IIDS[0], &mut f), S_OK);
    f
}
fn refs(f: This) -> u32 {
    object::add_ref(f);
    object::release(f)
}
fn check_count(n: usize) {
    let w = lock(&WAITING);
    assert_eq!(w.len(), n);
    assert_eq!(WAITING_LEN.load(Ordering::Acquire), n);
}

#[test]
#[ignore = "isolated process, set LARP_SUBMIT_AHEAD=0 or 1"]
fn s03a_progress() {
    let ahead = std::env::var("LARP_SUBMIT_AHEAD").as_deref() == Ok("1");
    assert_eq!(crate::submitahead::on(), ahead);
    let mut q = null();
    let desc = QueueDesc { kind: 0, priority: 0, flags: 0, nodes: 1 };
    assert_eq!(create(null(), &desc, &QUEUE_IIDS[0], &mut q), S_OK);
    WATCH.store(q as usize, Ordering::Release);
    let input = make_fence();
    let output = make_fence();
    check_count(0);
    assert_eq!(wait(q, input, 0), S_OK);
    check_count(0);
    assert_eq!(refs(input), 1);
    // Hold the real ahead worker at the front of the FIFO so both Wait
    // and Signal take their asynchronous routes deterministically.
    let gate = std::sync::Arc::new(Barrier::new(2));
    if ahead {
        let other = gate.clone();
        crate::submitahead::push_call(move || { other.wait(); });
    }
    assert_eq!(wait(q, input, 7), S_OK);
    for v in 1..=2 {
        if ahead {
            let mut a = Ahead::take(q, &[]);
            a.head.push((vec![], vec![]));
            crate::submitahead::push_lists(a, std::time::Instant::now());
        } else {
            hold_parts(q, vec![(vec![], vec![], vec![])]);
            release_held(false, Releaser::Queue);
        }
        assert_eq!(signal(q, output, v), S_OK);
    }
    if ahead {
        gate.wait();
        crate::submitahead::drain(crate::submitahead::Drain::Fence);
    }
    assert_eq!(lock(&queue(q).held).len(), 5);
    assert_eq!((refs(input), refs(output)), (2, 3));
    assert_eq!(crate::fence::signal(input, 6), S_OK);
    assert_eq!(crate::fence::value(output), 0);
    assert!(lock(&POP).is_empty());
    let mirror = WAITING_LEN.load(Ordering::Acquire);
    assert_eq!(lock(&WAITING).as_slice(), &[q as usize]);
    // Simultaneous helper passes and an external fence signal. No Present.
    let addr = input as usize;
    let start = Barrier::new(4);
    std::thread::scope(|s| {
        s.spawn(|| { start.wait(); crate::fence::signal(addr as This, 7); });
        for _ in 0..2 {
            s.spawn(|| { start.wait(); release_held(false, Releaser::Helper); });
        }
        start.wait();
    });
    eprintln!("ahead={ahead} registered=1 mirror={mirror} output={} held={}",
        crate::fence::value(output), lock(&queue(q).held).len());
    assert_eq!(crate::fence::value(output), 2);
    assert_eq!(mirror, 1);
    release_held(false, Releaser::Queue);
    assert_eq!(*lock(&POP), [0, 1, 0, 2]);
    assert!(lock(&queue(q).held).is_empty());
    check_count(0);
    assert_eq!((refs(input), refs(output)), (1, 1));
    // Destroy the only queue with an unsatisfied wait and a retained signal.
    wait_now(q, input, 8);
    signal_now(q, output, 3);
    check_count(1);
    assert_eq!(release(q), 0);
    check_count(0);
    assert_eq!(crate::fence::value(output), 2);
    assert_eq!((refs(input), refs(output)), (1, 1));
    assert_eq!(crate::fence::release(input), 0);
    assert_eq!(crate::fence::release(output), 0);
}
