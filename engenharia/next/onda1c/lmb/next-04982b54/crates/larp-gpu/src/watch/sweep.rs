//! Maintain the right edge of the covered component during the sorted
//! singleton pass. The order and arguments of every kernel reset matter.
type Range = (usize, usize);

pub(super) fn merge(ranges: &mut Vec<Range>) {
    if ranges.is_empty() {
        return;
    }
    ranges.sort_unstable();
    let mut write = 0;
    for i in 1..ranges.len() {
        let (a, b) = ranges[i];
        if a <= ranges[write].1 {
            ranges[write].1 = ranges[write].1.max(b);
        } else {
            write += 1;
            ranges[write] = (a, b);
        }
    }
    ranges.truncate(write + 1);
}

pub(super) fn singletons(
    covered: &mut Vec<Range>,
    pieces: &[Range],
    mut ask: impl FnMut(usize, usize) -> bool,
) {
    let known = covered.len();
    let mut cursor = 0;
    let mut end = 0;
    for &(first, last) in pieces {
        // All prior new ranges start at or before first. Only their
        // furthest end can matter. Include original ranges touching
        // that end, including ranges starting beyond the current first.
        while cursor < known && covered[cursor].0 <= first.max(end) {
            end = end.max(covered[cursor].1);
            cursor += 1;
        }
        if end < last && ask(first, last) {
            end = last;
            covered.push((first, last));
        }
    }
    if covered.len() != known {
        merge(covered);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn legacy(
        covered: &mut Vec<Range>,
        pieces: &[Range],
        mut ask: impl FnMut(usize, usize) -> bool,
    ) {
        for &(a, b) in pieces {
            let i = covered.partition_point(|&(x, _)| x <= a);
            if (i == 0 || covered[i - 1].1 < b) && ask(a, b) {
                covered.push((a, b));
                merge(covered);
            }
        }
    }
    #[test]
    fn s3_reset_order_and_final_union() {
        for seed in 1..=4096u64 {
            let mut state = seed;
            let mut next = || {
                state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
                let at = (state >> 32) as usize % 4096;
                (at, at + 1 + ((state >> 17) as usize % 127))
            };
            let mut old: Vec<_> = (0..seed % 43).map(|_| next()).collect();
            let mut runs: Vec<_> = (0..seed % 173).map(|_| next()).collect();
            runs.extend([(0, 2), (2, 8), (7, 15), (7, 15), (12, 24), (23, 42)]);
            runs.sort_unstable();
            merge(&mut old);
            let mut new = old.clone();
            let mut left = vec![];
            let mut right = vec![];
            let ok = |i: usize| ((i as u64 * 13 + seed) % 5) > 1;
            legacy(&mut old, &runs, |a, b| {
                left.push((a, b));
                ok(left.len())
            });
            singletons(&mut new, &runs, |a, b| {
                right.push((a, b));
                ok(right.len())
            });
            assert_eq!((old, left), (new, right), "seed {seed}");
        }
    }
    #[test]
    #[ignore = "CPU interval bookkeeping, no kernel calls"]
    fn s3_watch_bench() {
        use std::hint::black_box;
        for n in [8, 32, 128, 512] {
            for shape in 0..4 {
                let v: Vec<_> = (0..n).map(|i| (i * 4, i * 4 + 1)).collect();
                let initial = match shape {
                    0 => vec![],
                    1 => vec![(0, 4 * n)],
                    2 => v.iter().step_by(3).copied().collect(),
                    _ => vec![],
                };
                for rep in 0..12 {
                    for fast in [rep % 2 == 1, rep % 2 == 0] {
                        let iterations = 32768 / n;
                        let start = std::time::Instant::now();
                        let mut digest = 0u64;
                        for _ in 0..iterations {
                            let mut x = black_box(initial.clone());
                            let ask = |a: usize, b: usize| {
                                digest = digest.rotate_left(7) ^ (a as u64) ^ ((b as u64) << 29);
                                black_box(shape != 3 && (shape != 2 || a % 5 != 0))
                            };
                            if fast {
                                singletons(&mut x, black_box(&v), ask)
                            } else {
                                legacy(&mut x, black_box(&v), ask)
                            }
                            digest = digest.wrapping_add(black_box(x.len() as u64));
                        }
                        let elapsed = start.elapsed().as_nanos();
                        println!("WATCH {shape} {n} {rep} {fast} {elapsed} {iterations} {digest}");
                    }
                }
            }
        }
    }
}
