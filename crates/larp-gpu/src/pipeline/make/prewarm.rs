//! Opt-in (`LARP_S02_PREWARM`) expected-delay pre-world warm-blob selector.
//!
//! Strictly causal: selects unseen `mesh + pixel` graphics pipelines belonging
//! to already-active fixed-function state shapes (`known >= MIN_ACTIVE_KNOWN`),
//! ranked by `(known / total) * total_bytes^2` (expected compile-delay avoided).
//!
//! Unlike `FRONTIER`, candidates run ONLY in a separate non-blocking pre-world
//! lane after menu release, stop immediately on world entry (zero in-world
//! translator interference), never retain resident D3D12 PSOs (warm-blob-only,
//! zero extra RAM), and are skipped undescribed on subsequent launches by the
//! warm manifest. Disabled by default so baseline `0175fa2` parity is preserved.

use super::{avail_memory_headroom, resident::Plan};
use crate::pipeline::created::{Listed, StoredShader};
use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};

const DEFAULT_CAP: usize = 640;
const MAX_CAP: usize = 1024;
const MIN_ACTIVE_KNOWN: usize = 10;
const MIN_HEADROOM_BYTES: u64 = 4 << 30;

static WORLD_ACTIVE: AtomicBool = AtomicBool::new(false);
static PREWARM_PENDING: AtomicU64 = AtomicU64::new(0);

fn parse_limit(raw: Option<&str>) -> usize {
    let Some(s) = raw else { return 0 };
    let v = s.trim().to_ascii_lowercase();
    if v.is_empty() || matches!(v.as_str(), "0" | "off" | "false" | "no") {
        return 0;
    }
    if matches!(v.as_str(), "1" | "on" | "true" | "preworld") {
        return DEFAULT_CAP;
    }
    v.parse::<usize>().ok().unwrap_or(0).min(MAX_CAP)
}

pub(super) fn limit() -> usize {
    static N: OnceLock<usize> = OnceLock::new();
    *N.get_or_init(|| parse_limit(std::env::var("LARP_S02_PREWARM").ok().as_deref()))
}

pub(super) fn enabled() -> bool {
    limit() > 0
}

pub(super) fn mark_world_active() {
    WORLD_ACTIVE.store(true, Ordering::Release);
}

pub(super) fn world_active() -> bool {
    WORLD_ACTIVE.load(Ordering::Acquire)
}

pub(super) fn set_pending(count: u64) {
    PREWARM_PENDING.store(count, Ordering::Release);
}

pub(super) fn has_pending() -> bool {
    PREWARM_PENDING.load(Ordering::Acquire) > 0
}

fn admit(world: bool, available: Option<(u64, u64)>) -> bool {
    !world && available.is_some_and(|(c, p)| c.min(p) >= MIN_HEADROOM_BYTES)
}

pub(super) fn room() -> bool {
    admit(world_active(), avail_memory_headroom())
}

#[derive(Default)]
struct ShapeStats {
    total: usize,
    known: usize,
}

#[derive(Clone)]
struct Candidate<'a> {
    index: usize,
    key: &'a str,
    shape: [u8; 16],
    total_bytes: u64,
    first: bool,
    known: bool,
    mesh_pixel: bool,
}

fn choose(entries: &[Candidate<'_>], limit: usize) -> Vec<usize> {
    if limit == 0 {
        return Vec::new();
    }
    let mut shapes: HashMap<[u8; 16], ShapeStats> = HashMap::new();
    for e in entries {
        let s = shapes.entry(e.shape).or_default();
        s.total += 1;
        s.known += usize::from(e.known);
    }
    let mut scored: Vec<(u128, &str, usize)> = Vec::new();
    for e in entries {
        if e.known || !e.first || !e.mesh_pixel || e.total_bytes == 0 {
            continue;
        }
        let s = &shapes[&e.shape];
        if s.known < MIN_ACTIVE_KNOWN || s.total == 0 {
            continue;
        }
        // Integer expected-delay proxy: (known / total) * total_bytes^2.
        let bytes = u128::from(e.total_bytes);
        let score = (s.known as u128)
            .saturating_mul(bytes)
            .saturating_mul(bytes)
            / (s.total as u128);
        scored.push((score, e.key, e.index));
    }
    scored.sort_unstable_by(|a, b| b.0.cmp(&a.0).then_with(|| a.1.cmp(b.1)).then_with(|| a.2.cmp(&b.2)));
    scored.into_iter().take(limit).map(|x| x.2).collect()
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
        return Vec::new();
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
        let total_bytes: u64 = row
            .shaders
            .iter()
            .map(|(_, h)| containers[h].len() as u64)
            .sum();
        let mesh_pixel = row.shaders.len() == 2
            && row.shaders.iter().any(|(s, _)| *s == "mesh")
            && row.shaders.iter().any(|(s, _)| *s == "pixel");
        entries.push(Candidate {
            index,
            key,
            shape: hash.finalize().as_bytes()[..16].try_into().unwrap(),
            total_bytes,
            first: programs.insert(row.shaders.as_slice()),
            known: plan.contains_key(key) || drawn.contains(key) || quad.contains(key),
            mesh_pixel,
        });
    }
    choose(&entries, limit.min(MAX_CAP))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn s02_prewarm_default_off_and_clamped() {
        assert_eq!(parse_limit(None), 0);
        assert_eq!(parse_limit(Some("")), 0);
        assert_eq!(parse_limit(Some("0")), 0);
        assert_eq!(parse_limit(Some("off")), 0);
        assert_eq!(parse_limit(Some("invalid")), 0);
        assert_eq!(parse_limit(Some("preworld")), DEFAULT_CAP);
        assert_eq!(parse_limit(Some("1")), DEFAULT_CAP);
        assert_eq!(parse_limit(Some("256")), 256);
        assert_eq!(parse_limit(Some("9999")), MAX_CAP);
    }

    #[test]
    fn s02_prewarm_expected_delay_ranking_and_guards() {
        let active = [1u8; 16];
        let inactive = [2u8; 16];
        let mut entries = Vec::new();
        // 12 known entries in `active` shape -> passes MIN_ACTIVE_KNOWN
        for i in 0..12 {
            entries.push(Candidate {
                index: i,
                key: "known",
                shape: active,
                total_bytes: 10_000,
                first: true,
                known: true,
                mesh_pixel: true,
            });
        }
        // Small unseen in active shape
        entries.push(Candidate {
            index: 100,
            key: "small",
            shape: active,
            total_bytes: 12_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });
        // Large unseen in active shape (must rank first!)
        entries.push(Candidate {
            index: 101,
            key: "large",
            shape: active,
            total_bytes: 40_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });
        // Duplicate shader program (`first = false`) must be excluded
        entries.push(Candidate {
            index: 102,
            key: "dup_prog",
            shape: active,
            total_bytes: 50_000,
            first: false,
            known: false,
            mesh_pixel: true,
        });
        // Non-mesh+pixel must be excluded
        entries.push(Candidate {
            index: 103,
            key: "vertex",
            shape: active,
            total_bytes: 50_000,
            first: true,
            known: false,
            mesh_pixel: false,
        });
        // Huge shader in inactive shape (0 known < MIN_ACTIVE_KNOWN) must be excluded
        entries.push(Candidate {
            index: 104,
            key: "cold_shape",
            shape: inactive,
            total_bytes: 60_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });

        let picked = choose(&entries, 8);
        assert_eq!(picked, vec![101, 100]);
        // Order-independence check
        entries.reverse();
        assert_eq!(choose(&entries, 8), vec![101, 100]);
        assert!(choose(&entries, 0).is_empty());

        // Admission guards: world active or < 4 GiB headroom blocks prewarm
        assert!(admit(false, Some((4 << 30, 4 << 30))));
        assert!(!admit(true, Some((8 << 30, 8 << 30))));
        assert!(!admit(false, Some((3 << 30, 8 << 30))));
        assert!(!admit(false, Some((8 << 30, 3 << 30))));
        assert!(!admit(false, None));
    }
}
