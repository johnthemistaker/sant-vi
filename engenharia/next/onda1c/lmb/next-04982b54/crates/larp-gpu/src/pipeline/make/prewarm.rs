//! Opt-in (`LARP_S02_PREWARM`, OFF by default) expected-delay pre-world warm-blob selector.
//!
//! Strictly causal: selects unseen `mesh + pixel` graphics pipelines belonging
//! to already-active fixed-function state shapes (`known >= MIN_ACTIVE_KNOWN`),
//! ranked deterministically by integer `(known * total_bytes^2) / total`.
//!
//! Operational boundaries (explicitly documented):
//! - Disabled by default (`0`) so baseline `0175fa2` / `ed6e329` behavior is unchanged.
//! - When enabled, mutually exclusive with `FRONTIER` in `resident::dispatch` so the
//!   two speculative queues never run simultaneously.
//! - Candidates run in a separate non-blocking pre-world lane after menu release
//!   (`WAITING` untouched -> no startup menu hold), drop finished D3D12 PSOs
//!   immediately (`TIER_PREWARM`, 0 retained PSOs), and are skipped undescribed
//!   on later launches by `warm-manifest`.
//! - On world entry (`wait_until_all_made`), all unstarted queued items are cancelled
//!   immediately. Any `CreateGraphicsPipelineState` already started by a worker
//!   before world entry cannot be preempted and completes asynchronously; while
//!   compiling, active workers still incur transient driver compiler working set
//!   (bounded by the 4 GiB headroom admission floor).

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

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Selected {
    pub index: usize,
    pub score: u128,
    pub total_bytes: u64,
    pub known: usize,
    pub total: usize,
}

fn choose_detailed(entries: &[Candidate<'_>], limit: usize) -> Vec<Selected> {
    if limit == 0 {
        return Vec::new();
    }
    let mut shapes: HashMap<[u8; 16], ShapeStats> = HashMap::new();
    for e in entries {
        let s = shapes.entry(e.shape).or_default();
        s.total += 1;
        s.known += usize::from(e.known);
    }
    let mut scored: Vec<(u128, &str, usize, u64, usize, usize)> = Vec::new();
    for e in entries {
        if e.known || !e.first || !e.mesh_pixel || e.total_bytes == 0 {
            continue;
        }
        let s = &shapes[&e.shape];
        if s.known < MIN_ACTIVE_KNOWN || s.total == 0 {
            continue;
        }
        // Integer expected-delay proxy: floor((known * total_bytes^2) / total).
        let bytes = u128::from(e.total_bytes);
        let score = (s.known as u128)
            .saturating_mul(bytes)
            .saturating_mul(bytes)
            / (s.total as u128);
        scored.push((score, e.key, e.index, e.total_bytes, s.known, s.total));
    }
    scored.sort_unstable_by(|a, b| {
        b.0.cmp(&a.0)
            .then_with(|| a.1.cmp(b.1))
            .then_with(|| a.2.cmp(&b.2))
    });
    scored
        .into_iter()
        .take(limit)
        .map(|(score, _, index, total_bytes, known, total)| Selected {
            index,
            score,
            total_bytes,
            known,
            total,
        })
        .collect()
}

pub(super) fn select_detailed(
    rows: &[Listed],
    keys: &[String],
    plan: &Plan,
    drawn: &HashSet<String>,
    quad: &HashSet<String>,
    containers: &HashMap<String, StoredShader>,
    limit: usize,
) -> Vec<Selected> {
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
    choose_detailed(&entries, limit.min(MAX_CAP))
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
    select_detailed(rows, keys, plan, drawn, quad, containers, limit)
        .into_iter()
        .map(|s| s.index)
        .collect()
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
        entries.push(Candidate {
            index: 100,
            key: "small",
            shape: active,
            total_bytes: 12_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });
        entries.push(Candidate {
            index: 101,
            key: "large",
            shape: active,
            total_bytes: 40_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });
        entries.push(Candidate {
            index: 102,
            key: "dup_prog",
            shape: active,
            total_bytes: 50_000,
            first: false,
            known: false,
            mesh_pixel: true,
        });
        entries.push(Candidate {
            index: 103,
            key: "vertex",
            shape: active,
            total_bytes: 50_000,
            first: true,
            known: false,
            mesh_pixel: false,
        });
        entries.push(Candidate {
            index: 104,
            key: "cold_shape",
            shape: inactive,
            total_bytes: 60_000,
            first: true,
            known: false,
            mesh_pixel: true,
        });

        let picked: Vec<usize> = choose_detailed(&entries, 8).into_iter().map(|s| s.index).collect();
        assert_eq!(picked, vec![101, 100]);
        entries.reverse();
        let rev: Vec<usize> = choose_detailed(&entries, 8).into_iter().map(|s| s.index).collect();
        assert_eq!(rev, vec![101, 100]);
        assert!(choose_detailed(&entries, 0).is_empty());

        assert!(admit(false, Some((4 << 30, 4 << 30))));
        assert!(!admit(true, Some((8 << 30, 8 << 30))));
        assert!(!admit(false, Some((3 << 30, 8 << 30))));
        assert!(!admit(false, Some((8 << 30, 3 << 30))));
        assert!(!admit(false, None));
    }

    /// Real-catalog single-startup timing breakdown (read, keys, single frontier 640,
    /// single prewarm 640) plus ordered key & cull/bake export for exact Rust-vs-replay
    /// equivalence auditing. Pure CPU metadata: no DXIL translation or GPU creation.
    #[test]
    #[ignore = "private metadata only; measures single startup and exports prewarm keys"]
    fn s02_catalog_startup_and_prewarm_equiv() {
        use crate::pipeline::{blobs, created, make::{frontier, resident}};
        use std::time::Instant;

        let dir = std::path::PathBuf::from(
            std::env::var_os("S02_CATALOG_DIR")
                .or_else(|| std::env::var_os("S32_FIXTURE"))
                .expect("set S02_CATALOG_DIR or S32_FIXTURE"),
        );
        assert!(dir.is_absolute());
        let t_read = Instant::now();
        blobs::use_pipeline_cache(dir.clone());
        let rows = created::list();
        let mut inputs = created::containers();
        let read_us = t_read.elapsed().as_micros();

        let t_keys = Instant::now();
        let keys: Vec<String> = rows.iter().map(Listed::key).collect();
        let keys_us = t_keys.elapsed().as_micros();

        let read_file = |k: &str| std::fs::read_to_string(dir.join(k)).unwrap();
        let mut plan = resident::parse(&read_file("resident.s3")).unwrap();
        if let Ok(sel_tsv) = std::fs::read_to_string(dir.join("selection.tsv")) {
            for l in sel_tsv.lines() {
                let f: Vec<_> = l.split_whitespace().collect();
                if f.first().copied() == Some("refill") && f.len() >= 2 {
                    plan.entry(f[1].to_owned()).or_default().base = Some(0);
                }
            }
        }
        let drawn: HashSet<String> = read_file("drawn-pipelines.txt")
            .lines()
            .filter(|l| !l.is_empty())
            .map(str::to_owned)
            .collect();
        let quad: HashSet<String> = read_file("quad-pipelines.txt")
            .lines()
            .filter(|l| !l.is_empty())
            .map(str::to_owned)
            .collect();

        let t_front = Instant::now();
        let front_sel = frontier::select(&rows, &keys, &plan, &drawn, &quad, &inputs, 640);
        let frontier_640_us = t_front.elapsed().as_micros();

        let t_pw = Instant::now();
        let pw_sel = select_detailed(&rows, &keys, &plan, &drawn, &quad, &inputs, 640);
        let prewarm_640_us = t_pw.elapsed().as_micros();

        let mut unique = HashSet::new();
        let mut cull_hits = 0usize;
        let mut bake_hits = 0usize;
        let mut tsv = String::from("rank\tindex\tkey\tscore\ttotal_bytes\tknown\ttotal\tcull\tbake\n");
        for (rank, s) in pw_sel.iter().enumerate() {
            let key = &keys[s.index];
            assert!(
                unique.insert(key.as_str())
                    && !plan.contains_key(key)
                    && !drawn.contains(key)
                    && !quad.contains(key),
                "prewarm selected duplicate or already-known key {key}"
            );
            let row = &rows[s.index];
            let shaders: Vec<_> = row
                .shaders
                .iter()
                .map(|(st, h)| inputs.get_mut(h).expect("checked").resolve(st))
                .collect();
            let is_cull = shaders.iter().any(|sh| sh.cull);
            let is_bake = shaders
                .iter()
                .any(|sh| crate::draw::BAKE_PIXEL_SHADERS.contains(&sh.hash.as_str()));
            cull_hits += usize::from(is_cull);
            bake_hits += usize::from(is_bake);
            tsv += &format!(
                "{rank}\t{}\t{key}\t{}\t{}\t{}\t{}\t{}\t{}\n",
                s.index, s.score, s.total_bytes, s.known, s.total, u8::from(is_cull), u8::from(is_bake)
            );
        }

        if let Some(out) = std::env::var_os("S02_PREWARM_OUT") {
            std::fs::write(out, &tsv).unwrap();
        }
        println!(
            "S02 STARTUP rows={} containers={} read_us={} keys_us={} frontier_640_n={} frontier_640_us={} prewarm_640_n={} prewarm_640_us={} cull_hits={} bake_hits={}",
            rows.len(),
            inputs.len(),
            read_us,
            keys_us,
            front_sel.len(),
            frontier_640_us,
            pw_sel.len(),
            prewarm_640_us,
            cull_hits,
            bake_hits
        );
    }
}
