use crate::host::FastMap;
use std::collections::VecDeque;
use std::hash::Hash;
use std::sync::OnceLock;

const MIN_BATCH: usize = 8;
// Allocation and hashing lose to linear promotion on the 19-front replay.
const MIN_PENDING: usize = 24;

pub(super) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        std::env::var("LARP_THIN_DEMAND").is_ok_and(|v| matches!(v.trim(), "1" | "on" | "true"))
    })
}

pub(super) struct Rank<T, K> {
    by_id: FastMap<K, usize>,
    slots: Vec<Option<T>>,
}

/// Build outside READY: a duplicate title list has one queued recording.
pub(super) fn rank<T, K: Eq + Hash>(
    pending: &[T],
    enabled: bool,
    id: impl Fn(&T) -> K,
) -> Option<Rank<T, K>> {
    if !enabled || pending.len() < MIN_PENDING {
        return None;
    }
    let mut by_id = FastMap::default();
    by_id.reserve(pending.len());
    for (index, item) in pending.iter().enumerate() {
        by_id.entry(id(item)).or_insert(index);
    }
    Some(Rank {
        by_id,
        slots: (0..pending.len()).map(|_| None).collect(),
    })
}

/// Preserve the unrelated FIFO and put urgent recordings in title order.
/// On a wide queue, batch the removals in one scan. Also give the caller a
/// short recording so that a long head can start on a worker.
pub(super) fn promote<T, K: Eq + Hash>(
    ready: &mut VecDeque<T>,
    pending: &[T],
    rank: Option<Rank<T, K>>,
    id: impl Fn(&T) -> K,
    remaining: impl Fn(&T) -> u64,
) -> (Option<T>, usize) {
    if ready.is_empty() {
        return (None, 0);
    }
    if let Some(mut rank) = rank
        && ready.len() >= MIN_BATCH
    {
        // Rotate unrelated entries through the tail exactly once. A worker
        // cannot observe them temporarily moved while READY is locked.
        for _ in 0..ready.len() {
            let item = ready.pop_front().unwrap();
            if let Some(&index) = rank.by_id.get(&id(&item)) {
                rank.slots[index] = Some(item);
            } else {
                ready.push_back(item);
            }
        }
        let claim = rank
            .slots
            .iter()
            .enumerate()
            .rev()
            .filter_map(|(index, item)| item.as_ref().map(|item| (index, remaining(item))))
            .min_by_key(|&(_, work)| work)
            .map(|(index, _)| index);
        let claimed = claim.and_then(|index| rank.slots[index].take());
        let mut promoted = usize::from(claimed.is_some());
        for item in rank.slots.into_iter().rev().flatten() {
            ready.push_front(item);
            promoted += 1;
        }
        return (claimed, promoted);
    }

    let mut promoted = VecDeque::new();
    for rec in pending {
        if let Some(index) = ready.iter().position(|item| id(item) == id(rec)) {
            promoted.push_back(ready.remove(index).unwrap());
        }
    }
    let count = promoted.len();
    let claimed = promoted.pop_front();
    for item in promoted.into_iter().rev() {
        ready.push_front(item);
    }
    (claimed, count)
}

#[cfg(test)]
mod tests {
    use super::{promote, rank};
    use std::{collections::VecDeque, hint::black_box, time::Instant};

    fn workload(case: &str) -> (VecDeque<usize>, Vec<usize>) {
        match case {
            "short" => ((0..6).collect(), vec![2, 3]),
            "empty_ready" => (VecDeque::new(), (0..19).collect()),
            "in_flight" => ((0..160).collect(), (160..179).collect()),
            // Session 09 had 19 pending fronts and lots with 98 calls. Use
            // 19 pending fronts among unrelated queued recordings.
            "burst_19" => ((0..160).collect(), (0..19).map(|i| 4 + i * 8).collect()),
            "burst_32" => ((0..256).collect(), (0..32).map(|i| 4 + i * 8).collect()),
            _ => unreachable!(),
        }
    }

    #[test]
    fn demand_claims_once_and_preserves_queued_order_with_duplicate_fronts() {
        let mut pending = vec![7, 5, 5, 20, 3, 30, 1, 6];
        pending.resize(32, 6);
        let mut ready: VecDeque<_> = (0..10).collect();
        let (claimed, count) = promote(
            &mut ready,
            &pending,
            rank(&pending, true, |n| *n),
            |n| *n,
            |n| 1 + u64::from(*n == 7),
        );
        assert_eq!(claimed, Some(6));
        assert_eq!(count, 5);
        assert!(ready.into_iter().eq([7, 5, 3, 1, 0, 2, 4, 8, 9]));
    }

    #[test]
    fn fase25_wait_closed_ignores_partial_progress_and_observes_completion() {
        use super::super::{Recording, held};
        use std::sync::{Arc, atomic::Ordering, mpsc};
        use std::time::Duration;
        let recording = Arc::new(Recording::new(0));
        let waiter = recording.clone();
        let (send, receive) = mpsc::channel();
        let thread = std::thread::spawn(move || {
            while !waiter.wait_closed() {}
            send.send(waiter.translated.load(Ordering::Acquire))
                .unwrap();
        });
        let begin = Instant::now();
        while recording.waiters.load(Ordering::Acquire) == 0 {
            assert!(begin.elapsed() < Duration::from_secs(5));
            std::thread::yield_now();
        }
        {
            let _inner = held(&recording.inner);
            recording.translated.store(1, Ordering::Release);
        }
        recording.moved.notify_all();
        assert!(receive.try_recv().is_err());
        {
            let _inner = held(&recording.inner);
            recording.translated.store(2, Ordering::Release);
            recording.done.store(true, Ordering::Release);
        }
        recording.moved.notify_all();
        assert_eq!(receive.recv_timeout(Duration::from_secs(5)).unwrap(), 2);
        thread.join().unwrap();
    }

    #[test]
    #[ignore = "release CPU A/B, no GPU or title"]
    fn fase25_thin_demand_ab() {
        const LOOPS: usize = 2048;
        for case in ["short", "empty_ready", "in_flight", "burst_19", "burst_32"] {
            let (initial, pending) = workload(case);
            let expected_count = pending.iter().filter(|p| initial.contains(p)).count();
            for rep in 0..12 {
                for enabled in [rep % 2 != 0, rep % 2 == 0] {
                    let mut queues = vec![initial.clone(); LOOPS];
                    let begin = Instant::now();
                    let mut promoted = 0;
                    for ready in &mut queues {
                        let pending = black_box(&pending);
                        let rank = rank(pending, enabled, |n| *n);
                        let (claimed, count) = promote(ready, pending, rank, |n| *n, |_| 1);
                        black_box(claimed);
                        promoted += count;
                    }
                    let ns = begin.elapsed().as_nanos();
                    assert_eq!(promoted, expected_count * LOOPS);
                    for ready in queues {
                        assert_eq!(
                            ready.len(),
                            initial.len() - usize::from(expected_count != 0)
                        );
                        let nonpending: Vec<_> =
                            ready.into_iter().filter(|n| !pending.contains(n)).collect();
                        assert!(
                            nonpending
                                .into_iter()
                                .eq(initial.iter().copied().filter(|n| !pending.contains(n)))
                        );
                    }
                    println!(
                        r#"{{"suite":"thin_demand","case":"{case}","rep":{rep},"enabled":{enabled},"iterations":{LOOPS},"ns":{ns},"promoted":{promoted}}}"#
                    );
                }
            }
        }
    }
}
