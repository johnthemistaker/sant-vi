//! Filter exactly the same page starts before sorting. Keep one read
//! guard for at most 32 candidates, never over sort, VM calls or reset.
use super::*;

pub(super) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S31_WATCH_BATCH").is_some_and(|v| v == "1"))
}

pub(super) fn filter(pieces: &mut Vec<(usize, usize)>) {
    let light = light_refresh();
    let mut kept = 0;
    for first in (0..pieces.len()).step_by(32) {
        let mut group = None;
        for i in first..pieces.len().min(first + 32) {
            let block = pieces[i].0 * PAGE / BLOCK;
            if light && PUBLISHED.all(block, block + 1) {
                continue;
            }
            if guarded_block(group.get_or_insert_with(guards_read), block) {
                continue;
            }
            pieces[kept] = pieces[i];
            kept += 1;
        }
    }
    pieces.truncate(kept);
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s31_watch_filter() {
        for n in [0, 1, 31, 32, 33, 128, 4096] {
            let mut v: Vec<_> = (0..n)
                .map(|i| ((i * 71) % 1024, (i * 71) % 1024 + 1 + i % 5))
                .collect();
            let mut old = v.clone();
            old.retain(|p| !known_view(p.0 * PAGE));
            filter(&mut v);
            assert_eq!(old, v);
        }
    }
    #[test]
    #[ignore = "CPU microbenchmark"]
    fn s31_filter_bench() {
        for n in [32, 128, 1024] {
            let input: Vec<_> = (0..n)
                .map(|i| ((i * 71) % 1024, (i * 71) % 1024 + 1 + i % 5))
                .collect();
            for rep in 0..12 {
                for fast in [rep % 2 == 0, rep % 2 != 0] {
                    let mut v = Vec::with_capacity(n);
                    let begin = std::time::Instant::now();
                    let it = 128000 / n;
                    for _ in 0..it {
                        v.clear();
                        v.extend_from_slice(std::hint::black_box(&input));
                        if fast {
                            filter(&mut v)
                        } else {
                            v.retain(|p| !known_view(p.0 * PAGE))
                        }
                        std::hint::black_box(&v);
                    }
                    println!(
                        "S31_BENCH {n} {rep} {fast} {}",
                        begin.elapsed().as_nanos() / it as u128
                    );
                }
            }
        }
    }
}
