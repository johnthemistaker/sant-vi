//! SMT-aware thread priority and soft CPU-set policy (`LARP_SMT_POLICY`).
//!
//! Reduces critical-path `READY` wait and SMT sibling IPC loss during the render
//! half by separating serial frame-critical threads (`PHASES`, `RENDER`) from
//! background helper threads.
//!
//! - Wired callers in this branch:
//!   - `PHASES` and `RENDER`: apply the policy when the thread enters its role.
//!     Restore the previous owner before another thread takes the role.
//!   - Background helpers use [`apply_background_thread`].
//!   - Audio threads use a dedicated policy for decode and mixing.
//! - Uses `SetThreadSelectedCpuSets` (Windows CPU-set placement constraints
//!   subject to process/thread hard affinity, existing CPU-set restrictions, core
//!   parking, and system reservation rules — NEVER calls `SetThreadAffinityMask`).
//! - Builds one canonical hardware partition from validated topology + initial
//!   process hard affinity mask (ignoring transient startup parking), intersects
//!   live assignments with current process affinity, thread hard affinity,
//!   existing explicit/process-default CPU sets, and unparked non-reserved CPU-set
//!   availability, and saves/restores any prior explicit thread CPU-set selection.
//! - The render and background policy defaults to `Prio` (priority tiering only).
//!   Use `LARP_SMT_POLICY=0` to disable that policy.

use std::cmp::Reverse;
use std::marker::PhantomData;
#[cfg(windows)]
use std::sync::Mutex;
use std::sync::OnceLock;
#[cfg(windows)]
use std::sync::atomic::{AtomicBool, Ordering};

/// Minimum physical cores required before applying CPU-set partitioning.
pub const MIN_PHYSICAL_CORES: usize = 6;

/// Minimum x64 record sizes for Windows topology APIs.
const LPI_HEADER_SIZE: usize = 8;
const LPI_CORE_MIN_SIZE: usize = 48;
const LPI_CACHE_MIN_SIZE: usize = 56;
const CPUSET_INFO_MIN_SIZE: usize = 32;

const RELATION_PROCESSOR_CORE: u32 = 0;
const RELATION_CACHE: u32 = 2;
const CPUSET_TYPE_INFO: u32 = 0;

/// Compile-time ABI proof that byte offsets match `windows-sys` x64 layouts.
#[cfg(windows)]
const _: () = {
    use std::mem::{offset_of, size_of};
    use windows_sys::Win32::System::SystemInformation::{
        CACHE_RELATIONSHIP, GROUP_AFFINITY, PROCESSOR_RELATIONSHIP, SYSTEM_CPU_SET_INFORMATION,
        SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX,
    };
    assert!(offset_of!(SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX, Relationship) == 0);
    assert!(offset_of!(SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX, Size) == 4);
    assert!(offset_of!(SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX, Anonymous) == LPI_HEADER_SIZE);
    assert!(offset_of!(PROCESSOR_RELATIONSHIP, EfficiencyClass) == 1);
    assert!(offset_of!(PROCESSOR_RELATIONSHIP, GroupCount) == 22);
    assert!(offset_of!(PROCESSOR_RELATIONSHIP, GroupMask) == 24);
    assert!(LPI_HEADER_SIZE + size_of::<PROCESSOR_RELATIONSHIP>() == LPI_CORE_MIN_SIZE);
    assert!(offset_of!(CACHE_RELATIONSHIP, Level) == 0);
    assert!(offset_of!(CACHE_RELATIONSHIP, CacheSize) == 4);
    assert!(offset_of!(CACHE_RELATIONSHIP, GroupCount) == 30);
    assert!(offset_of!(CACHE_RELATIONSHIP, Anonymous) == 32);
    assert!(LPI_HEADER_SIZE + size_of::<CACHE_RELATIONSHIP>() == LPI_CACHE_MIN_SIZE);
    assert!(size_of::<GROUP_AFFINITY>() == 16);
    assert!(size_of::<SYSTEM_CPU_SET_INFORMATION>() == CPUSET_INFO_MIN_SIZE);
};

/// Runtime mode controlled by `LARP_SMT_POLICY`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SmtPolicyMode {
    /// Disabled: zero priority or CPU-set changes.
    Off,
    /// Default: priority hints only (`ABOVE_NORMAL` for critical serial, `BELOW_NORMAL`
    /// for background helpers); never calls `SetThreadSelectedCpuSets`.
    Prio,
    /// Full SMT tiering: priority hints + `SetThreadSelectedCpuSets`.
    Full,
}

impl SmtPolicyMode {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Off => "off",
            Self::Prio => "prio",
            Self::Full => "on",
        }
    }
}

/// Parse `LARP_SMT_POLICY`. Returns `(mode, unrecognized)`.
///
/// Unset selects [`SmtPolicyMode::Prio`]. Empty selects [`SmtPolicyMode::Off`].
/// Unrecognized values fall back to [`SmtPolicyMode::Off`] with `unrecognized = true`.
#[must_use]
pub fn parse_smt_policy_mode(raw: Option<&str>) -> (SmtPolicyMode, bool) {
    let Some(val) = raw else {
        return (SmtPolicyMode::Prio, false);
    };
    match val.trim().to_ascii_lowercase().as_str() {
        "" | "0" | "off" | "false" | "no" => (SmtPolicyMode::Off, false),
        "prio" | "priority" => (SmtPolicyMode::Prio, false),
        "1" | "on" | "true" | "yes" | "full" => (SmtPolicyMode::Full, false),
        _ => (SmtPolicyMode::Off, true),
    }
}

/// Active `LARP_SMT_POLICY` mode, cached on first query.
pub fn mode() -> SmtPolicyMode {
    static MODE: OnceLock<SmtPolicyMode> = OnceLock::new();
    *MODE.get_or_init(|| {
        let raw = std::env::var("LARP_SMT_POLICY").ok();
        let (parsed, invalid) = parse_smt_policy_mode(raw.as_deref());
        if invalid {
            tracing::warn!(
                value = raw.as_deref().unwrap_or(""),
                "thread policy: unrecognized LARP_SMT_POLICY (expected 0/off, prio, 1/on); defaulting to off"
            );
        }
        parsed
    })
}

/// Scheduling role for a thread governed by `LARP_SMT_POLICY`.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ThreadRole {
    /// Serial render-phase driver (`PHASES`: `run_phases`, `enqueueing_lists`).
    CriticalPhases,
    /// Serial GPU submit thread (`RENDER`: `Host::submit`, `submit_begin`).
    CriticalRender,
    /// Background helper (`larp-opus`, `larp-dsp`, `larp-land`, `larp-relay`,
    /// `larp-xma`, `larp-ramtrim`).
    Background,
}

/// CPU-set placement result.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PlacementOutcome {
    /// CPU set was applied cleanly.
    Applied,
    /// Canonical tier currently has no unparked/unrestricted eligible LP; retry later.
    TemporarilyIneligible,
    /// Host topology permanently does not support CPU-set partitioning (`<6` cores, flat, multi-group).
    Unsupported,
    /// Transient Win32 query or setter API failure.
    ApiError,
}

/// Saved thread CPU-set selection captured before installing a policy selection.
#[cfg_attr(not(windows), allow(dead_code))]
#[derive(Clone, Debug, PartialEq, Eq)]
enum PriorCpuSet {
    /// Thread inherited the process default (`GetThreadSelectedCpuSets` returned 0 IDs).
    Inherited,
    /// Thread previously had an explicit CPU-set selection that must be restored on relinquish.
    Explicit(Vec<u32>),
}

#[cfg_attr(not(windows), allow(dead_code))]
struct CpuSetSelection {
    prior: PriorCpuSet,
    ids: Vec<u32>,
}

/// Discovered physical core within the process primary processor group.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PhysicalCore {
    /// Windows `EfficiencyClass` (higher = faster core class, e.g. P-cores > E-cores).
    pub efficiency_class: u8,
    /// L3 cache domain ID (`0..N`) grouping cores sharing an L3 / CCD.
    pub l3_domain: u8,
    /// L3 cache size in bytes (`0` when unavailable).
    pub l3_size: u64,
    /// Logical processor indices (`0..64`) on this physical core; index 0 is primary,
    /// indices `1..` are SMT siblings.
    pub lps: Vec<u8>,
}

/// Topology family chosen by [`SmtPlan::from_cores`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SmtTopologyKind {
    /// Heterogeneous P+E (or Zen5 + Zen5c): critical on P-core primary threads
    /// within one L3 domain, with background on E-cores.
    Hybrid,
    /// Multi-CCD (12C/16C dual-CCD Ryzen / X3D): critical on best-L3 eligible CCD
    /// on alternating cores, with background on secondary CCDs.
    MultiCcd,
    /// Single-CCD SMT (8C/16T 9850X3D, 6C/12T): critical on primary threads of
    /// alternating cores, with background on sibling threads of the last two cores.
    SingleCcdSmt,
}

impl SmtTopologyKind {
    #[must_use]
    pub fn as_str(self) -> &'static str {
        match self {
            Self::Hybrid => "hybrid",
            Self::MultiCcd => "multi-ccd",
            Self::SingleCcdSmt => "single-ccd-smt",
        }
    }
}

/// Canonical process-wide CPU-set placement plan derived once from validated
/// hardware topology + initial process hard affinity mask (ignoring transient
/// startup core parking).
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct SmtPlan {
    pub kind: SmtTopologyKind,
    pub physical_cores: usize,
    pub logical_processors: usize,
    /// Primary threads of alternating cores, starting at core 0 in the chosen domain.
    pub critical_phases_lps: Vec<u8>,
    /// Primary threads of alternating cores, starting at core 1 in the chosen domain.
    pub critical_render_lps: Vec<u8>,
    /// Preferred logical processor(s) for background helpers (disjoint from critical cores).
    pub background_lps: Vec<u8>,
}

fn pick_best_l3_domain<'a>(
    candidates: &[&'a PhysicalCore],
    min_cores: usize,
) -> Option<(u8, Vec<&'a PhysicalCore>)> {
    let mut domains: Vec<u8> = candidates
        .iter()
        .filter(|c| c.l3_size > 0)
        .map(|c| c.l3_domain)
        .collect();
    domains.sort_unstable();
    domains.dedup();

    let mut best: Option<(u8, (u64, usize, Reverse<u8>), Vec<&'a PhysicalCore>)> = None;
    for dom in domains {
        let mut group: Vec<&'a PhysicalCore> = candidates
            .iter()
            .copied()
            .filter(|c| c.l3_size > 0 && c.l3_domain == dom)
            .collect();
        if group.len() < min_cores {
            continue;
        }
        group.sort_by_key(|c| c.lps[0]);
        let size = group.iter().map(|c| c.l3_size).max().unwrap_or(0);
        let key = (size, group.len(), Reverse(group[0].lps[0]));
        if best.as_ref().is_none_or(|b| key > b.1) {
            best = Some((dom, key, group));
        }
    }
    best.map(|(dom, _, group)| (dom, group))
}

fn primary_threads<'a>(cores: impl Iterator<Item = &'a PhysicalCore>, offset: usize) -> Vec<u8> {
    cores
        .skip(offset)
        .step_by(2)
        .map(|core| core.lps[0])
        .collect()
}

impl SmtPlan {
    /// Build a canonical CPU-set tiering plan from discovered physical cores,
    /// constrained to `initial_process_mask` (hard process affinity, NOT startup parking).
    #[must_use]
    pub fn from_cores(raw_cores: &[PhysicalCore], initial_process_mask: u64) -> Option<Self> {
        let mut cores: Vec<PhysicalCore> = raw_cores
            .iter()
            .filter_map(|c| {
                let mut lps: Vec<u8> = c
                    .lps
                    .iter()
                    .copied()
                    .filter(|&lp| lp < 64 && (initial_process_mask & (1u64 << lp)) != 0)
                    .collect();
                lps.sort_unstable();
                lps.dedup();
                if lps.is_empty() {
                    None
                } else {
                    Some(PhysicalCore {
                        efficiency_class: c.efficiency_class,
                        l3_domain: c.l3_domain,
                        l3_size: c.l3_size,
                        lps,
                    })
                }
            })
            .collect();

        if cores.len() < MIN_PHYSICAL_CORES {
            return None;
        }

        let physical_cores = cores.len();
        let logical_processors: usize = cores.iter().map(|c| c.lps.len()).sum();

        let has_smt = cores.iter().any(|c| c.lps.len() >= 2);
        let max_eff = cores.iter().map(|c| c.efficiency_class).max().unwrap_or(0);
        let min_eff = cores.iter().map(|c| c.efficiency_class).min().unwrap_or(0);
        let has_hybrid = max_eff != min_eff;

        let mut l3_domains: Vec<u8> = cores.iter().map(|c| c.l3_domain).collect();
        l3_domains.sort_unstable();
        l3_domains.dedup();
        let has_multi_ccd = l3_domains.len() > 1;

        if !has_smt && !has_hybrid && !has_multi_ccd {
            return None;
        }

        if has_hybrid {
            let p_cores: Vec<&PhysicalCore> = cores
                .iter()
                .filter(|c| c.efficiency_class == max_eff)
                .collect();
            let mut e_cores: Vec<&PhysicalCore> = cores
                .iter()
                .filter(|c| c.efficiency_class < max_eff)
                .collect();
            e_cores.sort_by_key(|c| c.lps[0]);

            let (_, primary_p) = pick_best_l3_domain(&p_cores, 2)?;
            let background_lps: Vec<u8> =
                e_cores.iter().flat_map(|c| c.lps.iter().copied()).collect();
            if background_lps.is_empty() {
                return None;
            }
            return Some(Self {
                kind: SmtTopologyKind::Hybrid,
                physical_cores,
                logical_processors,
                critical_phases_lps: primary_threads(primary_p.iter().copied(), 0),
                critical_render_lps: primary_threads(primary_p.iter().copied(), 1),
                background_lps,
            });
        }

        if !cores.iter().all(|core| core.l3_size > 0) {
            return None;
        }
        if has_multi_ccd {
            let all_refs: Vec<&PhysicalCore> = cores.iter().collect();
            let (chosen_dom, primary_cores) = pick_best_l3_domain(&all_refs, 4)?;
            let mut secondary_cores: Vec<&PhysicalCore> =
                cores.iter().filter(|c| c.l3_domain != chosen_dom).collect();
            secondary_cores.sort_by_key(|c| c.lps[0]);

            let background_lps: Vec<u8> = secondary_cores
                .iter()
                .flat_map(|c| c.lps.iter().copied())
                .collect();
            if background_lps.is_empty() {
                return None;
            }
            return Some(Self {
                kind: SmtTopologyKind::MultiCcd,
                physical_cores,
                logical_processors,
                critical_phases_lps: primary_threads(primary_cores.iter().copied(), 0),
                critical_render_lps: primary_threads(primary_cores.iter().copied(), 1),
                background_lps,
            });
        }

        if !has_smt {
            return None;
        }
        cores.sort_by_key(|c| c.lps[0]);
        let non_critical = &cores[2..];
        let smt_non_critical: Vec<&PhysicalCore> =
            non_critical.iter().filter(|c| c.lps.len() >= 2).collect();
        let mut background_lps: Vec<u8> = if !smt_non_critical.is_empty() {
            let take_from = smt_non_critical.len().saturating_sub(2);
            smt_non_critical[take_from..]
                .iter()
                .flat_map(|c| c.lps[1..].iter().copied())
                .collect()
        } else {
            let take_from = non_critical.len().saturating_sub(2);
            non_critical[take_from..]
                .iter()
                .flat_map(|c| c.lps.iter().copied())
                .collect()
        };
        background_lps.sort_unstable();
        background_lps.dedup();
        if background_lps.is_empty() {
            return None;
        }

        // Keep the two serial roles on separate physical cores, with a
        // second eligible core per role on 6C+ SMT hosts. Leave complete
        // background cores out of both sets.
        let critical_cores: Vec<_> = cores
            .iter()
            .filter(|core| !core.lps.iter().any(|lp| background_lps.contains(lp)))
            .collect();
        Some(Self {
            kind: SmtTopologyKind::SingleCcdSmt,
            physical_cores,
            logical_processors,
            critical_phases_lps: primary_threads(critical_cores.iter().copied(), 0),
            critical_render_lps: primary_threads(critical_cores.iter().copied(), 1),
            background_lps,
        })
    }

    #[must_use]
    pub fn lps_for(&self, role: ThreadRole) -> &[u8] {
        match role {
            ThreadRole::CriticalPhases => &self.critical_phases_lps,
            ThreadRole::CriticalRender => &self.critical_render_lps,
            ThreadRole::Background => &self.background_lps,
        }
    }
}

/// Intersect a role's assigned LPs from the single canonical [`SmtPlan`] with
/// `live_eligible_mask = proc_mask & thread_mask & unparked_available_mask & existing_cpuset_mask`.
#[must_use]
pub fn filter_lps_for_live_eligibility(
    plan: &SmtPlan,
    role: ThreadRole,
    live_eligible_mask: u64,
) -> Vec<u8> {
    plan.lps_for(role)
        .iter()
        .copied()
        .filter(|&lp| lp < 64 && (live_eligible_mask & (1u64 << lp)) != 0)
        .collect()
}

/// Convert a set of existing Windows CPU-set IDs (from `GetThreadSelectedCpuSets`
/// or `GetProcessDefaultCpuSets`) to a group-0 LP bitmask using `inventory`.
#[must_use]
pub fn cpuset_ids_to_lp_mask(cpuset_ids: &[u32], inventory: &CpuSetInventory) -> u64 {
    let mut mask = 0u64;
    for (lp, &id) in inventory.ids.iter().enumerate() {
        if id != 0 && cpuset_ids.contains(&id) {
            mask |= 1u64 << lp;
        }
    }
    mask
}

/// Convert raw `(efficiency_class, lp_mask)` core entries and `(l3_size, lp_mask)`
/// L3 cache entries into validated [`PhysicalCore`] descriptors.
#[must_use]
pub fn build_cores_from_masks(
    core_entries: &[(u8, u64)],
    l3_caches: &[(u64, u64)],
) -> Option<Vec<PhysicalCore>> {
    if core_entries.is_empty() {
        return None;
    }

    let mut seen_core_lps = 0u64;
    for &(_, mask) in core_entries {
        if mask == 0 || (seen_core_lps & mask) != 0 {
            return None;
        }
        seen_core_lps |= mask;
    }

    let mut domains: Vec<(u64, u64)> = l3_caches
        .iter()
        .copied()
        .filter(|&(size, mask)| size > 0 && mask != 0)
        .collect();
    domains.sort_by_key(|&(size, mask)| (mask.trailing_zeros(), mask, Reverse(size)));
    let mut unique_domains: Vec<(u64, u64)> = Vec::new();
    for (size, mask) in domains {
        if let Some(existing) = unique_domains.iter().find(|(_, m)| *m == mask) {
            if existing.0 != size {
                return None;
            }
            continue;
        }
        if unique_domains.iter().any(|(_, m)| (*m & mask) != 0) {
            return None;
        }
        unique_domains.push((size, mask));
    }
    if unique_domains.is_empty() || unique_domains.len() > usize::from(u8::MAX) + 1 {
        return None;
    }

    let mut out = Vec::with_capacity(core_entries.len());
    for &(eff, mask) in core_entries {
        let mut matched: Option<(u8, u64)> = None;
        for (idx, &(size, cmask)) in unique_domains.iter().enumerate() {
            let overlap = cmask & mask;
            if overlap == 0 {
                continue;
            }
            if overlap != mask || matched.is_some() {
                return None;
            }
            matched = Some((idx as u8, size));
        }
        // A separate low-power island may have no L3 record. Such cores
        // remain eligible for background placement on a hybrid host.
        let (l3_domain, l3_size) = matched.unwrap_or((0, 0));

        let mut lps = Vec::new();
        let mut rem = mask;
        while rem != 0 {
            let bit = rem.trailing_zeros() as u8;
            lps.push(bit);
            rem &= rem - 1;
        }
        out.push(PhysicalCore {
            efficiency_class: eff,
            l3_domain,
            l3_size,
            lps,
        });
    }
    Some(out)
}

/// Parse a raw `GetLogicalProcessorInformationEx(RelationProcessorCore)` byte stream.
#[must_use]
pub fn parse_lpi_core_records(bytes: &[u8], primary_group: u16) -> Option<Vec<(u8, u64)>> {
    let mut out = Vec::new();
    let mut off = 0usize;
    while off < bytes.len() {
        let end_hdr = off.checked_add(LPI_HEADER_SIZE)?;
        if end_hdr > bytes.len() {
            return None;
        }
        let rel = u32::from_le_bytes(bytes[off..off + 4].try_into().ok()?);
        let size = u32::from_le_bytes(bytes[off + 4..off + 8].try_into().ok()?) as usize;
        if size < LPI_HEADER_SIZE {
            return None;
        }
        let next = off.checked_add(size)?;
        if next > bytes.len() {
            return None;
        }
        if rel == RELATION_PROCESSOR_CORE {
            if size < LPI_CORE_MIN_SIZE {
                return None;
            }
            let eff = bytes[off + 9];
            let group_count =
                u16::from_le_bytes(bytes[off + 30..off + 32].try_into().ok()?) as usize;
            let needed = 32usize.checked_add(16usize.checked_mul(group_count.max(1))?)?;
            if size < needed || group_count != 1 {
                return None;
            }
            let mask = u64::from_le_bytes(bytes[off + 32..off + 40].try_into().ok()?);
            let group = u16::from_le_bytes(bytes[off + 40..off + 42].try_into().ok()?);
            if group != primary_group {
                return None;
            }
            out.push((eff, mask));
        }
        off = next;
    }
    (!out.is_empty()).then_some(out)
}

/// Parse a raw `GetLogicalProcessorInformationEx(RelationCache)` byte stream.
#[must_use]
pub fn parse_lpi_l3_cache_records(bytes: &[u8], primary_group: u16) -> Option<Vec<(u64, u64)>> {
    let mut out = Vec::new();
    let mut off = 0usize;
    while off < bytes.len() {
        let end_hdr = off.checked_add(LPI_HEADER_SIZE)?;
        if end_hdr > bytes.len() {
            return None;
        }
        let rel = u32::from_le_bytes(bytes[off..off + 4].try_into().ok()?);
        let size = u32::from_le_bytes(bytes[off + 4..off + 8].try_into().ok()?) as usize;
        if size < LPI_HEADER_SIZE {
            return None;
        }
        let next = off.checked_add(size)?;
        if next > bytes.len() {
            return None;
        }
        if rel == RELATION_CACHE {
            if size < LPI_CACHE_MIN_SIZE {
                return None;
            }
            let group_count =
                u16::from_le_bytes(bytes[off + 38..off + 40].try_into().ok()?) as usize;
            let needed = 40usize.checked_add(16usize.checked_mul(group_count.max(1))?)?;
            if size < needed {
                return None;
            }
            let level = bytes[off + 8];
            let cache_size = u32::from_le_bytes(bytes[off + 12..off + 16].try_into().ok()?);
            let mask = u64::from_le_bytes(bytes[off + 40..off + 48].try_into().ok()?);
            let group = u16::from_le_bytes(bytes[off + 48..off + 50].try_into().ok()?);
            if level == 3 && group_count <= 1 && group == primary_group && mask != 0 {
                out.push((u64::from(cache_size), mask));
            }
        }
        off = next;
    }
    Some(out)
}

/// Parsed CPU-set inventory for the primary processor group.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct CpuSetInventory {
    /// CPU-set IDs including parked processors, excluding other processes' reservations.
    available_ids: [u32; 64],
    /// CPU Set ID per group-0 LP (`0` if absent, parked, or reserved for another process).
    pub ids: [u32; 64],
    /// Bitmask of LPs that are unparked and not reserved to another process.
    pub eligible_mask: u64,
    /// Bitmask of LPs currently reported with the Windows `Parked` flag (`bit 0`).
    pub parked_mask: u64,
}

/// Parse a raw `GetSystemCpuSetInformation` byte stream for `primary_group`.
///
/// Rejects truncated/malformed streams, duplicate LP mappings, and duplicate
/// CPU-set IDs within `primary_group` BEFORE applying parked/reservation filters.
#[must_use]
pub fn parse_cpuset_records(bytes: &[u8], primary_group: u16) -> Option<CpuSetInventory> {
    let mut ids = [0u32; 64];
    let mut available_ids = [0u32; 64];
    let mut seen_lp_mask = 0u64;
    let mut seen_ids = [0u32; 64];
    let mut seen_id_count = 0usize;
    let mut eligible_mask = 0u64;
    let mut parked_mask = 0u64;
    let mut off = 0usize;
    while off < bytes.len() {
        let end_hdr = off.checked_add(8)?;
        if end_hdr > bytes.len() {
            return None;
        }
        let size = u32::from_le_bytes(bytes[off..off + 4].try_into().ok()?) as usize;
        let kind = u32::from_le_bytes(bytes[off + 4..off + 8].try_into().ok()?);
        if size < 8 {
            return None;
        }
        let next = off.checked_add(size)?;
        if next > bytes.len() {
            return None;
        }
        if kind == CPUSET_TYPE_INFO {
            if size < CPUSET_INFO_MIN_SIZE {
                return None;
            }
            let id = u32::from_le_bytes(bytes[off + 8..off + 12].try_into().ok()?);
            let group = u16::from_le_bytes(bytes[off + 12..off + 14].try_into().ok()?);
            let lp = bytes[off + 14] as usize;
            let all_flags = bytes[off + 19];
            if group == primary_group && lp < 64 && id != 0 {
                let bit = 1u64 << lp;
                if (seen_lp_mask & bit) != 0 || seen_ids[..seen_id_count].contains(&id) {
                    return None;
                }
                seen_lp_mask |= bit;
                seen_ids[seen_id_count] = id;
                seen_id_count += 1;

                // Bit 0 = Parked, Bit 1 = Allocated, Bit 2 = AllocatedToTargetProcess.
                let parked = (all_flags & 0x01) != 0;
                let allocated = (all_flags & 0x02) != 0;
                let allocated_to_target = (all_flags & 0x04) != 0;
                let reserved_for_other = allocated && !allocated_to_target;
                if !reserved_for_other {
                    available_ids[lp] = id;
                }
                if parked {
                    parked_mask |= bit;
                } else if !reserved_for_other {
                    ids[lp] = id;
                    eligible_mask |= bit;
                }
            }
        }
        off = next;
    }
    (seen_lp_mask != 0).then_some(CpuSetInventory {
        available_ids,
        ids,
        eligible_mask,
        parked_mask,
    })
}

#[cfg(windows)]
#[derive(Default)]
struct CriticalOwners {
    phases: Option<CriticalOwner>,
    render: Option<CriticalOwner>,
    active_phases: u32,
}

#[cfg(windows)]
static CRITICAL_OWNERS: Mutex<CriticalOwners> = Mutex::new(CriticalOwners {
    phases: None,
    render: None,
    active_phases: 0,
});

#[cfg(windows)]
struct CriticalOwner {
    thread: usize,
    tid: u32,
    prior_priority: Option<i32>,
    prior_cpu_set: Option<CpuSetSelection>,
    next_placement_check: std::time::Instant,
    retry_restore_at: Option<std::time::Instant>,
}

#[cfg(windows)]
impl Drop for CriticalOwner {
    fn drop(&mut self) {
        close_handle(self.thread);
    }
}

#[cfg(windows)]
impl CriticalOwner {
    fn restore(&mut self) -> bool {
        use windows_sys::Win32::System::Threading::{
            GetThreadPriority, SetThreadPriority, THREAD_PRIORITY_ABOVE_NORMAL,
        };

        if poll_handle_signaled(self.thread) {
            return true;
        }
        if self
            .retry_restore_at
            .is_some_and(|retry| std::time::Instant::now() < retry)
        {
            return false;
        }
        if let Some(prior) = self.prior_cpu_set.as_ref() {
            if !restore_owned_cpuset(self.thread as _, prior) {
                self.retry_restore_at =
                    Some(std::time::Instant::now() + std::time::Duration::from_secs(1));
                tracing::warn!("thread policy: could not restore critical CPU sets");
                return false;
            }
            self.prior_cpu_set = None;
        }
        if let Some(prior) = self.prior_priority
            && unsafe { GetThreadPriority(self.thread as _) } == THREAD_PRIORITY_ABOVE_NORMAL
            && unsafe { SetThreadPriority(self.thread as _, prior) } == 0
        {
            self.retry_restore_at =
                Some(std::time::Instant::now() + std::time::Duration::from_secs(1));
            tracing::warn!("thread policy: could not restore critical thread priority");
            return false;
        }
        true
    }

    fn is_current(&self, tid: u32) -> bool {
        self.tid == tid && !poll_handle_signaled(self.thread)
    }
}

#[cfg(windows)]
fn release_owner(owner: &mut Option<CriticalOwner>) -> bool {
    if owner.as_mut().is_some_and(|owner| !owner.restore()) {
        return false;
    }
    *owner = None;
    true
}

#[cfg(windows)]
fn claim_critical_role(
    owner: &mut Option<CriticalOwner>,
    tid: u32,
    role: ThreadRole,
    name: &str,
    full: bool,
) {
    use windows_sys::Win32::System::Threading::{
        GetCurrentThread, GetThreadPriority, SetThreadPriority, THREAD_PRIORITY_ABOVE_NORMAL,
        THREAD_QUERY_LIMITED_INFORMATION, THREAD_SET_INFORMATION, THREAD_SET_LIMITED_INFORMATION,
    };

    let now = std::time::Instant::now();
    if let Some(existing) = owner.as_mut().filter(|owner| owner.is_current(tid)) {
        if full && now >= existing.next_placement_check {
            existing.next_placement_check = now + std::time::Duration::from_secs(1);
            existing.prior_cpu_set =
                refresh_critical_placement(role, name, existing.prior_cpu_set.take());
        }
        return;
    }
    if !release_owner(owner) {
        return;
    }
    let Some(thread) = duplicate_current_thread_handle(
        THREAD_QUERY_LIMITED_INFORMATION
            | THREAD_SET_INFORMATION
            | THREAD_SET_LIMITED_INFORMATION
            | 0x0010_0000,
    ) else {
        return;
    };
    let current = unsafe { GetCurrentThread() };
    let priority = unsafe { GetThreadPriority(current) };
    let prior_priority = (priority < THREAD_PRIORITY_ABOVE_NORMAL
        && unsafe { SetThreadPriority(current, THREAD_PRIORITY_ABOVE_NORMAL) } != 0)
        .then_some(priority);
    let prior_cpu_set = if full {
        apply_cpuset_platform(role, name, None).1
    } else {
        None
    };
    *owner = Some(CriticalOwner {
        thread,
        tid,
        prior_priority,
        prior_cpu_set,
        next_placement_check: now + std::time::Duration::from_secs(1),
        retry_restore_at: None,
    });
}

pub(crate) fn enter_critical_phases_thread() {
    #[cfg(windows)]
    {
        let mode = effective_mode();
        if mode == SmtPolicyMode::Off {
            return;
        }
        let tid = unsafe { windows_sys::Win32::System::Threading::GetCurrentThreadId() };
        let mut owners = CRITICAL_OWNERS.lock().unwrap_or_else(|e| e.into_inner());
        if owners.active_phases != 0 {
            if owners
                .phases
                .as_ref()
                .is_some_and(|owner| !poll_handle_signaled(owner.thread))
            {
                return;
            }
            owners.active_phases = 0;
        }
        if owners
            .render
            .as_ref()
            .is_some_and(|owner| owner.is_current(tid))
        {
            if !release_owner(&mut owners.phases) {
                return;
            }
            owners.phases = owners.render.take();
            if let Some(owner) = &mut owners.phases {
                owner.next_placement_check = std::time::Instant::now();
            }
        }
        claim_critical_role(
            &mut owners.phases,
            tid,
            ThreadRole::CriticalPhases,
            "PHASES",
            mode == SmtPolicyMode::Full,
        );
        if owners
            .phases
            .as_ref()
            .is_some_and(|owner| owner.is_current(tid))
        {
            owners.active_phases = tid;
        }
    }
}

pub(crate) fn exit_critical_phases_thread() {
    #[cfg(windows)]
    if effective_mode() != SmtPolicyMode::Off {
        let tid = unsafe { windows_sys::Win32::System::Threading::GetCurrentThreadId() };
        let mut owners = CRITICAL_OWNERS.lock().unwrap_or_else(|e| e.into_inner());
        if owners.active_phases == tid {
            owners.active_phases = 0;
        }
    }
}

pub(crate) fn enter_critical_render_thread() {
    #[cfg(windows)]
    {
        let mode = effective_mode();
        if mode == SmtPolicyMode::Off {
            return;
        }
        let tid = unsafe { windows_sys::Win32::System::Threading::GetCurrentThreadId() };
        let mut owners = CRITICAL_OWNERS.lock().unwrap_or_else(|e| e.into_inner());
        if owners
            .phases
            .as_ref()
            .is_some_and(|owner| owner.is_current(tid))
        {
            // A combined driver keeps the PHASES assignment. The next
            // independent submitter can still claim RENDER.
            release_owner(&mut owners.render);
            return;
        }
        claim_critical_role(
            &mut owners.render,
            tid,
            ThreadRole::CriticalRender,
            "RENDER",
            mode == SmtPolicyMode::Full,
        );
    }
}

/// Scoped background CPU-set selection. Drop the guard after processing one
/// item, before waiting for more work. The guard belongs to the calling thread.
pub struct BackgroundThreadPolicy {
    prior: Option<CpuSetSelection>,
    prior_priority: Option<i32>,
    _thread_local: PhantomData<*mut ()>,
}

impl Drop for BackgroundThreadPolicy {
    fn drop(&mut self) {
        if let Some(prior) = &self.prior
            && !restore_prior_cpuset(prior)
        {
            tracing::warn!("thread policy: could not restore background CPU sets");
        }
        restore_background_priority(self.prior_priority);
    }
}

/// Apply the background tier for jobs that start inside `run_phases`.
/// Bind the returned guard for the duration of the work item:
/// `let _policy = larp_core::thread_policy::apply_background_thread("larp-land");`.
pub fn apply_background_thread(name: &str) -> BackgroundThreadPolicy {
    let mode = effective_mode();
    let render_job = mode != SmtPolicyMode::Off && crate::phase::in_run_phases();
    let prior_priority = if render_job {
        enter_background_priority()
    } else {
        None
    };
    let prior = if render_job && mode == SmtPolicyMode::Full {
        apply_cpuset_platform(ThreadRole::Background, name, None).1
    } else {
        None
    };
    BackgroundThreadPolicy {
        prior,
        prior_priority,
        _thread_local: PhantomData,
    }
}

/// Audio placement is independent of render-phase scheduling.
#[cfg(any(windows, test))]
#[derive(Clone, Copy, Debug)]
pub enum AudioThread {
    Xma,
    OpusDsp,
    Mixer,
}

#[cfg(any(windows, test))]
#[derive(Default)]
struct AudioTopology {
    physical_cores: usize,
    hybrid: bool,
    p_lps: Vec<u8>,
    ring_e_lps: Vec<u8>,
}

#[cfg(any(windows, test))]
impl AudioTopology {
    fn from_cores(cores: &[PhysicalCore], process_mask: u64) -> Self {
        let Some(max_eff) = cores.iter().map(|c| c.efficiency_class).max() else {
            return Self::default();
        };
        let mut topology = Self {
            hybrid: cores.iter().any(|c| c.efficiency_class < max_eff),
            ..Self::default()
        };
        for core in cores {
            let lps = core.lps.iter().copied().filter(|&lp| process_mask & (1u64 << lp) != 0);
            if lps.clone().next().is_none() {
                continue;
            }
            topology.physical_cores += 1;
            if !topology.hybrid {
                continue;
            }
            if core.efficiency_class == max_eff {
                topology.p_lps.extend(lps);
            } else if core.l3_size > 0 && cores.iter().any(|p| {
                p.efficiency_class == max_eff && p.l3_size > 0 && p.l3_domain == core.l3_domain
            }) {
                // Ring E-cores share an L3 with P-cores. The low-power island does not.
                topology.ring_e_lps.extend(lps);
            }
        }
        topology
    }

    fn worker_priority(&self) -> i32 {
        if !self.hybrid && (1..=6).contains(&self.physical_cores) { 2 } else { 1 }
    }

    fn candidates(&self, role: AudioThread) -> impl Iterator<Item = u8> + '_ {
        let prefer_ring = match role {
            AudioThread::Xma => 4,
            AudioThread::OpusDsp => 1,
            AudioThread::Mixer => usize::MAX,
        };
        let p_lps = if self.ring_e_lps.len() >= prefer_ring { &[] } else { self.p_lps.as_slice() };
        self.ring_e_lps.iter().chain(p_lps).copied()
    }
}

/// Raise an Opus or DSP worker to its steady-state priority and select its CPU sets.
#[cfg(windows)]
pub fn start_audio_worker(name: &str) {
    use windows_sys::Win32::System::Threading::{GetCurrentThread, SetThreadPriority};
    let priority = match canonical_policy() {
        CanonicalLookup::Ready(c) => c.audio.worker_priority(),
        _ => 1,
    };
    // SAFETY: this thread's own pseudo-handle.
    let thread = unsafe { GetCurrentThread() };
    if unsafe { SetThreadPriority(thread, priority) } == 0 {
        tracing::warn!(thread = name, priority, "could not raise audio worker priority");
    }
    place_audio_thread(thread, AudioThread::OpusDsp, name);
}

/// Assign a hybrid CPU set for an audio thread for its lifetime.
#[cfg(windows)]
pub fn place_audio_thread(
    thread: windows_sys::Win32::Foundation::HANDLE,
    role: AudioThread,
    name: &str,
) {
    let CanonicalLookup::Ready(canon) = canonical_policy() else { return };
    let candidates: Vec<_> = canon.audio.candidates(role).collect();
    if candidates.is_empty() {
        return;
    }
    let (outcome, _) = select_cpu_sets(canon.primary_group, thread, &candidates, name, None, true);
    if outcome == PlacementOutcome::TemporarilyIneligible && candidates.len() == canon.audio.ring_e_lps.len() {
        let fallback: Vec<_> = canon.audio.candidates(AudioThread::Mixer).collect();
        select_cpu_sets(canon.primary_group, thread, &fallback, name, None, true);
    }
}

#[cfg(windows)]
struct CanonicalPolicy {
    primary_group: u16,
    plan: Option<SmtPlan>,
    audio: AudioTopology,
}

#[cfg(windows)]
enum CanonicalLookup {
    Ready(&'static CanonicalPolicy),
    Unsupported,
    TransientError,
}

/// Return the single canonical process-wide plan (populated once in `Full` mode).
#[must_use]
pub fn plan() -> Option<&'static SmtPlan> {
    if mode() != SmtPolicyMode::Full {
        return None;
    }
    #[cfg(windows)]
    {
        match canonical_policy() {
            CanonicalLookup::Ready(c) => c.plan.as_ref(),
            CanonicalLookup::Unsupported | CanonicalLookup::TransientError => None,
        }
    }
    #[cfg(not(windows))]
    {
        None
    }
}

fn effective_mode() -> SmtPolicyMode {
    match mode() {
        SmtPolicyMode::Full if plan().is_none() => SmtPolicyMode::Off,
        mode => mode,
    }
}

#[cfg(windows)]
fn refresh_critical_placement(
    role: ThreadRole,
    name: &str,
    prior: Option<CpuSetSelection>,
) -> Option<CpuSetSelection> {
    let (outcome, captured) = apply_cpuset_platform(role, name, prior.as_ref());
    if outcome == PlacementOutcome::Applied {
        return captured;
    }
    if let Some(existing) = prior
        && !restore_prior_cpuset(&existing)
    {
        return Some(existing);
    }
    None
}

/// Initialize policy state and emit a single startup summary log line.
pub fn init() {
    static LOGGED: OnceLock<()> = OnceLock::new();
    LOGGED.get_or_init(|| {
        let m = mode();
        if m != SmtPolicyMode::Off {
            crate::phase::enable_run_phases_tracking();
        }
        match m {
            SmtPolicyMode::Off => {
                tracing::debug!("thread policy: LARP_SMT_POLICY=off");
            }
            SmtPolicyMode::Prio => {
                tracing::info!(
                    mode = m.as_str(),
                    "thread policy: LARP_SMT_POLICY=prio active (priority tiering only; CPU sets untouched)"
                );
            }
            SmtPolicyMode::Full => match plan() {
                Some(p) => {
                    tracing::info!(
                        mode = m.as_str(),
                        topology = p.kind.as_str(),
                        physical_cores = p.physical_cores,
                        logical_processors = p.logical_processors,
                        phases_lps = ?p.critical_phases_lps,
                        render_lps = ?p.critical_render_lps,
                        background_lps = ?p.background_lps,
                        "thread policy: LARP_SMT_POLICY=on active (SetThreadSelectedCpuSets + priority tiering)"
                    );
                }
                None => {
                    tracing::info!(
                        mode = m.as_str(),
                        "thread policy: LARP_SMT_POLICY=on unavailable on this topology or Windows runtime"
                    );
                }
            },
        }
    });
}

#[cfg(not(windows))]
fn restore_prior_cpuset(_prior: &CpuSetSelection) -> bool {
    true
}

#[cfg(not(windows))]
fn enter_background_priority() -> Option<i32> {
    None
}

#[cfg(not(windows))]
fn restore_background_priority(_prior: Option<i32>) {}

#[cfg(not(windows))]
fn apply_cpuset_platform(
    _role: ThreadRole,
    _name: &str,
    _existing_prior: Option<&CpuSetSelection>,
) -> (PlacementOutcome, Option<CpuSetSelection>) {
    (PlacementOutcome::Unsupported, None)
}

#[cfg(windows)]
fn canonical_policy() -> CanonicalLookup {
    static READY: OnceLock<CanonicalPolicy> = OnceLock::new();
    static UNSUPPORTED: AtomicBool = AtomicBool::new(false);

    if let Some(c) = READY.get() {
        return CanonicalLookup::Ready(c);
    }
    if UNSUPPORTED.load(Ordering::Acquire) {
        return CanonicalLookup::Unsupported;
    }

    use std::time::{Duration, Instant};
    static RETRY_AT: Mutex<Option<Instant>> = Mutex::new(None);
    let mut retry_at = RETRY_AT.lock().unwrap_or_else(|e| e.into_inner());
    if let Some(c) = READY.get() {
        return CanonicalLookup::Ready(c);
    }
    if UNSUPPORTED.load(Ordering::Acquire) {
        return CanonicalLookup::Unsupported;
    }
    if retry_at.is_some_and(|next| Instant::now() < next) {
        return CanonicalLookup::TransientError;
    }

    match discover_canonical_policy() {
        DiscoverResult::Ready(c) => {
            let _ = READY.set(c);
            match READY.get() {
                Some(ready) => CanonicalLookup::Ready(ready),
                None => CanonicalLookup::TransientError,
            }
        }
        DiscoverResult::Unsupported => {
            UNSUPPORTED.store(true, Ordering::Release);
            CanonicalLookup::Unsupported
        }
        DiscoverResult::TransientError => {
            *retry_at = Some(Instant::now() + Duration::from_secs(1));
            CanonicalLookup::TransientError
        }
    }
}

#[cfg(windows)]
enum DiscoverResult {
    Ready(CanonicalPolicy),
    Unsupported,
    TransientError,
}

#[cfg(windows)]
fn discover_canonical_policy() -> DiscoverResult {
    use windows_sys::Win32::System::SystemInformation::{
        GetLogicalProcessorInformationEx, RelationCache, RelationProcessorCore,
    };
    use windows_sys::Win32::System::Threading::GetCurrentProcess;

    use windows_sys::Win32::System::LibraryLoader::{GetModuleHandleA, GetProcAddress};
    let ntdll = unsafe { GetModuleHandleA(c"ntdll.dll".as_ptr().cast()) };
    if !ntdll.is_null()
        && unsafe { GetProcAddress(ntdll, c"wine_get_version".as_ptr().cast()) }.is_some()
    {
        return DiscoverResult::Unsupported;
    }
    if set_thread_selected_cpusets_fn().is_none() {
        return DiscoverResult::Unsupported;
    }

    let process = unsafe { GetCurrentProcess() };
    let primary_group = match query_primary_group(process) {
        GroupQuery::Single(g) => g,
        GroupQuery::MultiGroup => return DiscoverResult::Unsupported,
        GroupQuery::ApiError => return DiscoverResult::TransientError,
    };

    let Some((core_words, core_len)) =
        query_lpi_ex(RelationProcessorCore, GetLogicalProcessorInformationEx)
    else {
        return DiscoverResult::TransientError;
    };
    let Some(core_entries) =
        parse_lpi_core_records(words_as_bytes(&core_words, core_len), primary_group)
    else {
        return DiscoverResult::Unsupported;
    };

    let Some((cache_words, cache_len)) =
        query_lpi_ex(RelationCache, GetLogicalProcessorInformationEx)
    else {
        return DiscoverResult::TransientError;
    };
    let Some(l3_caches) =
        parse_lpi_l3_cache_records(words_as_bytes(&cache_words, cache_len), primary_group)
    else {
        return DiscoverResult::Unsupported;
    };

    let Some(cores) = build_cores_from_masks(&core_entries, &l3_caches) else {
        return DiscoverResult::Unsupported;
    };
    let Some(process_mask) = query_process_affinity_mask() else {
        return DiscoverResult::TransientError;
    };
    // Build canonical partition strictly from validated hardware topology + initial
    // process hard affinity mask (NOT startup core parking or dynamic reservations).
    DiscoverResult::Ready(CanonicalPolicy {
        primary_group,
        plan: SmtPlan::from_cores(&cores, process_mask),
        audio: AudioTopology::from_cores(&cores, process_mask),
    })
}

#[cfg(windows)]
fn words_as_bytes(words: &[u64], byte_len: usize) -> &[u8] {
    let cap = words.len() * std::mem::size_of::<u64>();
    let clamped = byte_len.min(cap);
    unsafe { std::slice::from_raw_parts(words.as_ptr() as *const u8, clamped) }
}

#[cfg(windows)]
fn query_process_affinity_mask() -> Option<u64> {
    use windows_sys::Win32::System::Threading::{GetCurrentProcess, GetProcessAffinityMask};

    let process = unsafe { GetCurrentProcess() };
    let mut allowed: usize = 0;
    let mut system: usize = 0;
    if unsafe { GetProcessAffinityMask(process, &mut allowed, &mut system) } == 0 || allowed == 0 {
        return None;
    }
    Some(allowed as u64)
}

#[cfg(windows)]
fn query_lpi_ex(
    relation: windows_sys::Win32::System::SystemInformation::LOGICAL_PROCESSOR_RELATIONSHIP,
    api: unsafe extern "system" fn(
        windows_sys::Win32::System::SystemInformation::LOGICAL_PROCESSOR_RELATIONSHIP,
        *mut windows_sys::Win32::System::SystemInformation::SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX,
        *mut u32,
    ) -> i32,
) -> Option<(Vec<u64>, usize)> {
    use windows_sys::Win32::Foundation::{ERROR_INSUFFICIENT_BUFFER, GetLastError};
    use windows_sys::Win32::System::SystemInformation::SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX;

    let mut len: u32 = 0;
    let ok = unsafe { api(relation, std::ptr::null_mut(), &mut len) };
    if ok != 0 || len == 0 || unsafe { GetLastError() } != ERROR_INSUFFICIENT_BUFFER {
        return None;
    }
    let words = (len as usize).div_ceil(std::mem::size_of::<u64>());
    let mut aligned: Vec<u64> = vec![0u64; words];
    let byte_cap = words * std::mem::size_of::<u64>();
    let mut out_len = u32::try_from(byte_cap).ok()?;
    if unsafe {
        api(
            relation,
            aligned.as_mut_ptr() as *mut SYSTEM_LOGICAL_PROCESSOR_INFORMATION_EX,
            &mut out_len,
        )
    } == 0
    {
        return None;
    }
    let returned = out_len as usize;
    if returned == 0 || returned > byte_cap {
        return None;
    }
    Some((aligned, returned))
}

#[cfg(windows)]
fn kernel32_proc(name: &[u8]) -> Option<usize> {
    use windows_sys::Win32::System::LibraryLoader::{GetModuleHandleA, GetProcAddress};
    debug_assert!(name.ends_with(b"\0"));
    let k32 = unsafe { GetModuleHandleA(b"kernel32.dll\0".as_ptr()) };
    if k32.is_null() {
        return None;
    }
    let proc = unsafe { GetProcAddress(k32, name.as_ptr()) }?;
    Some(proc as usize)
}

#[cfg(windows)]
fn set_thread_selected_cpusets_fn()
-> Option<unsafe extern "system" fn(windows_sys::Win32::Foundation::HANDLE, *const u32, u32) -> i32>
{
    type SetCpuSets =
        unsafe extern "system" fn(windows_sys::Win32::Foundation::HANDLE, *const u32, u32) -> i32;
    static PROC: OnceLock<Option<usize>> = OnceLock::new();
    let addr = (*PROC.get_or_init(|| kernel32_proc(b"SetThreadSelectedCpuSets\0")))?;
    Some(unsafe { std::mem::transmute::<usize, SetCpuSets>(addr) })
}

#[cfg(windows)]
fn query_thread_selected_cpusets(
    thread: windows_sys::Win32::Foundation::HANDLE,
) -> Option<Vec<u32>> {
    use windows_sys::Win32::Foundation::{ERROR_INSUFFICIENT_BUFFER, GetLastError};
    type GetThreadCpuSets = unsafe extern "system" fn(
        windows_sys::Win32::Foundation::HANDLE,
        *mut u32,
        u32,
        *mut u32,
    ) -> i32;
    static PROC: OnceLock<Option<usize>> = OnceLock::new();
    let addr = (*PROC.get_or_init(|| kernel32_proc(b"GetThreadSelectedCpuSets\0")))?;
    let f: GetThreadCpuSets = unsafe { std::mem::transmute::<usize, GetThreadCpuSets>(addr) };

    let mut ids = vec![0u32; 64];
    let mut required = 0u32;
    let ok = unsafe { f(thread, ids.as_mut_ptr(), ids.len() as u32, &mut required) };
    if ok != 0 {
        ids.truncate((required as usize).min(ids.len()));
        return Some(ids);
    }
    if unsafe { GetLastError() } != ERROR_INSUFFICIENT_BUFFER || required == 0 {
        return None;
    }
    let mut bigger = vec![0u32; required as usize];
    let mut req2 = 0u32;
    if unsafe { f(thread, bigger.as_mut_ptr(), bigger.len() as u32, &mut req2) } == 0 {
        return None;
    }
    bigger.truncate((req2 as usize).min(bigger.len()));
    Some(bigger)
}

#[cfg(windows)]
fn query_process_default_cpusets(
    process: windows_sys::Win32::Foundation::HANDLE,
) -> Option<Vec<u32>> {
    use windows_sys::Win32::Foundation::{ERROR_INSUFFICIENT_BUFFER, GetLastError};
    type GetProcCpuSets = unsafe extern "system" fn(
        windows_sys::Win32::Foundation::HANDLE,
        *mut u32,
        u32,
        *mut u32,
    ) -> i32;
    static PROC: OnceLock<Option<usize>> = OnceLock::new();
    let addr = (*PROC.get_or_init(|| kernel32_proc(b"GetProcessDefaultCpuSets\0")))?;
    let f: GetProcCpuSets = unsafe { std::mem::transmute::<usize, GetProcCpuSets>(addr) };

    let mut ids = vec![0u32; 64];
    let mut required = 0u32;
    let ok = unsafe { f(process, ids.as_mut_ptr(), ids.len() as u32, &mut required) };
    if ok != 0 {
        ids.truncate((required as usize).min(ids.len()));
        return Some(ids);
    }
    if unsafe { GetLastError() } != ERROR_INSUFFICIENT_BUFFER || required == 0 {
        return None;
    }
    let mut bigger = vec![0u32; required as usize];
    let mut req2 = 0u32;
    if unsafe { f(process, bigger.as_mut_ptr(), bigger.len() as u32, &mut req2) } == 0 {
        return None;
    }
    bigger.truncate((req2 as usize).min(bigger.len()));
    Some(bigger)
}

#[cfg(windows)]
enum GroupQuery {
    Single(u16),
    MultiGroup,
    ApiError,
}

#[cfg(windows)]
fn query_primary_group(process: windows_sys::Win32::Foundation::HANDLE) -> GroupQuery {
    use windows_sys::Win32::Foundation::{ERROR_INSUFFICIENT_BUFFER, GetLastError};
    type GetGroups = unsafe extern "system" fn(
        windows_sys::Win32::Foundation::HANDLE,
        *mut u16,
        *mut u16,
    ) -> i32;
    let Some(addr) = kernel32_proc(b"GetProcessGroupAffinity\0") else {
        return GroupQuery::Single(0);
    };
    let f: GetGroups = unsafe { std::mem::transmute::<usize, GetGroups>(addr) };
    let mut groups = [0u16; 8];
    let mut count = groups.len() as u16;
    if unsafe { f(process, &mut count, groups.as_mut_ptr()) } == 0 {
        return if unsafe { GetLastError() } == ERROR_INSUFFICIENT_BUFFER {
            GroupQuery::MultiGroup
        } else {
            GroupQuery::ApiError
        };
    }
    if count != 1 {
        GroupQuery::MultiGroup
    } else {
        GroupQuery::Single(groups[0])
    }
}

#[cfg(windows)]
fn query_thread_group_affinity(
    thread: windows_sys::Win32::Foundation::HANDLE,
) -> Option<(u16, u64)> {
    #[repr(C)]
    #[derive(Clone, Copy, Default)]
    struct GroupAffinity {
        mask: usize,
        group: u16,
        reserved: [u16; 3],
    }
    type GetThreadGroupAff = unsafe extern "system" fn(
        windows_sys::Win32::Foundation::HANDLE,
        *mut GroupAffinity,
    ) -> i32;
    static PROC: OnceLock<Option<usize>> = OnceLock::new();
    let addr = (*PROC.get_or_init(|| kernel32_proc(b"GetThreadGroupAffinity\0")))?;
    let f: GetThreadGroupAff = unsafe { std::mem::transmute::<usize, GetThreadGroupAff>(addr) };
    let mut ga = GroupAffinity::default();
    if unsafe { f(thread, &mut ga) } == 0 || ga.mask == 0 {
        return None;
    }
    Some((ga.group, ga.mask as u64))
}

#[cfg(windows)]
fn query_primary_group_cpuset_ids(primary_group: u16) -> Option<CpuSetInventory> {
    use windows_sys::Win32::System::SystemInformation::SYSTEM_CPU_SET_INFORMATION;
    use windows_sys::Win32::System::Threading::GetCurrentProcess;

    type GetCpuSets = unsafe extern "system" fn(
        *mut SYSTEM_CPU_SET_INFORMATION,
        u32,
        *mut u32,
        windows_sys::Win32::Foundation::HANDLE,
        u32,
    ) -> i32;
    static PROC: OnceLock<Option<usize>> = OnceLock::new();
    let addr = (*PROC.get_or_init(|| kernel32_proc(b"GetSystemCpuSetInformation\0")))?;
    let f: GetCpuSets = unsafe { std::mem::transmute::<usize, GetCpuSets>(addr) };
    let process = unsafe { GetCurrentProcess() };

    let mut needed = 0u32;
    let _ = unsafe { f(std::ptr::null_mut(), 0, &mut needed, process, 0) };
    if needed == 0 {
        return None;
    }
    let words = (needed as usize).div_ceil(std::mem::size_of::<u64>());
    let mut aligned: Vec<u64> = vec![0u64; words];
    let byte_cap = words * std::mem::size_of::<u64>();
    let mut out_len = u32::try_from(byte_cap).ok()?;
    if unsafe {
        f(
            aligned.as_mut_ptr() as *mut SYSTEM_CPU_SET_INFORMATION,
            out_len,
            &mut out_len,
            process,
            0,
        )
    } == 0
    {
        return None;
    }
    let returned = out_len as usize;
    if returned == 0 || returned > byte_cap {
        return None;
    }
    parse_cpuset_records(words_as_bytes(&aligned, returned), primary_group)
}

#[cfg(windows)]
fn cached_cpuset_inventory(primary_group: u16) -> Option<CpuSetInventory> {
    use std::time::{Duration, Instant};

    static INVENTORY: Mutex<Option<(Instant, Option<CpuSetInventory>)>> = Mutex::new(None);
    let mut cached = INVENTORY.lock().unwrap_or_else(|e| e.into_inner());
    let now = Instant::now();
    if let Some((expires, inventory)) = *cached
        && now < expires
    {
        return inventory;
    }
    let inventory = query_primary_group_cpuset_ids(primary_group);
    *cached = Some((now + Duration::from_secs(1), inventory));
    inventory
}

#[cfg(windows)]
fn poll_handle_signaled(h: usize) -> bool {
    use windows_sys::Win32::Foundation::HANDLE;
    use windows_sys::Win32::System::Threading::WaitForSingleObject;
    unsafe { WaitForSingleObject(h as HANDLE, 0) == 0 }
}

#[cfg(windows)]
fn close_handle(h: usize) {
    use windows_sys::Win32::Foundation::{CloseHandle, HANDLE};
    if h != 0 {
        let _ = unsafe { CloseHandle(h as HANDLE) };
    }
}

#[cfg(windows)]
fn duplicate_current_thread_handle(access: u32) -> Option<usize> {
    use windows_sys::Win32::Foundation::{DuplicateHandle, HANDLE};
    use windows_sys::Win32::System::Threading::{GetCurrentProcess, GetCurrentThread};
    let proc = unsafe { GetCurrentProcess() };
    let thread = unsafe { GetCurrentThread() };
    let mut dup: HANDLE = std::ptr::null_mut();
    let ok = unsafe { DuplicateHandle(proc, thread, proc, &mut dup, access, 0, 0) };
    if ok != 0 && !dup.is_null() {
        Some(dup as usize)
    } else {
        None
    }
}

#[cfg(windows)]
fn restore_prior_cpuset(prior: &CpuSetSelection) -> bool {
    use windows_sys::Win32::System::Threading::GetCurrentThread;
    restore_owned_cpuset(unsafe { GetCurrentThread() }, prior)
}

#[cfg(windows)]
fn restore_owned_cpuset(
    thread: windows_sys::Win32::Foundation::HANDLE,
    selection: &CpuSetSelection,
) -> bool {
    let Some(current) = query_thread_selected_cpusets(thread) else {
        return false;
    };
    if !same_cpu_sets(&current, &selection.ids) {
        return true;
    }
    let Some(f) = set_thread_selected_cpusets_fn() else {
        return false;
    };
    match &selection.prior {
        PriorCpuSet::Inherited => unsafe { f(thread, std::ptr::null(), 0) != 0 },
        PriorCpuSet::Explicit(ids) => {
            if ids.is_empty() {
                unsafe { f(thread, std::ptr::null(), 0) != 0 }
            } else {
                unsafe { f(thread, ids.as_ptr(), ids.len() as u32) != 0 }
            }
        }
    }
}

#[cfg(windows)]
fn enter_background_priority() -> Option<i32> {
    use windows_sys::Win32::System::Threading::{
        GetCurrentThread, GetThreadPriority, SetThreadPriority, THREAD_PRIORITY_BELOW_NORMAL,
    };

    let thread = unsafe { GetCurrentThread() };
    let current = unsafe { GetThreadPriority(thread) };
    if current > THREAD_PRIORITY_BELOW_NORMAL
        && current != i32::MAX
        && unsafe { SetThreadPriority(thread, THREAD_PRIORITY_BELOW_NORMAL) } != 0
    {
        return Some(current);
    }
    None
}

#[cfg(windows)]
fn restore_background_priority(prior: Option<i32>) {
    use windows_sys::Win32::System::Threading::{
        GetCurrentThread, GetThreadPriority, SetThreadPriority, THREAD_PRIORITY_BELOW_NORMAL,
    };

    if let Some(prior) = prior {
        let thread = unsafe { GetCurrentThread() };
        if unsafe { GetThreadPriority(thread) } == THREAD_PRIORITY_BELOW_NORMAL
            && unsafe { SetThreadPriority(thread, prior) } == 0
        {
            tracing::warn!("thread policy: could not restore background thread priority");
        }
    }
}

#[cfg(windows)]
fn same_cpu_sets(a: &[u32], b: &[u32]) -> bool {
    a.len() == b.len() && a.iter().all(|id| b.contains(id))
}

#[cfg(windows)]
fn apply_cpuset_platform(
    role: ThreadRole,
    name: &str,
    existing: Option<&CpuSetSelection>,
) -> (PlacementOutcome, Option<CpuSetSelection>) {
    use windows_sys::Win32::System::Threading::GetCurrentThread;

    let canon = match canonical_policy() {
        CanonicalLookup::Ready(c) => c,
        CanonicalLookup::Unsupported => return (PlacementOutcome::Unsupported, None),
        CanonicalLookup::TransientError => return (PlacementOutcome::ApiError, None),
    };
    let Some(plan) = canon.plan.as_ref() else {
        return (PlacementOutcome::Unsupported, None);
    };
    select_cpu_sets(
        canon.primary_group,
        unsafe { GetCurrentThread() },
        plan.lps_for(role),
        name,
        existing,
        false,
    )
}

#[cfg(windows)]
fn select_cpu_sets(
    group: u16,
    thread: windows_sys::Win32::Foundation::HANDLE,
    candidates: &[u8],
    name: &str,
    existing: Option<&CpuSetSelection>,
    include_parked: bool,
) -> (PlacementOutcome, Option<CpuSetSelection>) {
    use windows_sys::Win32::System::Threading::GetCurrentProcess;

    let Some(setter) = set_thread_selected_cpusets_fn() else {
        return (PlacementOutcome::Unsupported, None);
    };
    let process = unsafe { GetCurrentProcess() };
    let (Some(proc_mask), Some((thread_group, thread_mask)), Some(inv)) = (
        query_process_affinity_mask(),
        query_thread_group_affinity(thread),
        cached_cpuset_inventory(group),
    ) else {
        return (PlacementOutcome::ApiError, None);
    };
    if thread_group != group {
        return (PlacementOutcome::TemporarilyIneligible, None);
    }

    // A later selection by the title supersedes our scope's original value.
    let Some(current_ids) = query_thread_selected_cpusets(thread) else {
        return (PlacementOutcome::ApiError, None);
    };
    let prior = match existing.filter(|selection| same_cpu_sets(&selection.ids, &current_ids)) {
        Some(selection) => selection.prior.clone(),
        None if current_ids.is_empty() => PriorCpuSet::Inherited,
        None => PriorCpuSet::Explicit(current_ids.clone()),
    };

    let cpu_set_ids = if include_parked { &inv.available_ids } else { &inv.ids };
    let cpuset_mask = |ids: &[u32]| {
        cpu_set_ids.iter().enumerate()
            .filter(|&(_, id)| *id != 0 && ids.contains(id))
            .fold(0, |mask, (lp, _)| mask | (1u64 << lp))
    };
    let existing_cpuset_mask = match &prior {
        PriorCpuSet::Explicit(ids) => cpuset_mask(ids),
        PriorCpuSet::Inherited => {
            let Some(proc_default_ids) = query_process_default_cpusets(process) else {
                return (PlacementOutcome::ApiError, None);
            };
            if proc_default_ids.is_empty() {
                u64::MAX
            } else {
                cpuset_mask(&proc_default_ids)
            }
        }
    };

    let live_eligible = proc_mask & thread_mask & existing_cpuset_mask;
    let filtered: Vec<_> = candidates.iter().copied()
        .filter(|&lp| lp < 64 && (live_eligible & (1u64 << lp)) != 0 && cpu_set_ids[lp as usize] != 0)
        .collect();
    if filtered.is_empty() {
        return (PlacementOutcome::TemporarilyIneligible, None);
    }

    let mut selected = [0u32; 64];
    let mut n = 0usize;
    for &lp in &filtered {
        if (lp as usize) < 64 {
            let id = cpu_set_ids[lp as usize];
            if id != 0 && n < selected.len() {
                selected[n] = id;
                n += 1;
            }
        }
    }
    if n == 0 {
        return (PlacementOutcome::TemporarilyIneligible, None);
    }

    let ids = selected[..n].to_vec();
    let ok =
        same_cpu_sets(&ids, &current_ids) || unsafe { setter(thread, ids.as_ptr(), n as u32) != 0 };
    tracing::debug!(
        thread = name,
        lps = ?filtered,
        cpuset_ok = ok,
        "thread CPU-set placement applied"
    );
    if ok {
        (
            PlacementOutcome::Applied,
            Some(CpuSetSelection { prior, ids }),
        )
    } else {
        (PlacementOutcome::ApiError, None)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn smt_core(lp0: u8, lp1: u8, eff: u8, l3_domain: u8, l3_size: u64) -> PhysicalCore {
        PhysicalCore {
            efficiency_class: eff,
            l3_domain,
            l3_size,
            lps: vec![lp0, lp1],
        }
    }

    fn single_core(lp: u8, eff: u8, l3_domain: u8, l3_size: u64) -> PhysicalCore {
        PhysicalCore {
            efficiency_class: eff,
            l3_domain,
            l3_size,
            lps: vec![lp],
        }
    }

    #[test]
    fn audio_placement_excludes_low_power_cores() {
        let mut cores: Vec<_> = (0..6).map(|p| smt_core(p * 2, p * 2 + 1, 2, 0, 24)).collect();
        cores.extend((12..20).map(|e| single_core(e, 0, 0, 24)));
        // A missing L3 record can have the same domain ID as the main L3.
        cores.push(single_core(20, 0, 0, 0));
        cores.push(single_core(21, 0, 1, 4));

        let topology = AudioTopology::from_cores(&cores, u64::MAX);
        assert_eq!(topology.worker_priority(), 1);
        for role in [AudioThread::OpusDsp, AudioThread::Xma] {
            assert_eq!(topology.candidates(role).collect::<Vec<_>>(), (12..20).collect::<Vec<_>>());
        }
        assert_eq!(topology.candidates(AudioThread::Mixer).count(), 20);
        assert!(topology.candidates(AudioThread::Mixer).all(|lp| lp < 20));

        let few_ring = AudioTopology::from_cores(&cores, ((1 << 15) - 1) | (3 << 20));
        assert_eq!(few_ring.candidates(AudioThread::OpusDsp).collect::<Vec<_>>(), [12, 13, 14]);
        assert_eq!(few_ring.candidates(AudioThread::Xma).count(), 15);
        assert!(few_ring.candidates(AudioThread::Xma).all(|lp| lp < 15));

        let only_p = AudioTopology::from_cores(&cores, ((1 << 12) - 1) | (3 << 20));
        assert_eq!(only_p.candidates(AudioThread::OpusDsp).collect::<Vec<_>>(), (0..12).collect::<Vec<_>>());
    }

    #[test]
    fn audio_worker_priority_uses_physical_cores_on_homogeneous_processors() {
        let cores: Vec<_> = (0..16).map(|p| smt_core(p * 2, p * 2 + 1, 0, 0, 24)).collect();
        let six_core = AudioTopology::from_cores(&cores[..6], u64::MAX);
        let sixteen_core = AudioTopology::from_cores(&cores, u64::MAX);
        assert_eq!(six_core.worker_priority(), 2);
        assert_eq!(sixteen_core.worker_priority(), 1);
        for topology in [six_core, sixteen_core] {
            assert_eq!(topology.candidates(AudioThread::OpusDsp).count(), 0);
            assert_eq!(topology.candidates(AudioThread::Xma).count(), 0);
            assert_eq!(topology.candidates(AudioThread::Mixer).count(), 0);
        }
    }

    #[test]
    fn env_parsing_handles_all_modes_and_defaults_to_prio() {
        assert_eq!(parse_smt_policy_mode(None), (SmtPolicyMode::Prio, false));
        for v in ["", "0", "off", "OFF", "false", "no", " 0 "] {
            assert_eq!(
                parse_smt_policy_mode(Some(v)),
                (SmtPolicyMode::Off, false),
                "value={v:?}"
            );
        }
        for v in ["prio", "PRIO", "priority", " prio "] {
            assert_eq!(
                parse_smt_policy_mode(Some(v)),
                (SmtPolicyMode::Prio, false),
                "value={v:?}"
            );
        }
        for v in ["1", "on", "ON", "true", "yes", "full", " 1 "] {
            assert_eq!(
                parse_smt_policy_mode(Some(v)),
                (SmtPolicyMode::Full, false),
                "value={v:?}"
            );
        }
        for v in ["2", "bogus", "affinity"] {
            assert_eq!(
                parse_smt_policy_mode(Some(v)),
                (SmtPolicyMode::Off, true),
                "value={v:?}"
            );
        }
    }

    #[test]
    fn topology_8c16t_zen5_9850x3d() {
        let cores: Vec<PhysicalCore> = (0..8u8)
            .map(|c| smt_core(c * 2, c * 2 + 1, 0, 0, 96 * 1024 * 1024))
            .collect();
        let plan = SmtPlan::from_cores(&cores, 0xFFFF).expect("8C/16T must produce a plan");
        assert_eq!(plan.kind, SmtTopologyKind::SingleCcdSmt);
        assert_eq!(plan.physical_cores, 8);
        assert_eq!(plan.logical_processors, 16);
        assert_eq!(plan.critical_phases_lps, vec![0, 4, 8]);
        assert_eq!(plan.critical_render_lps, vec![2, 6, 10]);
        assert_eq!(plan.background_lps, vec![13, 15]);
        for &lp in &plan.background_lps {
            assert!(
                lp >= 4,
                "background LP {lp} must not collide with cores 0 or 1"
            );
            assert_eq!(lp % 2, 1, "background LP {lp} should be an SMT sibling");
        }
    }

    #[test]
    fn canonical_partition_ignores_startup_parking_and_respects_existing_cpuset_restriction() {
        // Dual-CCD 16C/32T X3D where CCD1 (LPs 16..31) is parked at startup.
        // Canonical plan built from full process_mask (0xFFFF_FFFF) MUST still be MultiCcd!
        let mut cores = Vec::new();
        for c in 0..8u8 {
            cores.push(smt_core(c * 2, c * 2 + 1, 0, 0, 96 * 1024 * 1024));
        }
        for c in 8..16u8 {
            cores.push(smt_core(c * 2, c * 2 + 1, 0, 1, 32 * 1024 * 1024));
        }
        let canon = SmtPlan::from_cores(&cores, 0xFFFF_FFFF).expect("dual-CCD canonical plan");
        assert_eq!(canon.kind, SmtTopologyKind::MultiCcd);
        assert_eq!(canon.background_lps, (16..32u8).collect::<Vec<_>>());

        // While CCD1 is parked (live eligible = 0x0000_FFFF), BG tier is temporarily ineligible
        // instead of misclassifying BG onto CCD0; once CCD1 unparks (0xFFFF_FFFF), BG uses CCD1!
        assert!(
            filter_lps_for_live_eligibility(&canon, ThreadRole::Background, 0x0000_FFFF).is_empty()
        );
        assert_eq!(
            filter_lps_for_live_eligibility(&canon, ThreadRole::Background, 0xFFFF_FFFF),
            (16..32u8).collect::<Vec<_>>()
        );

        // An existing process-default selection excludes LP 0 but allows the remaining PHASES CPUs.
        let mut inv = CpuSetInventory {
            available_ids: [0; 64],
            ids: [0; 64],
            eligible_mask: 0xFFFF,
            parked_mask: 0,
        };
        for lp in 0..16usize {
            inv.ids[lp] = 256 + lp as u32;
        }
        let proc_default_ids: Vec<u32> = (4..16u32).map(|lp| 256 + lp).collect();
        let existing_mask = cpuset_ids_to_lp_mask(&proc_default_ids, &inv);
        assert_eq!(existing_mask, 0xFFF0);
        assert_eq!(
            filter_lps_for_live_eligibility(&canon, ThreadRole::CriticalPhases, existing_mask),
            vec![4, 8, 12],
        );
    }

    #[test]
    fn topology_6c12t_single_ccd() {
        let cores: Vec<PhysicalCore> = (0..6u8)
            .map(|c| smt_core(c * 2, c * 2 + 1, 0, 0, 32 * 1024 * 1024))
            .collect();
        let plan = SmtPlan::from_cores(&cores, 0x0FFF).expect("6C/12T must produce a plan");
        assert_eq!(plan.kind, SmtTopologyKind::SingleCcdSmt);
        assert_eq!(plan.critical_phases_lps, vec![0, 4]);
        assert_eq!(plan.critical_render_lps, vec![2, 6]);
        assert_eq!(plan.background_lps, vec![9, 11]);
    }

    #[test]
    fn topology_16c32t_and_12c24t_dual_ccd_ryzen() {
        let mut sym = Vec::new();
        for c in 0..8u8 {
            sym.push(smt_core(c * 2, c * 2 + 1, 0, 0, 32 * 1024 * 1024));
        }
        for c in 8..16u8 {
            sym.push(smt_core(c * 2, c * 2 + 1, 0, 1, 32 * 1024 * 1024));
        }
        let plan = SmtPlan::from_cores(&sym, 0xFFFF_FFFF).expect("16C/32T dual-CCD");
        assert_eq!(plan.kind, SmtTopologyKind::MultiCcd);
        assert_eq!(plan.critical_phases_lps, vec![0, 4, 8, 12]);
        assert_eq!(plan.critical_render_lps, vec![2, 6, 10, 14]);
        assert_eq!(plan.background_lps, (16..32u8).collect::<Vec<_>>());

        let mut vcache_ccd1 = Vec::new();
        for c in 0..8u8 {
            vcache_ccd1.push(smt_core(c * 2, c * 2 + 1, 0, 0, 32 * 1024 * 1024));
        }
        for c in 8..16u8 {
            vcache_ccd1.push(smt_core(c * 2, c * 2 + 1, 0, 1, 96 * 1024 * 1024));
        }
        let plan_x3d = SmtPlan::from_cores(&vcache_ccd1, 0xFFFF_FFFF).expect("X3D dual-CCD");
        assert_eq!(plan_x3d.critical_phases_lps, vec![16, 20, 24, 28]);
        assert_eq!(plan_x3d.critical_render_lps, vec![18, 22, 26, 30]);
        assert_eq!(plan_x3d.background_lps, (0..16u8).collect::<Vec<_>>());

        let mut c12 = Vec::new();
        for c in 0..6u8 {
            c12.push(smt_core(c * 2, c * 2 + 1, 0, 0, 96 * 1024 * 1024));
        }
        for c in 6..12u8 {
            c12.push(smt_core(c * 2, c * 2 + 1, 0, 1, 32 * 1024 * 1024));
        }
        let restricted = SmtPlan::from_cores(&c12, 0x00FF_F003).expect("CCD1 eligible");
        assert_eq!(restricted.critical_phases_lps, vec![12, 16, 20]);
        assert_eq!(restricted.critical_render_lps, vec![14, 18, 22]);
        assert_eq!(restricted.background_lps, vec![0, 1]);
        assert_eq!(SmtPlan::from_cores(&c12, 0x0003_F03F), None);
    }

    #[test]
    fn topology_intel_hybrid_p_and_e_with_and_without_ht_and_domain_split_guard() {
        let mut raptor = Vec::new();
        for c in 0..8u8 {
            raptor.push(smt_core(c * 2, c * 2 + 1, 1, 0, 36 * 1024 * 1024));
        }
        for e in 0..8u8 {
            raptor.push(single_core(16 + e, 0, 0, 36 * 1024 * 1024));
        }
        let plan = SmtPlan::from_cores(&raptor, 0x00FF_FFFF).expect("Raptor Lake hybrid");
        assert_eq!(plan.kind, SmtTopologyKind::Hybrid);
        assert_eq!(plan.critical_phases_lps, vec![0, 4, 8, 12]);
        assert_eq!(plan.critical_render_lps, vec![2, 6, 10, 14]);
        assert_eq!(plan.background_lps, (16..24u8).collect::<Vec<_>>());

        let mut arrow = Vec::new();
        for p in 0..8u8 {
            arrow.push(single_core(p, 1, 0, 36 * 1024 * 1024));
        }
        for e in 0..16u8 {
            arrow.push(single_core(8 + e, 0, 0, 36 * 1024 * 1024));
        }
        let plan_arl = SmtPlan::from_cores(&arrow, 0x00FF_FFFF).expect("Arrow Lake hybrid");
        assert_eq!(plan_arl.kind, SmtTopologyKind::Hybrid);
        assert_eq!(plan_arl.critical_phases_lps, vec![0, 2, 4, 6]);
        assert_eq!(plan_arl.critical_render_lps, vec![1, 3, 5, 7]);
        assert_eq!(plan_arl.background_lps, (8..24u8).collect::<Vec<_>>());

        let split_hybrid = vec![
            smt_core(0, 1, 1, 0, 64 * 1024 * 1024),
            smt_core(2, 3, 1, 1, 32 * 1024 * 1024),
            smt_core(4, 5, 1, 1, 32 * 1024 * 1024),
            smt_core(6, 7, 1, 1, 32 * 1024 * 1024),
            single_core(8, 0, 1, 32 * 1024 * 1024),
            single_core(9, 0, 1, 32 * 1024 * 1024),
        ];
        let split =
            SmtPlan::from_cores(&split_hybrid, 0x03FF).expect("two or more P-cores share a domain");
        assert_eq!(split.critical_phases_lps, vec![2, 6]);
        assert_eq!(split.critical_render_lps, vec![4]);

        let two_p_cores: Vec<_> = [raptor[0].clone(), raptor[1].clone()]
            .into_iter()
            .chain(raptor[8..].iter().cloned())
            .collect();
        let plan =
            SmtPlan::from_cores(&two_p_cores, 0x00FF_FFFF).expect("two P-cores plus E-cores");
        assert_eq!(plan.critical_phases_lps, vec![0]);
        assert_eq!(plan.critical_render_lps, vec![2]);
    }

    #[test]
    fn hybrid_accepts_efficiency_cores_without_an_l3_record() {
        let cores = build_cores_from_masks(
            &[
                (1, 0x03),
                (1, 0x0c),
                (0, 0x10),
                (0, 0x20),
                (0, 0x40),
                (0, 0x80),
            ],
            &[(24 * 1024 * 1024, 0x0f)],
        )
        .unwrap();
        let plan = SmtPlan::from_cores(&cores, 0xff).unwrap();
        assert_eq!(plan.critical_phases_lps, [0]);
        assert_eq!(plan.critical_render_lps, [2]);
        assert_eq!(plan.background_lps, [4, 5, 6, 7]);
    }

    #[test]
    fn topology_4c_missing_l3_and_wine_flat_gracefully_noop() {
        let cores_4c4t: Vec<PhysicalCore> = (0..4u8)
            .map(|c| single_core(c, 0, 0, 8 * 1024 * 1024))
            .collect();
        assert_eq!(SmtPlan::from_cores(&cores_4c4t, 0x0F), None);

        let cores_4c8t: Vec<PhysicalCore> = (0..4u8)
            .map(|c| smt_core(c * 2, c * 2 + 1, 0, 0, 16 * 1024 * 1024))
            .collect();
        assert_eq!(SmtPlan::from_cores(&cores_4c8t, 0xFF), None);

        let wine_flat: Vec<PhysicalCore> = (0..8u8).map(|c| single_core(c, 0, 0, 0)).collect();
        assert_eq!(SmtPlan::from_cores(&wine_flat, 0xFF), None);

        let no_l3_smt: Vec<PhysicalCore> = (0..8u8)
            .map(|c| smt_core(c * 2, c * 2 + 1, 0, 0, 0))
            .collect();
        assert_eq!(SmtPlan::from_cores(&no_l3_smt, 0xFFFF), None);
    }

    #[test]
    fn build_cores_from_masks_enforces_disjoint_cores_and_exact_unambiguous_l3() {
        let core_entries: Vec<(u8, u64)> = (0..16u64).map(|c| (0u8, 0b11u64 << (c * 2))).collect();
        let l3_caches = [
            (96 * 1024 * 1024, 0x0000_FFFFu64),
            (32 * 1024 * 1024, 0xFFFF_0000u64),
        ];
        let built = build_cores_from_masks(&core_entries, &l3_caches).expect("valid dual-CCD");
        assert_eq!(built.len(), 16);

        let partial_l3 = [(96 * 1024 * 1024, 0x5555_5555u64)];
        assert_eq!(build_cores_from_masks(&core_entries, &partial_l3), None);

        let overlapping_l3 = [
            (96 * 1024 * 1024, 0x0003_FFFFu64),
            (32 * 1024 * 1024, 0xFFFF_0000u64),
        ];
        assert_eq!(build_cores_from_masks(&core_entries, &overlapping_l3), None);

        let bad_cores = [(0u8, 0b0011u64), (0u8, 0b0110u64)];
        assert_eq!(
            build_cores_from_masks(&bad_cores, &[(32 * 1024 * 1024, 0xFu64)]),
            None
        );
    }

    #[test]
    fn lpi_and_cpuset_parsers_validate_lengths_duplicates_parked_and_reserved() {
        let mut core_buf = vec![0u8; 96];
        for (i, mask) in [0b0011u64, 0b1100u64].into_iter().enumerate() {
            let off = i * 48;
            core_buf[off..off + 4].copy_from_slice(&RELATION_PROCESSOR_CORE.to_le_bytes());
            core_buf[off + 4..off + 8].copy_from_slice(&48u32.to_le_bytes());
            core_buf[off + 9] = 1;
            core_buf[off + 30..off + 32].copy_from_slice(&1u16.to_le_bytes());
            core_buf[off + 32..off + 40].copy_from_slice(&mask.to_le_bytes());
            core_buf[off + 40..off + 42].copy_from_slice(&0u16.to_le_bytes());
        }
        assert_eq!(
            parse_lpi_core_records(&core_buf, 0),
            Some(vec![(1, 0b0011), (1, 0b1100)])
        );
        assert_eq!(parse_lpi_core_records(&core_buf[..80], 0), None);

        let mut cache_buf = vec![0u8; 56];
        cache_buf[0..4].copy_from_slice(&RELATION_CACHE.to_le_bytes());
        cache_buf[4..8].copy_from_slice(&56u32.to_le_bytes());
        cache_buf[8] = 3;
        cache_buf[12..16].copy_from_slice(&(96u32 * 1024 * 1024).to_le_bytes());
        cache_buf[38..40].copy_from_slice(&1u16.to_le_bytes());
        cache_buf[40..48].copy_from_slice(&0xFFFFu64.to_le_bytes());
        cache_buf[48..50].copy_from_slice(&0u16.to_le_bytes());
        assert_eq!(
            parse_lpi_l3_cache_records(&cache_buf, 0),
            Some(vec![(96 * 1024 * 1024, 0xFFFF)])
        );
        cache_buf[38..40].copy_from_slice(&0u16.to_le_bytes());
        assert_eq!(
            parse_lpi_l3_cache_records(&cache_buf, 0),
            Some(vec![(96 * 1024 * 1024, 0xFFFF)])
        );
        cache_buf[38..40].copy_from_slice(&2u16.to_le_bytes());
        assert_eq!(parse_lpi_l3_cache_records(&cache_buf, 0), None);

        let push_cs = |buf: &mut Vec<u8>, id: u32, lp: u8, flags: u8| {
            let mut rec = [0u8; 32];
            rec[0..4].copy_from_slice(&32u32.to_le_bytes());
            rec[4..8].copy_from_slice(&CPUSET_TYPE_INFO.to_le_bytes());
            rec[8..12].copy_from_slice(&id.to_le_bytes());
            rec[12..14].copy_from_slice(&0u16.to_le_bytes());
            rec[14] = lp;
            rec[19] = flags;
            buf.extend_from_slice(&rec);
        };
        let mut cs_buf = Vec::new();
        push_cs(&mut cs_buf, 256, 0, 0x00);
        push_cs(&mut cs_buf, 257, 1, 0x02); // Allocated to other -> excluded
        push_cs(&mut cs_buf, 258, 2, 0x06); // Allocated to target -> included
        push_cs(&mut cs_buf, 259, 3, 0x01); // Parked -> excluded from eligible_mask
        let inv = parse_cpuset_records(&cs_buf, 0).expect("valid cpuset stream");
        assert_eq!(inv.eligible_mask, (1u64 << 0) | (1u64 << 2));
        assert_eq!(inv.parked_mask, 1u64 << 3);
        assert_eq!(&inv.available_ids[..4], &[256, 0, 258, 259]);

        // Conflicting duplicate LP record (both eligible and parked for LP 0) must be rejected!
        let mut dup_lp = Vec::new();
        push_cs(&mut dup_lp, 256, 0, 0x00);
        push_cs(&mut dup_lp, 260, 0, 0x01);
        assert_eq!(parse_cpuset_records(&dup_lp, 0), None);

        // Duplicate CPU-set ID across two distinct LPs must be rejected!
        let mut dup_id = Vec::new();
        push_cs(&mut dup_id, 256, 0, 0x00);
        push_cs(&mut dup_id, 256, 1, 0x00);
        assert_eq!(parse_cpuset_records(&dup_id, 0), None);
    }
    #[cfg(windows)]
    #[test]
    fn priority_only_restores_the_former_owner_on_cross_thread_handoff() {
        use std::sync::{Arc, mpsc::channel};
        use windows_sys::Win32::System::Threading::{
            GetCurrentThread, GetCurrentThreadId, GetThreadPriority, SetThreadPriority,
            THREAD_PRIORITY_ABOVE_NORMAL, THREAD_PRIORITY_NORMAL,
        };

        let role = Arc::new(Mutex::new(None));
        let old_role = Arc::clone(&role);
        let (claimed, wait_claimed) = channel();
        let (handed_off, wait_handoff) = channel();
        let first = std::thread::spawn(move || {
            let thread = unsafe { GetCurrentThread() };
            assert_ne!(
                unsafe { SetThreadPriority(thread, THREAD_PRIORITY_NORMAL) },
                0
            );
            claim_critical_role(
                &mut old_role.lock().unwrap(),
                unsafe { GetCurrentThreadId() },
                ThreadRole::CriticalRender,
                "RENDER",
                false,
            );
            claimed.send(unsafe { GetThreadPriority(thread) }).unwrap();
            wait_handoff.recv().unwrap();
            unsafe { GetThreadPriority(thread) }
        });

        assert_eq!(wait_claimed.recv().unwrap(), THREAD_PRIORITY_ABOVE_NORMAL);
        claim_critical_role(
            &mut role.lock().unwrap(),
            unsafe { GetCurrentThreadId() },
            ThreadRole::CriticalRender,
            "RENDER",
            false,
        );
        handed_off.send(()).unwrap();
        assert_eq!(first.join().unwrap(), THREAD_PRIORITY_NORMAL);
        assert!(release_owner(&mut role.lock().unwrap()));
    }
    #[cfg(windows)]
    #[test]
    fn background_priority_is_restored_on_job_exit() {
        use windows_sys::Win32::System::Threading::{
            GetCurrentThread, GetThreadPriority, SetThreadPriority, THREAD_PRIORITY_BELOW_NORMAL,
            THREAD_PRIORITY_NORMAL,
        };

        let thread = unsafe { GetCurrentThread() };
        assert_ne!(
            unsafe { SetThreadPriority(thread, THREAD_PRIORITY_NORMAL) },
            0
        );
        let policy = BackgroundThreadPolicy {
            prior: None,
            prior_priority: enter_background_priority(),
            _thread_local: PhantomData,
        };
        assert_eq!(
            unsafe { GetThreadPriority(thread) },
            THREAD_PRIORITY_BELOW_NORMAL
        );
        drop(policy);
        assert_eq!(unsafe { GetThreadPriority(thread) }, THREAD_PRIORITY_NORMAL);
    }
}
