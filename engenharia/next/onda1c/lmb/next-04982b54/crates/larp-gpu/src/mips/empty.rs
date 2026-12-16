//! When the ordinary cache trim must discard bytes anyway, prefer
//! completing one cold streaming block. No movement of displayed resources.
use super::Store;
use std::sync::{Arc, OnceLock};
const LOOK: usize = 128;
const PROBES: usize = 8;
const MIN_AGE: u64 = 32; // cache entries released since this one
const PAUSE: u64 = 90; // frames
pub(super) fn enabled() -> bool {
    static FLAG: OnceLock<bool> = OnceLock::new();
    *FLAG.get_or_init(|| std::env::var_os("LARP_S32_EMPTY_BLOCK").is_some_and(|v| v == "1"))
}
#[derive(Clone, Copy)]
struct Item {
    since: u64,
    heap: u64,
    bytes: u64,
}
fn choose(
    items: &[Item],
    deficit: u64,
    mut probe: impl FnMut(&Item) -> Option<(u64, u64, u64)>,
) -> Option<u64> {
    let mut tested = [0u64; PROBES];
    let mut n = 0;
    for item in items {
        if item.heap == 0 || item.bytes == 0 || tested[..n].contains(&item.heap) {
            continue;
        }
        if n == PROBES {
            break;
        }
        tested[n] = item.heap;
        n += 1;
        let Some((key, taken, size)) = probe(item) else {
            continue;
        };
        if key != item.heap || taken == 0 || taken > deficit || taken > size / 4 {
            continue;
        }
        let total = items
            .iter()
            .filter(|x| x.heap == key)
            .try_fold(0u64, |a, x| a.checked_add(x.bytes));
        if total == Some(taken) {
            return Some(key);
        }
    }
    None
}
// Model the exact trim that follows this preference. Include ineligible
// entries in the LRU prefix. Never trade one large victim for more bytes
// or more evictions, and reject a truncated look-ahead.
fn no_excess(items: &[Item], heap: u64, deficit: u64) -> bool {
    let prefix = |preferred: bool| {
        let mut bytes = 0u64;
        let mut count = 0;
        for pass in [true, false] {
            for item in items {
                if (preferred && item.heap == heap) != pass {
                    continue;
                }
                count += 1;
                bytes = bytes.checked_add(item.bytes)?;
                if bytes >= deficit {
                    return Some((bytes, count));
                }
            }
        }
        None
    };
    matches!((prefix(false),prefix(true)),(Some((b,n)),Some((new,m))) if new<=b && m<=n)
}
impl Store {
    pub(super) fn prefer_empty(&mut self, frame: u64, deficit: u64) -> u64 {
        if deficit == 0 || self.kept.is_empty() || frame < self.next_empty {
            return 0;
        }
        self.next_empty = frame.saturating_add(PAUSE);
        let items: smallvec::SmallVec<[Item; 32]> = self
            .kept
            .iter()
            .take(LOOK)
            .take_while(|(k, _)| self.tick.saturating_sub(**k) >= MIN_AGE)
            .map(|(&since, name)| {
                let entry = self.by_name.get(name)?;
                if entry.since != since || entry.users != 0 {
                    return None;
                }
                let heap = if Arc::strong_count(&entry.hosted) == 1 && entry.hosted.settled() {
                    entry.hosted.heap()
                } else {
                    0
                };
                Some(Item {
                    since,
                    heap,
                    bytes: entry.bytes,
                })
            })
            .collect::<Option<_>>()
            .unwrap_or_default();
        let Some(heap) = choose(&items, deficit, |item| {
            let entry = self.by_name.get(self.kept.get(&item.since)?)?;
            crate::texheap::occupancy(entry.hosted.made()?)
        }) else {
            return 0;
        };
        if !no_excess(&items, heap, deficit) {
            return 0;
        }
        // Validate the entire candidate before touching the LRU. We hold
        // MIPS here; no partial candidate may be published on failure.
        let mut victims = smallvec::SmallVec::<[_; 8]>::new();
        for item in items.iter().filter(|x| x.heap == heap) {
            let Some(&name) = self.kept.get(&item.since) else {
                return 0;
            };
            if !self.by_name.get(&name).is_some_and(|e| {
                e.users == 0
                    && e.since == item.since
                    && e.hosted.heap() == heap
                    && e.bytes == item.bytes
                    && e.hosted.settled()
                    && Arc::strong_count(&e.hosted) == 1
            }) {
                return 0;
            }
            victims.push((item.since, name));
        }
        let mut bytes = 0;
        for (since, name) in victims {
            self.kept.remove(&since);
            bytes += self.drop_named(frame, name).expect("validated under MIPS");
        }
        if crate::timeline::on() {
            crate::timeline::event(
                "s32_cold_block",
                0,
                [bytes, deficit, items.len() as u64, 0, 0, 0],
            );
        }
        bytes
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s32_cold_block_requires_full_accounting_and_existing_deficit() {
        let items = [
            Item {
                since: 1,
                heap: 1,
                bytes: 2,
            },
            Item {
                since: 2,
                heap: 2,
                bytes: 1,
            },
            Item {
                since: 3,
                heap: 1,
                bytes: 2,
            },
        ];
        assert_eq!(choose(&items, 4, |x| Some((x.heap, 4, 16))), Some(1));
        assert_eq!(choose(&items, 3, |x| Some((x.heap, 4, 16))), None);
        assert_eq!(choose(&items, 9, |x| Some((x.heap, 4, 15))), None);
        assert_eq!(choose(&items, 9, |x| Some((x.heap, 5, 64))), None);
        assert_eq!(choose(&items, 9, |_| None), None);
        assert_eq!(choose(&items, 9, |_| Some((3, 4, 64))), None);
        let many: Vec<_> = (1..=20)
            .map(|heap| Item {
                since: heap,
                heap,
                bytes: 1,
            })
            .collect();
        let mut n = 0;
        assert_eq!(
            choose(&many, 10, |x| {
                n += 1;
                Some((x.heap, 2, 8))
            }),
            None
        );
        assert_eq!(n, PROBES);
    }
    #[test]
    fn s32_preference_does_not_amplify_trim() {
        let items = [
            Item {
                since: 0,
                heap: 0,
                bytes: 8,
            },
            Item {
                since: 1,
                heap: 2,
                bytes: 4,
            },
        ];
        assert!(!no_excess(&items, 2, 8));
        assert!(no_excess(&items, 2, 4));
        assert!(!no_excess(&items, 2, 16));
        for mask in 1..256 {
            let v: Vec<_> = (0..8)
                .map(|i| Item {
                    since: i,
                    heap: if (mask >> i) & 1 == 1 { 2 } else { 0 },
                    bytes: (i * 13 + mask) % 8 + 1,
                })
                .collect();
            for deficit in 1..=36 {
                if !no_excess(&v, 2, deficit) {
                    continue;
                }
                let cost = |v: &[Item]| {
                    let mut bytes = 0;
                    let mut n = 0;
                    for item in v {
                        bytes += item.bytes;
                        n += 1;
                        if bytes >= deficit {
                            break;
                        }
                    }
                    (bytes, n)
                };
                let mut sorted = v.clone();
                sorted.sort_by_key(|x| x.heap != 2);
                let (a, b) = cost(&v);
                let (x, y) = cost(&sorted);
                assert!(x >= deficit && x <= a && y <= b);
            }
        }
    }
    #[test]
    fn s32_cache_retirement_simulation() {
        let mut wins = 0;
        let mut misses = 0;
        for seed in 0..64u64 {
            let mut ids = Vec::new();
            for (i, heap) in [1, 2, 3, 4, 5, 6, 7, 8, 1, 4, 5, 8].iter().enumerate() {
                ids.push(Item {
                    since: i as u64,
                    heap: *heap,
                    bytes: 1 << 20,
                });
            }
            let taken = |h: u64| {
                ids.iter().filter(|x| x.heap == h).count() as u64
                    + ((seed
                        .wrapping_mul(0x9e3779b97f4a7c15)
                        .rotate_left(h as u32 * 5))
                        % 3)
            };
            let preferred = choose(&ids, 2 << 20, |x| {
                Some((x.heap, taken(x.heap) << 20, 16 << 20))
            });
            let mut order = ids.clone();
            if let Some(h) = preferred {
                order.sort_by_key(|v| v.heap != h);
            }
            let freed = |items: &[Item]| {
                (1..=8u64)
                    .filter(|&h| {
                        items[..2].iter().filter(|x| x.heap == h).count() as u64 == taken(h)
                    })
                    .count()
            };
            let a = freed(&ids);
            let b = freed(&order);
            wins += usize::from(b > a);
            misses += usize::from(b < a);
            assert_eq!(
                ids[..2].iter().map(|x| x.bytes).sum::<u64>(),
                order[..2].iter().map(|x| x.bytes).sum::<u64>()
            );
        }
        println!("S32_EMPTY 64 {wins} {misses}");
    }
}
