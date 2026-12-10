//! Observes exact cache identities requested again after eviction.
use std::collections::{BTreeMap, HashMap};
use std::sync::OnceLock;
use std::time::{Duration, Instant};

use super::Name;

const HISTORY_LIMIT: usize = 8192;
const QUICK: Duration = Duration::from_secs(5);
const WINDOW: Duration = Duration::from_secs(30);

type Key = (Name, [u32; 14]);

#[derive(Clone, Copy)]
pub(super) enum Reason {
    Ceiling,
    Pressure,
    NoBudget,
}

#[derive(Default)]
struct Traffic {
    count: u64,
    bytes: u64,
}

impl Traffic {
    fn add(&mut self, bytes: u64) {
        self.count += 1;
        self.bytes += bytes;
    }
}

#[derive(Default)]
struct Activity {
    evictions: Traffic,
    requested_5s: Traffic,
    requested_30s: Traffic,
}

struct Eviction {
    at: Instant,
    sequence: u64,
    bytes: u64,
    reason: Reason,
}

#[derive(Default)]
pub(super) struct History {
    records: HashMap<Key, Eviction>,
    oldest: BTreeMap<u64, Key>,
    sequence: u64,
    activity: [Activity; 3],
    history_overflow: u64,
}

pub(super) fn enabled() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| std::env::var_os("LARP_MIP_CHURN").is_some_and(|v| v == "1"))
}

impl History {
    pub(super) fn evicted(&mut self, key: Key, bytes: u64, reason: Reason, at: Instant) {
        self.activity[reason as usize].evictions.add(bytes);
        self.sequence += 1;
        let record = Eviction {
            at,
            sequence: self.sequence,
            bytes,
            reason,
        };
        if let Some(old) = self.records.insert(key, record) {
            self.oldest.remove(&old.sequence);
        }
        self.oldest.insert(self.sequence, key);
        if self.records.len() > HISTORY_LIMIT {
            let (_, key) = self.oldest.pop_first().expect("indexed eviction");
            let old = self.records.remove(&key).expect("stored eviction");
            self.history_overflow += u64::from(at.duration_since(old.at) <= WINDOW);
        }
    }

    pub(super) fn requested(&mut self, key: &Key, at: Instant) {
        let Some(old) = self.remove(key) else {
            return;
        };
        let age = at.duration_since(old.at);
        let activity = &mut self.activity[old.reason as usize];
        if age <= QUICK {
            activity.requested_5s.add(old.bytes);
        }
        if age <= WINDOW {
            activity.requested_30s.add(old.bytes);
        }
    }

    pub(super) fn filled(&mut self, key: &Key) {
        self.remove(key);
    }

    fn remove(&mut self, key: &Key) -> Option<Eviction> {
        let record = self.records.remove(key)?;
        self.oldest.remove(&record.sequence);
        Some(record)
    }

    pub(super) fn snapshot(&mut self) -> Snapshot {
        Snapshot {
            activity: std::mem::take(&mut self.activity),
            history_overflow: std::mem::take(&mut self.history_overflow),
        }
    }
}

pub(super) struct Snapshot {
    activity: [Activity; 3],
    history_overflow: u64,
}

impl Snapshot {
    pub(super) fn log(self) {
        for (reason, a) in ["ceiling", "pressure", "no_budget"]
            .into_iter()
            .zip(self.activity)
        {
            tracing::info!(
                reason,
                evictions = a.evictions.count,
                evicted_bytes = a.evictions.bytes,
                requested_5s = a.requested_5s.count,
                requested_5s_bytes = a.requested_5s.bytes,
                requested_30s = a.requested_30s.count,
                requested_30s_bytes = a.requested_30s.bytes,
                history_overflow = self.history_overflow,
                "mip cache churn since last memory snapshot"
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn key(index: u32) -> Key {
        (
            Name {
                path: 1,
                index,
                first: 2,
            },
            [3; 14],
        )
    }

    #[test]
    fn matches_only_the_first_miss_for_an_exact_recent_identity() {
        let mut history = History::default();
        let start = Instant::now();
        let target = key(0);
        history.evicted(target, 100, Reason::Pressure, start);
        assert_eq!(
            history.snapshot().activity[Reason::Pressure as usize]
                .evictions
                .bytes,
            100
        );
        history.requested(&(target.0, [4; 14]), start + QUICK);
        history.requested(&target, start + QUICK);
        history.requested(&target, start + QUICK);
        let snapshot = history.snapshot();
        let pressure = &snapshot.activity[Reason::Pressure as usize];
        assert_eq!(pressure.evictions.count, 0);
        assert_eq!(pressure.requested_5s.count, 1);
        assert_eq!(pressure.requested_30s.bytes, 100);

        history.evicted(target, 100, Reason::NoBudget, start);
        history.requested(&target, start + WINDOW + Duration::from_millis(1));
        assert_eq!(
            history.snapshot().activity[Reason::NoBudget as usize]
                .requested_30s
                .count,
            0
        );
        history.evicted(target, 100, Reason::Pressure, start);
        history.filled(&target);
        history.requested(&target, start + QUICK);
        assert_eq!(
            history.snapshot().activity[Reason::Pressure as usize]
                .requested_30s
                .count,
            0
        );
    }

    #[test]
    fn bounds_history_and_tracks_a_replaced_identity_by_its_latest_eviction() {
        let mut history = History::default();
        let start = Instant::now();
        for index in 0..=HISTORY_LIMIT {
            history.evicted(key(index as u32), 10, Reason::Ceiling, start);
        }
        assert_eq!(history.records.len(), HISTORY_LIMIT);
        assert_eq!(history.oldest.len(), HISTORY_LIMIT);
        history.requested(&key(0), start);
        history.evicted(key(1), 20, Reason::Pressure, start);
        history.requested(&key(1), start + Duration::from_secs(6));
        let snapshot = history.snapshot();
        assert_eq!(snapshot.history_overflow, 1);
        assert_eq!(
            snapshot.activity[Reason::Ceiling as usize]
                .requested_30s
                .count,
            0
        );
        let pressure = &snapshot.activity[Reason::Pressure as usize];
        assert_eq!(pressure.requested_5s.count, 0);
        assert_eq!(pressure.requested_30s.bytes, 20);
    }
}
