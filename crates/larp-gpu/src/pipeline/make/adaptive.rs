//! Cost feedback for lazy PSOs. Session-local observations are never cache
//! entries. They cannot bypass shader, state or driver validation. A private
//! opt-in training pass imports them into a NEW sparse catalogue offline.
use super::Pending;
use std::collections::BTreeMap;
use std::io::Write;
use std::sync::{
    Mutex, OnceLock,
    atomic::{AtomicBool, AtomicU64, Ordering::*},
};

pub(crate) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_PSO_ADAPTIVE").is_some_and(|v| v == "1"))
}

#[derive(Default, Clone)]
struct Entry {
    first: Option<u64>,
    attempts: u32,
    cached: u64,
    cold: u64,
    dxil: u64,
    blocked: u64,
    hit: bool,
}
type Rows = BTreeMap<(String, bool), Entry>;
static ROWS: Mutex<Rows> = Mutex::new(BTreeMap::new());
static DIRTY: AtomicBool = AtomicBool::new(false);
static WORLD: AtomicBool = AtomicBool::new(false);
static ACTIVE: AtomicU64 = AtomicU64::new(0);
static LAST: u64 = 25000;
static SILENCE: AtomicU64 = AtomicU64::new(0);

pub(super) fn world() {
    if enabled() {
        WORLD.store(true, Release);
    }
}
pub(super) fn lanes() -> usize {
    if enabled() && WORLD.load(Acquire) {
        1
    } else {
        super::ahead::LANES
    }
}
pub(super) fn busy() -> bool {
    enabled() && (ACTIVE.load(Acquire) > 0 || crate::f2::us() < SILENCE.load(Acquire))
}

pub(super) struct Demand<'a>(&'a Pending, u64);
pub(super) fn enter(p: &Pending) -> Option<Demand<'_>> {
    if !enabled() {
        return None;
    }
    ACTIVE.fetch_add(1, AcqRel);
    Some(Demand(p, crate::f2::us()))
}
impl Drop for Demand<'_> {
    fn drop(&mut self) {
        let now = crate::f2::us();
        let waited = now.saturating_sub(self.1);
        if waited >= 2000 {
            SILENCE.fetch_max(now + LAST, Release);
        }
        ACTIVE.fetch_sub(1, AcqRel);
        let p = self.0;
        let key = p.base.as_ref().map_or(p.key(), |b| b.key());
        update(key, p.base.is_some(), |e| {
            let frame = p.asked.load(Acquire);
            if frame != u64::MAX {
                e.first = Some(frame);
            }
            e.blocked = e.blocked.max(waited);
        });
    }
}
fn update(base: &str, quad: bool, change: impl FnOnce(&mut Entry)) {
    let mut rows = ROWS.lock().unwrap_or_else(|e| e.into_inner());
    let k = (base.to_owned(), quad);
    if rows.len() >= 8192 && !rows.contains_key(&k) {
        return;
    }
    change(rows.entry(k).or_default());
    DIRTY.store(true, Release);
}
pub(crate) fn observed(base: &str, quad: bool, action: &str, source: &str, times: [u64; 7]) {
    if !matches!(
        action,
        "retained" | "published" | "handoff" | "retention_limit" | "dxil_ready_deferred"
    ) {
        return;
    }
    update(base, quad, |e| {
        // A later take() publishes an existing object. A deferred
        // translation has not reached Create yet. Count physical creates.
        if source != "retained" && action != "dxil_ready_deferred" {
            e.attempts = e.attempts.saturating_add(1);
        }
        e.cached = e.cached.max(times[4]);
        e.cold = e.cold.max(times[5]);
        e.dxil = e.dxil.max(times[0]);
        e.hit |= source == "retained";
    });
}
pub(super) fn dirty() -> bool {
    DIRTY.load(Acquire)
}
pub(super) fn save() {
    if !enabled() || !DIRTY.swap(false, AcqRel) {
        return;
    }
    let Some(path) = std::env::var_os("LARP_PSO_OBSERVATIONS").map(std::path::PathBuf::from) else {
        return;
    };
    let Ok(epoch) = std::env::var("LARP_PSO_EPOCH") else {
        return;
    };
    if epoch.len() != 64 || !epoch.bytes().all(|x| x.is_ascii_hexdigit()) {
        return;
    }
    let copy = ROWS.lock().unwrap_or_else(|e| e.into_inner()).clone();
    let mut body = String::new();
    for ((base, q), r) in copy {
        use std::fmt::Write as _;
        let _ = writeln!(
            body,
            "{base} {} {} {} {} {} {} {} {}",
            q as u8,
            r.first.unwrap_or(u64::MAX),
            r.attempts,
            r.cached,
            r.cold,
            r.dxil,
            r.blocked,
            r.hit as u8
        );
    }
    let write = || -> std::io::Result<()> {
        let temp = path.with_extension(format!("{}.new", std::process::id()));
        let mut file = std::fs::File::create(&temp)?;
        writeln!(
            file,
            "SANTCOST1 {epoch} {}",
            blake3::hash(body.as_bytes()).to_hex()
        )?;
        file.write_all(body.as_bytes())?;
        file.sync_data()?;
        drop(file);
        std::fs::rename(temp, &path)
    };
    if let Err(e) = write() {
        DIRTY.store(true, Release);
        tracing::warn!(error=%e,"PSO feedback not saved");
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub(super) enum Pressure {
    Normal,
    Target,
    Budget,
    Severe,
    Critical,
}
pub(super) fn pressure(commit: Option<u64>, m: Option<crate::cardmem::Figures>) -> Pressure {
    let Some(m) = m else {
        return Pressure::Critical;
    };
    if commit.is_none_or(|c| c < super::COMMIT_LOW_BYTES) || m.budget == 0 {
        return Pressure::Critical;
    }
    // Two internal reserve widths over budget: shed all but a small
    // emergency tier. Commit starvation always bypasses every floor.
    if m.used.saturating_sub(m.budget) >= (m.budget / 8).max(1) {
        Pressure::Severe
    } else if m.used >= m.budget {
        Pressure::Budget
    } else if m.used >= m.target() {
        Pressure::Target
    } else {
        Pressure::Normal
    }
}
/// Charges in decreasing value order. A small number of large objects
/// must never evade the byte limit. Keep both a count and an estimated
/// byte bound; these are not physical DXGI allocation measurements.
pub(super) fn cut(
    pressure: Pressure,
    charges: impl ExactSizeIterator<Item = u64>,
) -> usize {
    let n = charges.len();
    let (objects, bytes, steps, burst) = match pressure {
        Pressure::Normal => return 0,
        Pressure::Target => (64, 16 << 20, 4, 8),
        Pressure::Budget => (32, 8 << 20, 3, 16),
        Pressure::Severe => (8, 2 << 20, 3, 16),
        Pressure::Critical => return n,
    };
    let mut total = 0u64;
    let keep = charges.take(objects).take_while(|cost| {
        total = total.saturating_add(*cost);
        total <= bytes
    }).count();
    (n - keep).div_ceil(steps).min(burst)
}

pub(super) fn value(phase: u8, weight: u32, bytes: u64, world: bool) -> u64 {
    let phase_bonus = if world && phase == 0 { 1 } else { 2 };
    (weight as u64).saturating_mul(phase_bonus) * 1024 / (16 + bytes.div_ceil(65536))
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn budget_does_not_empty_the_city_shelf() {
        let small = || std::iter::repeat_n(128 << 10, 47);
        assert_eq!(cut(Pressure::Normal, small()), 0);
        assert_eq!(cut(Pressure::Target, small()), 0);
        assert_eq!(cut(Pressure::Budget, small()), 5);
        assert_eq!(cut(Pressure::Severe, small()), 13);
        assert_eq!(cut(Pressure::Critical, small()), 47);
        assert!(value(2, 3600, 200000, true) > value(0, 350, 80000, true));
    }
    #[test]
    fn trim_limits_charges_and_keeps_the_highest_ranked_prefix() {
        for (level, expected) in [
            (Pressure::Target, 16), (Pressure::Budget, 8),
            (Pressure::Severe, 2), (Pressure::Critical, 0),
        ] {
            let mut charges = vec![1 << 20; 96];
            for _ in 0..64 {
                let count = cut(level, charges.iter().copied());
                assert!(count <= 16 || level == Pressure::Critical);
                if count == 0 { break; }
                charges.truncate(charges.len() - count);
            }
            assert_eq!(charges.len(), expected);
        }
        assert_eq!(cut(Pressure::Budget, [9 << 20].into_iter()), 1);
        assert_eq!(cut(Pressure::Budget, [5 << 20, 3 << 20].into_iter()), 0);
        assert_eq!(cut(Pressure::Budget, [1, u64::MAX].into_iter()), 1);
    }

    #[test]
    fn count_create_once_and_preserve_deferred_translation() {
        let key = "0123456789abcdef0123456789abcdef";
        for (action,source,dxil,cached) in [
            ("dxil_ready_deferred","",57000,0),
            ("retained","disk",3,312000),
            ("published","retained",0,0),
        ] {
            observed(key,true,action,source,[dxil,0,0,0,cached,0,0]);
        }
        let row = ROWS.lock().unwrap().remove(&(key.to_owned(),true)).unwrap();
        assert_eq!((row.attempts,row.cached,row.dxil,row.hit),(1,312000,57000,true));
    }

    #[test]
    fn unknown_limits_fail_closed() {
        let mut m = crate::cardmem::Figures {
            used: 0,
            budget: 7042 << 20,
            system: 7042 << 20,
        };
        assert_eq!(pressure(None, Some(m)), Pressure::Critical);
        assert_eq!(pressure(Some(6 << 30), None), Pressure::Critical);
        m.used = m.target();
        assert_eq!(pressure(Some(6 << 30), Some(m)), Pressure::Target);
        m.used = m.budget;
        assert_eq!(pressure(Some(6 << 30), Some(m)), Pressure::Budget);
        m.used += m.budget / 8;
        assert_eq!(pressure(Some(6 << 30), Some(m)), Pressure::Severe);
        assert_eq!(pressure(Some(1 << 30), Some(m)), Pressure::Critical);
    }
}
