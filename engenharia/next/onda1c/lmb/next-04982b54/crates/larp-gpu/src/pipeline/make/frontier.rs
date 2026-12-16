//! Bounded look-ahead across unseen shader families. The signature is
//! fixed-function state, never an alternate identity for a pipeline.
use super::{avail_memory_headroom, resident::Plan};
use crate::pipeline::created::{Listed, StoredShader};
use std::{
    collections::{HashMap, HashSet},
    sync::{
        OnceLock,
        atomic::{AtomicU64, Ordering},
    },
    time::Instant,
};

pub(super) fn limit() -> usize {
    static N: OnceLock<usize> = OnceLock::new();
    *N.get_or_init(|| {
        std::env::var("LARP_S32_FRONTIER")
            .ok()
            .and_then(|x| x.parse::<usize>().ok())
            .unwrap_or_default()
            .min(768)
    })
}
fn admit(elapsed: u64, available: Option<(u64, u64)>) -> bool {
    elapsed < 60_000 && available.is_some_and(|(c, p)| c.min(p) >= 4 << 30)
}
static BEGIN: OnceLock<Instant> = OnceLock::new();
// Charge selection and queue residence against the same admission window.
// A slow exact queue cannot buy another minute by delaying its first guess.
pub(super) fn begin(at: Instant) {
    let _ = BEGIN.set(at);
}
pub(super) fn room() -> bool {
    static SKIPS: AtomicU64 = AtomicU64::new(0);
    let Some(start) = BEGIN.get() else {
        return false;
    };
    let age = start.elapsed().as_millis() as u64;
    if admit(age, avail_memory_headroom()) {
        return true;
    }
    let skips = SKIPS.fetch_add(1, Ordering::Relaxed) + 1;
    if skips.is_power_of_two() {
        tracing::info!(age, skips, "S32 stopped speculative pipeline starts");
    }
    false
}

#[derive(Default)]
struct Group {
    firsts: usize,
    total: usize,
    known: usize,
}
#[derive(Clone)]
struct Entry<'a> {
    index: usize,
    key: &'a str,
    shape: [u8; 16],
    first: bool,
    known: bool,
}
fn choose(entries: &[Entry<'_>], limit: usize) -> Vec<usize> {
    let mut groups: HashMap<[u8; 16], Group> = HashMap::new();
    for e in entries {
        let g = groups.entry(e.shape).or_default();
        g.total += 1;
        g.firsts += usize::from(e.first);
        g.known += usize::from(e.known);
    }
    let mut seeds = Vec::new();
    let mut wide = Vec::new();
    for e in entries.iter().filter(|e| !e.known && e.first) {
        let g = &groups[&e.shape];
        // Unique states and large, underrepresented state groups are
        // different bets. Neither can spend the whole budget by accident.
        if g.total == 1 {
            seeds.push((e.key, e.index));
        } else if g.firsts >= 256 && g.known * 32 < g.total {
            // A broad group with no prior use must not be crowded out by
            // a marginally larger group already represented by the seed.
            wide.push((
                g.known * 4096 / g.total,
                std::cmp::Reverse(g.firsts),
                e.key,
                e.index,
            ));
        }
    }
    seeds.sort_unstable();
    wide.sort_unstable();
    seeds
        .iter()
        .take(limit / 8)
        .map(|v| v.1)
        .chain(wide.iter().map(|v| v.3))
        .take(limit)
        .collect()
}

pub(super) fn select(
    rows: &[Listed],
    keys: &[String],
    plan: &Plan,
    drawn: &HashSet<String>,
    quad: &HashSet<String>,
    containers: &HashMap<String, StoredShader>,
    limit: usize,
) -> Vec<usize> {
    if limit == 0 {
        return vec![];
    }
    let mut seen = HashSet::new();
    let mut programs = HashSet::new();
    let mut entries = Vec::new();
    for (index, (row, key)) in rows.iter().zip(keys).enumerate() {
        if row.shaders.is_empty()
            || matches!(row.shaders.as_slice(), [("compute", _)])
            || !row.shaders.iter().all(|(_, h)| containers.contains_key(h))
            || !seen.insert(key.as_str())
        {
            continue;
        }
        let Some(described) = row.described() else {
            continue;
        };
        let mut hash = blake3::Hasher::new();
        for (stage, _) in &row.shaders {
            hash.update(stage.as_bytes());
            hash.update(&[0]);
        }
        hash.update(described.as_bytes());
        entries.push(Entry {
            index,
            key,
            shape: hash.finalize().as_bytes()[..16].try_into().unwrap(),
            first: programs.insert(row.shaders.as_slice()),
            known: plan.contains_key(key) || drawn.contains(key) || quad.contains(key),
        });
    }
    choose(&entries, limit.min(768))
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s32_no_repromotion_or_guessed_quad() {
        let mut v: Vec<_> = (0..300)
            .map(|index| Entry {
                index,
                key: "a",
                shape: [0; 16],
                first: true,
                known: index == 0,
            })
            .collect();
        v.push(Entry {
            index: 300,
            key: "s",
            shape: [1; 16],
            first: true,
            known: false,
        });
        v.push(Entry {
            index: 301,
            key: "z",
            shape: [0; 16],
            first: false,
            known: false,
        });
        let a = choose(&v, 32);
        assert_eq!(a.len(), 32);
        assert_eq!(a[0], 300);
        assert!(!a.contains(&0) && !a.contains(&301));
        v.reverse();
        assert_eq!(a, choose(&v, 32));
        assert!(choose(&v, 0).is_empty());
        for x in v.iter_mut().filter(|e| e.index < 11) {
            x.known = true;
        }
        assert_eq!(choose(&v, 32), vec![300]);
        assert!(!admit(0, None));
        assert!(admit(59999, Some((4 << 30, 5 << 30))));
        assert!(!admit(60000, Some((4 << 30, 5 << 30))));
        assert!(!admit(0, Some((4 << 30, 3 << 30))));
    }
    #[test]
    #[ignore = "private metadata only; no host or shader compilation"]
    fn s32_catalog() {
        use crate::pipeline::{blobs, created, make::resident};
        let p = std::path::PathBuf::from(std::env::var_os("S32_FIXTURE").unwrap());
        assert!(p.is_absolute() && p.ends_with("offline-plan"));
        blobs::use_pipeline_cache(p.clone());
        let rows = created::list();
        let inputs = created::containers();
        let keys: Vec<_> = rows.iter().map(Listed::key).collect();
        let read = |k: &str| std::fs::read_to_string(p.join(k)).unwrap();
        let mut plan = resident::parse(&read("resident.s3")).unwrap();
        for l in read("selection.tsv").lines() {
            let f: Vec<_> = l.split_whitespace().collect();
            if f[0] == "refill" {
                plan.entry(f[1].to_owned()).or_default().base = Some(0);
            }
        }
        let mut drawn: HashSet<String> = read("drawn-pipelines.txt")
            .lines()
            .map(str::to_owned)
            .collect();
        let quad = read("quad-pipelines.txt")
            .lines()
            .map(str::to_owned)
            .collect();
        for round in 0..3 {
            for limit in [96, 192, 384, 512, 640, 768] {
                let t = Instant::now();
                let extra = select(&rows, &keys, &plan, &drawn, &quad, &inputs, limit);
                assert_eq!(extra.len(), limit);
                let us = t.elapsed().as_micros();
                let mut unique = HashSet::new();
                let mut out = String::new();
                for i in extra {
                    assert!(
                        unique.insert(&keys[i])
                            && !plan.contains_key(&keys[i])
                            && !drawn.contains(&keys[i])
                            && !quad.contains(&keys[i])
                    );
                    out += &format!(
                        "{} {} {}\n",
                        keys[i],
                        i,
                        rows[i]
                            .shaders
                            .iter()
                            .map(|(_, h)| inputs[h].len())
                            .sum::<usize>()
                    );
                }
                println!(
                    "S32 SELECT {round} {} {} {} {us}",
                    rows.len(),
                    inputs.len(),
                    unique.len()
                );
                std::fs::write(p.join(format!("selected-{round}-{limit}.txt")), &out).unwrap();
                if limit == 768 {
                    std::fs::write(p.join(format!("selected-{round}.txt")), &out).unwrap();
                }
            }
            // Only AFTER projecting the current session, reveal its misses.
            drawn.extend(
                read(&format!("after-{round}.txt"))
                    .lines()
                    .map(str::to_owned),
            );
        }
    }
}
