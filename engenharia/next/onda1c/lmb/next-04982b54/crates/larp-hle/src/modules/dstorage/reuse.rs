//! Recent, repeated ZLIB payloads (Vodka 0.6.2 / 0.7.3 concept).
//! Keep the Next destination/copy protocol. File and memory reads still
//! happen. Never key on file handles, addresses or names. A hash selects a
//! candidate only; compare the entire compressed stream before replay.
use std::collections::{HashMap, VecDeque};
use std::sync::{Arc, Mutex, OnceLock};

const SHARDS: usize = 16;
const BUDGET: usize = 128 * 1024 * 1024 / SHARDS;
const LIMIT: usize = 256;
const MAX_OUTPUT: usize = 4 << 20;

#[derive(Copy, Clone, PartialEq, Eq, Hash)]
struct Key {
    hash: [u8; 32],
    capacity: usize,
}

struct Entry {
    input: Box<[u8]>,
    bytes: Box<[u8]>,
}

impl Entry {
    fn charge(&self) -> usize {
        self.input.len() + self.bytes.len()
    }
}

#[derive(Default)]
struct Shard {
    used: usize,
    recent: HashMap<Key, Arc<Entry>>,
    fifo: VecDeque<Key>,
    // Admission filter. A collision can only cost a decode or early admission.
    seen: Vec<Option<Key>>,
}

impl Shard {
    fn lookup(&mut self, key: Key) -> (Option<Arc<Entry>>, bool) {
        if let Some(entry) = self.recent.get(&key) {
            return (Some(entry.clone()), false);
        }
        if self.seen.is_empty() {
            self.seen.resize(1024, None);
        }
        let slot = u16::from_le_bytes([key.hash[1], key.hash[2]]) as usize % self.seen.len();
        (None, self.seen[slot].replace(key) == Some(key))
    }

    fn admit(&mut self, key: Key, entry: Arc<Entry>) {
        let charge = entry.charge();
        if charge > BUDGET || self.recent.contains_key(&key) {
            return;
        }
        while self.used + charge > BUDGET || self.recent.len() >= LIMIT {
            let Some(first) = self.fifo.pop_front() else {
                return;
            };
            if let Some(old) = self.recent.remove(&first) {
                self.used -= old.charge();
            }
        }
        self.used += charge;
        self.recent.insert(key, entry);
        self.fifo.push_back(key);
    }
}

fn fill<E>(
    cache: &Mutex<Shard>,
    key: Key,
    source: &[u8],
    out: &mut [u8],
    decode: impl FnOnce(&[u8], &mut [u8]) -> Result<usize, E>,
) -> Result<usize, E> {
    let (hit, repeat) = cache.lock().unwrap_or_else(|e| e.into_inner()).lookup(key);
    if let Some(value) = hit
        && value.input.as_ref() == source
        && value.bytes.len() <= out.len()
    {
        out[..value.bytes.len()].copy_from_slice(&value.bytes);
        return Ok(value.bytes.len());
    }
    // A failure, including one with a partial destination write, follows
    // the original path. A short success owns only the returned prefix.
    let n = decode(source, out)?;
    if repeat && n > 0 && n <= out.len() && source.len() + n <= BUDGET {
        let entry = Arc::new(Entry {
            input: source.into(),
            bytes: out[..n].into(),
        });
        cache
            .lock()
            .unwrap_or_else(|e| e.into_inner())
            .admit(key, entry);
    }
    Ok(n)
}

pub(super) fn inflate(source: &[u8], out: &mut [u8]) -> Result<usize, super::HRESULT> {
    static CACHE: std::sync::LazyLock<[Mutex<Shard>; SHARDS]> =
        std::sync::LazyLock::new(|| std::array::from_fn(|_| Mutex::new(Shard::default())));
    static ON: OnceLock<bool> = OnceLock::new();
    if !(32 * 1024..=MAX_OUTPUT).contains(&out.len())
        || source.is_empty()
        // Stored or nearly incompressible streams cost less to decode than to hash.
        || source.len() > out.len() * 7 / 8
        || !*ON.get_or_init(|| std::env::var("LARP_NEXT_ZLIB_CACHE").as_deref() != Ok("0"))
    {
        return super::inflate(source, out);
    }
    let key = Key {
        hash: *blake3::hash(source).as_bytes(),
        capacity: out.len(),
    };
    fill(
        &CACHE[key.hash[0] as usize % SHARDS],
        key,
        source,
        out,
        super::inflate,
    )
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn prefix_replay_checks_source_and_preserves_tail_and_failures() {
        let cache = Mutex::new(Shard::default());
        let key = Key {
            hash: [1; 32],
            capacity: 8,
        };
        let mut out = [9; 8];
        for step in 0..3 {
            out.fill(9);
            let n = fill(&cache, key, &[1], &mut out, |_, dst| {
                assert!(step < 2);
                dst[..3].copy_from_slice(&[1, 2, 3]);
                Ok::<_, ()>(3)
            })
            .unwrap();
            assert_eq!(n, 3);
            assert_eq!(out, [1, 2, 3, 9, 9, 9, 9, 9]);
            assert_eq!(cache.lock().unwrap().used, if step == 0 { 0 } else { 4 });
        }
        assert_eq!(
            fill(&cache, key, &[2], &mut out, |_, dst| {
                dst[0] = 4;
                Err(17)
            }),
            Err(17)
        );
        assert_eq!(out[0], 4);
        let other = Key { capacity: 9, ..key };
        assert!(cache.lock().unwrap().lookup(other).0.is_none());
    }

    #[test]
    fn eviction_preserves_borrowers_and_never_wraps_budget() {
        let mut cache = Shard::default();
        let key = Key {
            hash: [0; 32],
            capacity: 1,
        };
        let value = Arc::new(Entry {
            input: vec![3; 32768].into(),
            bytes: vec![1; 1024].into(),
        });
        for i in 0..800usize {
            cache.admit(
                Key {
                    capacity: i + 1,
                    ..key
                },
                value.clone(),
            );
            assert!(cache.used <= BUDGET && cache.fifo.len() <= LIMIT);
        }
        assert!(cache.lookup(key).0.is_none());
        assert_eq!(value.bytes[0], 1);
    }
}
