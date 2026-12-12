//! Keep exact chronological conflict boundaries without rescanning transitive overlaps.
use super::ShardedSmallWrite as Write;
use std::sync::OnceLock;

pub(super) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S3_FEED_INDEX").is_some_and(|v| v == "1"))
}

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
        for mode in 0..4 {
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
                        let t = std::time::Instant::now();
                        if opt {
                            split(&mut w, q.iter().copied(), &mut out, &mut b);
                        } else {
                            reference(&mut w, &q, &mut out, &mut b);
                        }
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
}
