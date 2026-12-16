//! Keep exact chronological conflict boundaries without rescanning transitive overlaps.
use super::ShardedSmallWrite as Write;
#[derive(Default)]
struct Component {
    begin: u64,
    end: u64,
    // Number of conflicting large ranges beginning / ending at this component.
    add: usize,
    sub: usize,
}

/// A connected component of strictly overlapping small writes has no holes.
/// A large write hits a component iff it directly overlaps at least one member.
/// Mark consecutive components with a difference array. Do not connect two
/// large writes through each other: epochs are bounded only by direct conflicts.
pub(super) fn split(
    writes: &mut Vec<Write>,
    large: impl Iterator<Item = (u64, u64, u64)>,
    overlaps: &mut Vec<Write>,
    boundaries: &mut Vec<u64>,
) {
    writes.sort_unstable_by_key(|w| (w.at, w.seq));
    let mut parts: Vec<Component> = Vec::with_capacity(writes.len());
    for w in writes.iter() {
        let end = w.at + u64::from(w.len);
        if let Some(p) = parts.last_mut()
            && w.at < p.end
        {
            p.end = p.end.max(end);
        } else {
            parts.push(Component {
                begin: w.at,
                end,
                ..Default::default()
            });
        }
    }
    for (lo, hi, seq) in large {
        let first = parts.partition_point(|p| p.end <= lo);
        if first == parts.len() || parts[first].begin >= hi {
            continue;
        }
        let end = first + parts[first..].partition_point(|p| p.begin < hi);
        parts[first].add += 1;
        if let Some(p) = parts.get_mut(end) {
            p.sub += 1;
        }
        boundaries.push(seq);
    }
    if boundaries.is_empty() {
        return;
    }
    boundaries.sort_unstable();
    boundaries.dedup();
    let mut count = parts[0].add;
    let mut index = 0;
    writes.retain(|w| {
        if w.at >= parts[index].end {
            index += 1;
            count -= parts[index].sub;
            count += parts[index].add;
        }
        if count != 0 {
            overlaps.push(*w);
        }
        count == 0
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    fn reference(
        w: &mut Vec<Write>,
        large: &[(u64, u64, u64)],
        out: &mut Vec<Write>,
        b: &mut Vec<u64>,
    ) {
        let mut ranges = vec![];
        for &(lo, hi, seq) in large {
            if w.iter().any(|x| x.at < hi && x.at + u64::from(x.len) > lo) {
                b.push(seq);
                ranges.push((lo, hi));
            }
        }
        b.sort_unstable();
        b.dedup();
        loop {
            let n = out.len();
            w.retain(|x| {
                let end = x.at + u64::from(x.len);
                if ranges.iter().any(|&(a, z)| x.at < z && end > a) {
                    out.push(*x);
                    ranges.push((x.at, end));
                    false
                } else {
                    true
                }
            });
            if n == out.len() {
                break;
            }
        }
    }
    fn fixture(n: usize, seed: u64, mode: usize) -> (Vec<Write>, Vec<(u64, u64, u64)>) {
        let mut state = seed;
        let mut rand = || {
            state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
            state >> 32
        };
        let mut w = Vec::new();
        for i in 0..n {
            let (at, len) = match mode {
                0 => ((n - i) as u64 * 4, 5),
                1 => (rand() % 64, 64),
                2 => ((rand() % 8192) * 64, 32),
                _ => (rand() % 4096, 1 + (rand() % 72) as u16),
            };
            w.push(Write {
                at,
                len,
                seq: i as u64,
                scratch_off: i as u32,
                shard: (i % 8) as u8,
            });
        }
        let mut large = vec![];
        for i in 0..(n / 8).max(1) {
            let x = match mode {
                0 => 4,
                1 => 0,
                2 => (rand() % 8192) * 64 + 32,
                4 => 1000000,
                _ => rand() % 4096,
            };
            large.push((x, x + if mode == 0 { 1 } else { 32 }, i as u64 / 2));
        }
        (w, large)
    }
    #[test]
    fn components_equal_the_transitive_reference() {
        for seed in 0..1400 {
            let (mut w, q) = fixture(1 + seed as usize % 157, seed, seed as usize % 4);
            let mut a = w.clone();
            let mut oa = vec![];
            let mut ob = vec![];
            let mut ba = vec![];
            let mut bb = vec![];
            reference(&mut a, &q, &mut oa, &mut ba);
            split(&mut w, q.iter().copied(), &mut ob, &mut bb);
            for v in [&mut a, &mut w, &mut oa, &mut ob] {
                v.sort_unstable_by_key(|x| x.seq);
            }
            assert_eq!((a, oa, ba), (w, ob, bb), "seed={seed}");
        }
    }
    #[test]
    #[ignore = "isolated CPU overlap benchmark"]
    fn s3_component_bench() {
        for mode in 0..5 {
            for n in [64, 322, 1611] {
                if mode == 0 && n > 322 {
                    continue;
                }
                for rep in 0..10 {
                    let (w, q) = fixture(n, rep + 1, mode);
                    for opt in [rep % 2 == 0, rep % 2 != 0] {
                        let mut w = w.clone();
                        let mut out = vec![];
                        let mut b = vec![];
                        let lo = w.iter().map(|x| x.at).min().unwrap();
                        let hi = w.iter().map(|x| x.at + x.len as u64).max().unwrap();
                        let t = std::time::Instant::now();
                        super::super::partition_ranges(
                            q.iter().copied(),
                            &mut w,
                            lo,
                            hi,
                            &mut out,
                            &mut b,
                            opt,
                        );
                        w.sort_unstable_by_key(|x| (x.at, x.seq));
                        out.sort_unstable_by_key(|x| x.seq);
                        let ns = t.elapsed().as_nanos();
                        println!(
                            "COMPONENT {mode} {n} {rep} {opt} {ns} {} {} {}",
                            w.len(),
                            out.len(),
                            b.len()
                        );
                    }
                }
            }
        }
    }

    #[test]
    fn s3_coalesced_bytes_and_barriers() {
        for n in [63, 64, 65, 322] {
            for large in [7, 8, 9] {
                for seed in 1..31 {
                    let (writes, mut queued) = fixture(n, seed, 3);
                    queued.resize(large, (2200, 2300, 420));
                    let image = |opt| {
                        let mut clean = writes.clone();
                        let mut conflict = vec![];
                        let mut borders = vec![];
                        super::super::partition_ranges(
                            queued.iter().copied(),
                            &mut clean,
                            0,
                            8192,
                            &mut conflict,
                            &mut borders,
                            opt,
                        );
                        let mut bytes = vec![0u8; 8192];
                        let mut ops: Vec<_> = conflict
                            .iter()
                            .map(|w| (w.seq, 1, w.at, w.at + w.len as u64))
                            .collect();
                        ops.extend(queued.iter().map(|&(a, b, s)| (s, 0, a, b)));
                        ops.sort_unstable();
                        for (seq, kind, a, b) in ops {
                            bytes[a as usize..b as usize].fill((seq * 2 + kind) as u8);
                        }
                        let mut blocks = vec![];
                        super::super::coalesce_spans_into(
                            &mut clean,
                            0,
                            &[(1500, 1600)],
                            64,
                            1024,
                            2048,
                            &mut blocks,
                        );
                        let mut order: Vec<_> = clean.iter().collect();
                        order.sort_unstable_by_key(|w| w.seq);
                        for w in order {
                            bytes[w.at as usize..w.at as usize + w.len as usize]
                                .fill((w.seq * 2 + 1) as u8);
                        }
                        (
                            bytes,
                            borders,
                            blocks
                                .iter()
                                .map(|b| (b.start, b.end, b.count, b.has_overlap))
                                .collect::<Vec<_>>(),
                        )
                    };
                    assert_eq!(image(false), image(true));
                }
            }
        }
    }
}
