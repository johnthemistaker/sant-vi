//! Only an empty range of the heap already chosen by the allocator may
//! change. No movement, page remap, change of class, size or lifetime.
use std::{
    collections::BTreeMap,
    ops::Bound::{Excluded, Unbounded},
    sync::OnceLock,
};
pub(super) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S31_FIT").is_some_and(|v| v == "1"))
}
pub(super) fn choose(free: &BTreeMap<u64, u64>, len: u64, first: u64, size: u64) -> (u64, u64) {
    let mut best = (first, size);
    if size != len && free.len() > 1 {
        for (&at, &n) in free.range((Excluded(first), Unbounded)).take(8) {
            if n >= len && n < best.1 {
                best = (at, n);
                if n == len {
                    break;
                }
            }
        }
    }
    best
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s31_holes() {
        let mut free = BTreeMap::from([(0, 32), (40, 4), (60, 8)]);
        assert_eq!(choose(&free, 8, 0, 32), (60, 8));
        assert_eq!(choose(&free, 16, 0, 32), (0, 32));
        for i in 0..=10 {
            free.insert(100 + 4 * i, 2);
        }
        assert_eq!(choose(&free, 2, 0, 32), (100, 2));
    }
    // Unit = 64 KiB. Compare peak backing blocks for fixed lifetimes.
    fn simulate(pack: bool, seed: u64) -> (usize, u64) {
        let mut heaps: Vec<BTreeMap<u64, u64>> = Vec::new();
        let mut live = Vec::<(usize, u64, u64, usize)>::new();
        let mut rng = seed;
        let mut peak = 0;
        let mut growth = 0;
        for t in 0..3120 {
            live.retain(|&(h, a, l, until)| {
                if until > t {
                    return true;
                }
                let f = &mut heaps[h];
                let (mut at, mut count) = (a, l);
                if let Some((&i, &n)) = f.range(..at).next_back() {
                    assert!(i + n <= at);
                    if i + n == at {
                        f.remove(&i);
                        at = i;
                        count += n;
                    }
                }
                if let Some(n) = f.remove(&(at + count)) {
                    count += n;
                }
                assert!(f.insert(at, count).is_none());
                false
            });
            if t >= 3000 {
                continue;
            }
            rng = rng.wrapping_mul(6364136223846793005).wrapping_add(1);
            let size = 1 + ((rng >> 32) % 64);
            let pick = heaps
                .iter()
                .enumerate()
                .filter_map(|(h, f)| {
                    let (&a, &n) = f.iter().find(|&(_, n)| *n >= size)?;
                    Some((f.values().sum::<u64>(), h, a, n))
                })
                .min();
            let (_, h, at, n) = pick.unwrap_or_else(|| {
                growth += 1;
                heaps.push(BTreeMap::from([(0, 1024)]));
                (1024, heaps.len() - 1, 0, 1024)
            });
            let f = &mut heaps[h];
            let (a, n) = if pack {
                choose(f, size, at, n)
            } else {
                (at, n)
            };
            assert!(a + size <= 1024 && n >= size);
            assert!(
                live.iter()
                    .all(|&(i, b, m, _)| i != h || b + m <= a || a + size <= b)
            );
            assert_eq!(f.remove(&a), Some(n));
            if n > size {
                f.insert(a + size, n - size);
            }
            live.push((h, a, size, t + 1 + (rng % 119) as usize));
            peak = peak.max(heaps.len());
        }
        assert!(live.is_empty() && heaps.iter().all(|f| f.len() == 1 && f[&0] == 1024));
        (peak, growth)
    }
    #[test]
    fn s31_fit_replay() {
        for seed in 1..=32 {
            println!(
                "S31_FIT {seed} {} {}",
                simulate(false, seed).0,
                simulate(true, seed).0
            );
        }
    }
}
