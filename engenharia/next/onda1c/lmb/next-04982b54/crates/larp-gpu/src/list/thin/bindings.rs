//! Decode runs of copied root arguments under one back-list state lock.
//! Never batch across a draw, barrier, pipeline switch or abandonment poll.
use super::{COMPUTE_CONSTANTS, GRAPHICS_CONSTANTS, Plain, ROOT_VIEW, TABLE};
use crate::draw::State;

pub(super) fn enabled() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| {
        !cfg!(feature = "diagnostics")
            && std::env::var_os("LARP_S3_BIND_RUNS").is_some_and(|v| v == "1")
    })
}

const CC: u64 = Plain::COMPUTE_CONSTANT as u64;
const GC: u64 = Plain::GRAPHICS_CONSTANT as u64;
const CV: u64 = Plain::COMPUTE_VIEW as u64;
const GV: u64 = Plain::GRAPHICS_VIEW as u64;
#[inline]
fn size(stream: &[u64]) -> Option<usize> {
    let &header = stream.first()?;
    let n = (header >> 16) as usize;
    if n >= stream.len() {
        return None;
    }
    match header & 65535 {
        ROOT_VIEW | TABLE | CC | GC if n == 3 => Some(4),
        CV | GV if n == 2 => Some(3),
        COMPUTE_CONSTANTS | GRAPHICS_CONSTANTS
            if n >= 2
                && stream[2] <= u32::MAX as u64
                && n == 2 + (stream[2] as usize).div_ceil(2) =>
        {
            Some(1 + n)
        }
        _ => None,
    }
}

#[inline]
pub(super) fn prefix(stream: &[u64], calls: u64) -> Option<(usize, u64)> {
    // The original decoder polls *before* every 64th operation.
    let room = 63 - (calls & 63);
    if room < 2 {
        return None;
    }
    let mut end = size(stream)?;
    let mut count = 1;
    while count < room && count < 24 {
        let Some(n) = size(&stream[end..]) else { break };
        end += n;
        count += 1;
    }
    (count >= 2).then_some((end, count))
}

#[inline]
pub(super) fn apply(mut stream: &[u64], s: &mut State) {
    while let Some(&header) = stream.first() {
        let len = (header >> 16) as usize;
        let op = header & 65535;
        let (a, tail) = stream[1..].split_at(len);
        let lo = a[0] as u32;
        let hi = (a[0] >> 32) as u32;
        match op {
            ROOT_VIEW => s.set_view(lo & 1 != 0, hi, a[1], a[2]),
            TABLE => s.set_table_noted(lo & 1 != 0, hi, a[1], (lo & 2 != 0).then_some(a[2])),
            CC | GC => s.set_constants(op == CC, lo, &[a[1] as u32], a[2] as u32),
            CV | GV => s.set_view(op == CV, lo, a[1], 0),
            COMPUTE_CONSTANTS | GRAPHICS_CONSTANTS => {
                let count = a[1] as usize;
                // Defend the unsafe slice locally even if a future caller bypasses prefix.
                assert!(count <= u32::MAX as usize && count.div_ceil(2) <= a.len() - 2);
                // SAFETY: u64 storage is aligned for u32 and includes all count words.
                let values = unsafe { std::slice::from_raw_parts(a[2..].as_ptr().cast(), count) };
                s.set_constants(op == COMPUTE_CONSTANTS, lo, values, hi);
            }
            _ => unreachable!("only validated binding records"),
        }
        stream = tail;
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn push(v: &mut Vec<u64>, op: u64, a: &[u64]) {
        v.push(op | ((a.len() as u64) << 16));
        v.extend_from_slice(a)
    }
    #[test]
    fn boundaries_and_packed_arguments() {
        let mut v = vec![];
        push(&mut v, ROOT_VIEW, &[(4 << 32) | 1, 0x100000055, 200]);
        push(&mut v, GC, &[1, 77, 1]);
        push(
            &mut v,
            GRAPHICS_CONSTANTS,
            &[1 | (2 << 32), 3, 3 | (4 << 32), 5],
        );
        push(&mut v, CC, &[0, 15, 3]);
        push(&mut v, CV, &[1, 9876]);
        push(&mut v, TABLE, &[2 | (2 << 32), 412, 128]);
        let end = v.len();
        for boundary in [
            super::super::CLOSE,
            super::super::RESET,
            super::super::BARRIER,
            Plain::DRAW as u64,
            Plain::SET_PIPELINE as u64,
        ] {
            v.truncate(end);
            push(&mut v, boundary, &[0, 0, 0]);
            push(&mut v, CC, &[3, 4, 0]);
            assert_eq!(prefix(&v, 0), Some((end, 6)));
        }
        assert_eq!(prefix(&v, 61), Some((8, 2)));
        assert_eq!(prefix(&v, 62), None);
        assert_eq!(prefix(&v, 63), None);
        assert!(size(&[COMPUTE_CONSTANTS | (2 << 16), 0, 3]).is_none());
        let mut fast = State::default();
        apply(&v[..end], &mut fast);
        let mut expected = State::default();
        expected.set_view(true, 4, 0x100000055, 200);
        expected.set_constants(false, 1, &[77], 1);
        expected.set_constants(false, 1, &[3, 4, 5], 2);
        expected.set_constants(true, 0, &[15], 3);
        expected.set_view(true, 1, 9876, 0);
        expected.set_table_noted(false, 2, 412, Some(128));
        assert_eq!(fast.s3_roots(), expected.s3_roots());
    }
    #[test]
    #[ignore = "isolated CPU binding replay"]
    fn s3_binding_bench() {
        use std::{hint::black_box, sync::Mutex, time::Instant};
        for width in [1, 2, 6, 16] {
            let mut v = vec![];
            for i in 0..width {
                push(&mut v, GC, &[i % 4, 17 + i, i % 3]);
            }
            push(&mut v, Plain::DRAW as u64, &[]);
            for rep in 0..12 {
                for on in [rep % 2 == 1, rep % 2 == 0] {
                    let state = Mutex::new(State::default());
                    let start = Instant::now();
                    for _ in 0..12000 {
                        let v = black_box(&v);
                        if let Some((end, _)) = if on { prefix(v, 0) } else { None } {
                            apply(&v[..end], &mut state.lock().unwrap());
                        } else {
                            for op in v[..v.len() - 1].chunks_exact(4) {
                                state.lock().unwrap().set_constants(
                                    false,
                                    op[1] as u32,
                                    &[op[2] as u32],
                                    op[3] as u32,
                                );
                            }
                        }
                    }
                    let elapsed = start.elapsed().as_nanos();
                    println!(
                        "BIND_RUN {width} {rep} {on} {elapsed} {}",
                        blake3::hash(state.lock().unwrap().s3_roots().as_bytes())
                    );
                }
            }
        }
    }

    #[test]
    fn s3_layout_and_abandonment_boundaries() {
        for compute in [false, true] {
            for n in [0usize, 1, 2, 3, 7, 8, 9] {
                let mut v = Vec::new();
                let mut expected = State::default();
                for (handle, note) in [
                    (441, Some(820)),
                    (441, None),
                    (441, Some(824)),
                    (442, None),
                    (441, Some(856)),
                ] {
                    push(
                        &mut v,
                        TABLE,
                        &[
                            (3 << 32) | compute as u64 | ((note.is_some() as u64) << 1),
                            handle,
                            note.unwrap_or(0),
                        ],
                    );
                    expected.set_table_noted(compute, 3, handle, note);
                }
                let words: Vec<u32> = (0..n as u32).map(|i| 0x33330001 + i).collect();
                let mut args = vec![2 | (1 << 32), n as u64];
                for w in words.chunks(2) {
                    args.push(u64::from(w[0]) | (u64::from(w.get(1).copied().unwrap_or(0)) << 32));
                }
                push(
                    &mut v,
                    if compute {
                        COMPUTE_CONSTANTS
                    } else {
                        GRAPHICS_CONSTANTS
                    },
                    &args,
                );
                expected.set_constants(compute, 2, &words, 1);
                let mut got = State::default();
                apply(&v, &mut got);
                assert_eq!(got.s3_roots(), expected.s3_roots());
                for pos in 0..130 {
                    if let Some((_, steps)) = prefix(&v, pos) {
                        assert!(
                            steps >= 2
                                && steps <= 24
                                && pos / 64 == (pos + steps) / 64
                                && (pos + steps) % 64 != 0
                        );
                    } else {
                        assert!(pos % 64 >= 62);
                    }
                }
            }
        }
    }
    #[test]
    #[should_panic]
    fn malformed_payload_never_reaches_unsafe_slice() {
        apply(
            &[COMPUTE_CONSTANTS | (2 << 16), 0, 10],
            &mut State::default(),
        );
    }
}
