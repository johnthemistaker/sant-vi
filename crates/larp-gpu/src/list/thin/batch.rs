//! A narrower alternative to hoisting the lock across the entire stream
//! (Vodka #438). Only fixed-width root bindings are batched.
use super::{ROOT_VIEW, TABLE};
use crate::draw::State;

pub(super) fn on() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_THIN_BATCH").is_some_and(|s| s == "1"))
}

#[inline]
pub(super) fn prefix(stream: &[u64], calls: u64) -> usize {
    // translate polls abandonment before each multiple of 64.
    let n = 64 - calls as usize % 64;
    stream
        .chunks_exact(4)
        .take(n)
        .take_while(|w| w[0] >> 16 == 3 && matches!(w[0] & 0xffff, TABLE | ROOT_VIEW))
        .count()
}

#[inline]
pub(super) fn apply(state: &mut State, words: &[u64]) {
    for record in words.chunks_exact(4) {
        let slot = (record[1] >> 32) as u32;
        let compute = record[1] & 1 != 0;
        if record[0] & 0xffff == TABLE {
            state.set_table_noted(
                compute,
                slot,
                record[2],
                (record[1] & 2 != 0).then_some(record[3]),
            );
        } else {
            state.set_view(compute, slot, record[2], record[3]);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::Mutex;
    fn words(n: usize) -> Vec<u64> {
        (0..n)
            .flat_map(|i| {
                let op = if i % 3 == 1 { TABLE } else { ROOT_VIEW };
                [
                    op | (3 << 16),
                    (((i % 11) as u64) << 32) | 2 | (i as u64 & 1),
                    0x100000 + (i as u64) * 32,
                    i as u64 + 1,
                ]
            })
            .collect()
    }
    fn run(state: &Mutex<State>, words: &[u64], batch: bool, limit: usize) -> usize {
        let mut locks = 0;
        for segment in words.chunks(limit * 4) {
            let mut i = 0;
            while i < segment.len() {
                let n = if batch {
                    prefix(&segment[i..], (i / 4 + 1) as u64)
                } else {
                    1
                };
                assert!(n > 0);
                let mut s = state.lock().unwrap();
                if batch {
                    apply(&mut s, &segment[i..i + n * 4]);
                } else {
                    let w = &segment[i..i + 4];
                    let slot = (w[1] >> 32) as u32;
                    if w[0] & 65535 == TABLE {
                        s.set_table_noted(w[1] & 1 != 0, slot, w[2], Some(w[3]));
                    } else {
                        s.set_view(w[1] & 1 != 0, slot, w[2], w[3]);
                    }
                }
                locks += 1;
                i += 4 * n;
            }
        }
        locks
    }
    #[test]
    fn root_order_and_boundaries() {
        let mut w = words(129);
        assert_eq!(prefix(&w, 1), 63);
        assert_eq!(prefix(&w, 63), 1);
        assert_eq!(prefix(&w, 64), 64);
        for cut in [
            super::super::RESET,
            super::super::CLOSE,
            super::super::BARRIER,
            super::super::UPLOAD,
        ] {
            w[12] = cut | (3 << 16);
            assert_eq!(prefix(&w, 1), 3);
        }
        for n in 1..134 {
            let w = words(n);
            let a = Mutex::new(State::default());
            let b = Mutex::new(State::default());
            run(&a, &w, false, 128);
            run(&b, &w, true, 128);
            assert_eq!(
                a.lock().unwrap().sant_snapshot(),
                b.lock().unwrap().sant_snapshot()
            );
        }
    }
    #[test]
    #[ignore = "standalone lock and root-write benchmark"]
    fn measure() {
        let w = words(49152);
        for limit in [1, 2, 4, 8, 64] {
            for i in 0..12 {
                let mut snapshots = Vec::new();
                for fast in if i % 2 == 0 {
                    [false, true]
                } else {
                    [true, false]
                } {
                    let state = Mutex::new(State::default());
                    run(&state, &w[..512], fast, limit);
                    let t = std::time::Instant::now();
                    let count = run(&state, &w, fast, limit);
                    let us = t.elapsed().as_micros();
                    snapshots.push(state.lock().unwrap().sant_snapshot());
                    println!(
                        "BATCH limit={limit} pair={i} fast={} locks={count} us={us}",
                        fast as u8
                    );
                }
                assert_eq!(snapshots[0], snapshots[1]);
            }
        }
    }
}
