//! Same partition as the fixed-point search, inspired by Vodka #435.
//! A large interval is consumed only once. Beyond its first hit, a single
//! high-water mark suffices: small components are disjoint in address order.
use super::ShardedSmallWrite;
pub(super) fn use_sweep(writes: usize, large: usize) -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    writes >= 32
        && large >= 8
        && writes.saturating_mul(large) >= 1024
        && *ON.get_or_init(|| std::env::var_os("LARP_FEED_SWEEP").is_some_and(|v| v == "1"))
}

pub(super) fn sweep_conflicts(
    writes: &mut Vec<ShardedSmallWrite>,
    overlaps: &mut Vec<ShardedSmallWrite>,
    seqs: &mut Vec<u64>,
    ranges: &mut [(u64, u64, u64)],
) {
    overlaps.clear();
    seqs.clear();
    if ranges.is_empty() || writes.is_empty() {
        return;
    }
    writes.sort_unstable_by_key(|w| (w.at, w.seq));
    ranges.sort_unstable();
    let (mut i, mut j, mut clean, mut reach) = (0, 0, 0, 0);
    while i < writes.len() {
        let first = i;
        let start = writes[i].at;
        let mut end = start + u64::from(writes[i].len);
        i += 1;
        while i < writes.len() && writes[i].at < end {
            end = end.max(writes[i].at + u64::from(writes[i].len));
            i += 1;
        }
        while j < ranges.len() && ranges[j].0 < end {
            let (_, hi, seq) = ranges[j];
            j += 1;
            if hi > start {
                seqs.push(seq);
                reach = reach.max(hi);
            }
        }
        if reach > start {
            overlaps.extend_from_slice(&writes[first..i]);
        } else {
            if first != clean {
                writes.copy_within(first..i, clean);
            }
            clean += i - first;
        }
    }
    writes.truncate(clean);
    seqs.sort_unstable();
    seqs.dedup();
}

#[cfg(test)]
mod test {
    use super::*;
    use crate::heapfeed::partition_overlapping_small_writes;
    fn fixture(
        n: usize,
        q: usize,
        seed: u64,
        spread: u64,
    ) -> (Vec<ShardedSmallWrite>, Vec<(u64, u64, u64)>) {
        let mut x = seed + 7;
        let mut next = || {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1);
            x >> 16
        };
        let addr = if seed % 2 == 0 { 0 } else { 1 << 34 };
        let small = (0..n)
            .map(|i| ShardedSmallWrite {
                at: addr + next() % spread,
                seq: 2 * i as u64,
                len: 1 + (next() % 128) as u16,
                scratch_off: i as u32,
                shard: (i % 8) as u8,
            })
            .collect();
        let big = (0..q)
            .map(|i| {
                let at = addr + next() % spread;
                (at, at + 1 + next() % 2048, 2 * i as u64 + 1)
            })
            .collect();
        (small, big)
    }
    fn verify(w: &[ShardedSmallWrite], q: &[(u64, u64, u64)]) {
        let mut a = w.to_vec();
        let mut b = w.to_vec();
        let mut ra = Vec::new();
        let mut rb = Vec::new();
        let mut sa = Vec::new();
        let mut sb = Vec::new();
        partition_overlapping_small_writes(
            q.iter().copied(),
            &mut a,
            0,
            u64::MAX,
            &mut ra,
            &mut sa,
        );
        sweep_conflicts(&mut b, &mut rb, &mut sb, &mut q.to_vec());
        for v in [&mut a, &mut b, &mut ra, &mut rb] {
            v.sort_unstable_by_key(|w| w.seq)
        }
        assert_eq!(a, b);
        assert_eq!(ra, rb);
        assert_eq!(sa, sb)
    }
    #[test]
    fn equal_partitions() {
        for i in 0..3000 {
            let (w, q) = fixture(i % 97, i % 63, i as u64, 1 + ((i * 31) % 32768) as u64);
            verify(&w, &q);
        }
        let (mut chain, _) = fixture(512, 0, 31, 17);
        for (i, w) in chain.iter_mut().enumerate() {
            w.at = (511 - i as u64) * 4;
            w.len = 5;
        }
        verify(&chain, &[(0, 1, 3), (2049, 2050, 8)]);
        verify(&chain, &[(2049, 2050, 3)]);
    }
    #[test]
    #[ignore = "isolated CPU benchmark"]
    fn measure() {
        use std::{hint::black_box, time::Instant};
        for (n, q, span) in [
            (64, 16, 64000),
            (768, 128, 800000),
            (768, 256, 40000),
            (4096, 512, 4000000),
            (512, 128, 90000000),
        ] {
            for k in 0..12 {
                let (w, large) = fixture(n, q, 1200 + k, span);
                verify(&w, &large);
                for fast in if k % 2 == 0 {
                    [false, true]
                } else {
                    [true, false]
                } {
                    let mut input = w.clone();
                    let mut ranges = large.clone();
                    let mut out = Vec::new();
                    let mut seq = Vec::new();
                    let t = Instant::now();
                    for _ in 0..60 {
                        input.clone_from(&w);
                        if fast {
                            ranges.clone_from(&large);
                            sweep_conflicts(&mut input, &mut out, &mut seq, &mut ranges);
                        } else {
                            partition_overlapping_small_writes(
                                large.iter().copied(),
                                &mut input,
                                0,
                                u64::MAX,
                                &mut out,
                                &mut seq,
                            );
                        }
                        // The consumer requires these exact orders in both paths.
                        input.sort_unstable_by_key(|r| (r.at, r.seq));
                        out.sort_unstable_by_key(|r| r.seq);
                        black_box((&input, &out, &seq));
                    }
                    println!(
                        "SWEEP n={n} q={q} span={span} pair={k} fast={} ns={}",
                        fast as u8,
                        t.elapsed().as_nanos() / 60
                    );
                }
            }
        }
    }
    #[test]
    #[ignore = "isolated CPU benchmark"]
    fn measure_edges() {
        use std::{hint::black_box, time::Instant};
        for (kind, n, q, span) in [
            ("short", 8, 4, 64000),
            ("edge", 32, 32, 1048576),
            ("full", 512, 128, 1048576),
            ("far", 512, 128, 1048576),
        ] {
            assert_eq!(use_sweep(n, q), kind != "short");
            for k in 0..12 {
                let (w, mut large) = fixture(n, q, 1200 + k, span);
                if kind == "full" {
                    for r in &mut large {
                        r.0 = 0;
                        r.1 = 1 << 40;
                    }
                }
                if kind == "far" {
                    for r in &mut large {
                        r.0 = 1 << 50;
                        r.1 = r.0 + 512;
                    }
                }
                let lo = w.iter().map(|x| x.at).min().unwrap();
                let hi = w.iter().map(|x| x.at + u64::from(x.len)).max().unwrap();
                let mut results = Vec::new();
                for fast in if k % 2 == 0 {
                    [false, true]
                } else {
                    [true, false]
                } {
                    let mut input = w.clone();
                    let mut ranges = large.clone();
                    let mut out = Vec::new();
                    let mut seq = Vec::new();
                    let t = Instant::now();
                    for _ in 0..256 {
                        input.clone_from(&w);
                        if fast && use_sweep(black_box(input.len()), black_box(large.len())) {
                            ranges.clear();
                            ranges.extend(
                                large
                                    .iter()
                                    .copied()
                                    .filter(|&(a, b, _)| a < hi && b > lo && a < b),
                            );
                            sweep_conflicts(&mut input, &mut out, &mut seq, &mut ranges);
                        } else {
                            partition_overlapping_small_writes(
                                large.iter().copied(),
                                &mut input,
                                lo,
                                hi,
                                &mut out,
                                &mut seq,
                            );
                        }
                        // The consumer requires these exact orders in both paths.
                        input.sort_unstable_by_key(|r| (r.at, r.seq));
                        out.sort_unstable_by_key(|r| r.seq);
                        black_box((&input, &out, &seq));
                    }
                    println!(
                        "EDGE kind={kind} n={n} q={q} span={span} pair={k} fast={} ns={}",
                        fast as u8,
                        t.elapsed().as_nanos() / 256
                    );
                    results.push((input, out, seq));
                }
                assert_eq!(results[0], results[1]);
            }
        }
    }
}
