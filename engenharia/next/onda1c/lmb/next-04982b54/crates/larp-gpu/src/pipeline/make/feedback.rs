//! Opt-in, private cost journal. Only successful demand can teach a new key.
//! Never deserialize shader state or a driver blob from this file.
use super::{
    Pending,
    resident::{Choice, Plan},
};
use std::{
    collections::{BTreeMap, HashMap},
    io::{Read, Write},
    path::PathBuf,
    sync::{
        Mutex, OnceLock,
        atomic::{
            AtomicBool,
            Ordering::{AcqRel, Acquire, Release},
        },
    },
};

type Id = (String, bool);
type Rows = BTreeMap<Id, Cost>;
const LIMIT: usize = 4096;
const EXTRA: usize = 96;
const MAX_BYTES: u64 = 512 * 1024;
#[derive(Default, Clone, Copy, Debug, PartialEq)]
struct Cost {
    cached: u64,
    cold: u64,
    wait: u64,
    sessions: u32,
}
impl Cost {
    fn score(&self) -> u64 {
        // Driver time often lies *inside* a wait, never sum the two.
        self.wait.max(self.cold).max(self.cached) * (4 + u64::from(self.sessions.min(4)))
    }
}

struct Journal {
    path: PathBuf,
    epoch: String,
    prior: Rows,
    seen: Mutex<Rows>,
    staged: Mutex<Rows>,
    // Keep an exclusive Windows handle until process exit. A second runtime
    // in this campaign can still run, but must not rewrite the first journal.
    _owner: std::fs::File,
    dirty: AtomicBool,
}
static JOURNAL: OnceLock<Option<Journal>> = OnceLock::new();

fn hex(s: &str, n: usize) -> bool {
    s.len() == n
        && s.bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
}
fn decode(raw: &str, epoch: &str) -> Option<Rows> {
    let (head, body) = raw.split_once('\n')?;
    if raw.len() > MAX_BYTES as usize
        || head != format!("S3C1 {epoch} {}", blake3::hash(body.as_bytes()).to_hex())
    {
        return None;
    }
    let mut rows = Rows::new();
    for l in body.lines() {
        let mut f = l.split_ascii_whitespace();
        let key = f.next()?;
        let quad = match f.next()? {
            "0" => false,
            "1" => true,
            _ => return None,
        };
        let cost = Cost {
            cached: f.next()?.parse().ok()?,
            cold: f.next()?.parse().ok()?,
            wait: f.next()?.parse().ok()?,
            sessions: f.next()?.parse().ok()?,
        };
        if !hex(key, 32)
            || f.next().is_some()
            || cost.sessions == 0
            || cost.cached.max(cost.cold).max(cost.wait) > 120_000_000
            || rows.len() >= LIMIT
            || rows.insert((key.into(), quad), cost).is_some()
        {
            return None;
        }
    }
    Some(rows)
}
fn encode(rows: &Rows, epoch: &str) -> String {
    use std::fmt::Write;
    let mut body = String::new();
    for ((k, q), v) in rows {
        writeln!(
            body,
            "{k} {} {} {} {} {}",
            *q as u8, v.cached, v.cold, v.wait, v.sessions
        )
        .unwrap();
    }
    format!(
        "S3C1 {epoch} {}\n{body}",
        blake3::hash(body.as_bytes()).to_hex()
    )
}
fn open() -> Option<Journal> {
    let epoch = std::env::var("LARP_S3_COST_EPOCH").ok()?;
    if !hex(&epoch, 64) {
        return None;
    }
    let path = super::super::blobs::dir()?.join(format!("s3-cost-{epoch}.txt"));
    use std::os::windows::fs::OpenOptionsExt;
    let owner = std::fs::OpenOptions::new()
        .write(true)
        .create(true)
        .truncate(false)
        .share_mode(0)
        .open(path.with_extension("owner"))
        .ok()?;
    let prior = match std::fs::File::open(&path) {
        Ok(file) => {
            let mut raw = String::new();
            file.take(MAX_BYTES + 1).read_to_string(&mut raw).ok()?;
            let data = decode(&raw, &epoch);
            if data.is_none() {
                tracing::warn!("S3: invalid journal, preserving file and static plan");
            }
            data?
        }
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => Rows::new(),
        Err(_) => return None,
    };
    Some(Journal {
        path,
        epoch,
        prior,
        seen: Mutex::new(Rows::new()),
        staged: Mutex::new(Rows::new()),
        _owner: owner,
        dirty: AtomicBool::new(false),
    })
}

fn rank(plan: &mut Plan, prior: &Rows) -> usize {
    let mut order: Vec<_> = prior.iter().filter(|(_, v)| v.score() >= 200_000).collect();
    order.sort_by_key(|(k, c)| (std::cmp::Reverse(c.score()), *k));
    // Reserve an ordered prefix for measured demand. Never remove a
    // static selection and do not let the prefix grow without bound.
    for v in plan.values_mut() {
        for x in [&mut v.base, &mut v.quad].into_iter().flatten() {
            *x += EXTRA;
        }
    }
    let mut room = EXTRA;
    for (index, ((key, quad), _)) in order.into_iter().take(EXTRA).enumerate() {
        let old = plan.get(key).copied().unwrap_or_default();
        // dispatch implicitly queues the base of a quad. Budget it once.
        let added = usize::from(old.base.is_none() && old.quad.is_none())
            + usize::from(*quad && old.quad.is_none());
        if added > room {
            continue;
        }
        room -= added;
        let c = plan.entry(key.clone()).or_default();
        if *quad {
            c.quad = Some(index);
        } else {
            c.base = Some(index);
        }
    }
    room
}

mod refill;
pub(super) use refill::{supplement,refill_enabled};

pub(super) fn restore(plan: &mut Plan) {
    if let Some(j) = JOURNAL.get_or_init(open) {
        let room = rank(plan, &j.prior);
        if std::env::var_os("LARP_S31_REFILL").is_some_and(|s| s == "1") {
            let _ = refill::ROOM.set(room);
        }
    }
}

/// Only the thread winning the first-demand CAS reports its observation.
/// A publication racing that observer is a miss at the initial probe.
pub(super) fn first_use(p: &Pending, frame: u64, published: bool, ready: bool) {
    static LOG: OnceLock<bool> = OnceLock::new();
    if *LOG.get_or_init(|| std::env::var_os("LARP_S31_FIRST_USE").is_some_and(|v| v=="1")) {
        let base = p.base.as_deref().unwrap_or(p);
        tracing::info!(key=%p.key, base=%base.key, quad=p.base.is_some(), frame, published, ready, "S31 first demand");
    }
}

fn record(rows: &mut Rows, id: Id, v: Cost) -> bool {
    if rows.len() >= LIMIT && !rows.contains_key(&id) {
        let Some((weak, c)) = rows.iter().min_by_key(|(_, c)| c.score()) else {
            return false;
        };
        if c.score() >= v.score() {
            return false;
        }
        let weak = weak.clone();
        rows.remove(&weak);
    }
    let e = rows.entry(id).or_default();
    e.cached = e.cached.max(v.cached);
    e.cold = e.cold.max(v.cold);
    e.wait = e.wait.max(v.wait);
    true
}

pub(super) fn enabled() -> bool {
    JOURNAL.get().is_some_and(Option::is_some)
}

/// A fast prebuilt hit still confirms its original driver cost. When a
/// bounded wait ends before publication, retain it only until success.
/// The same lock protects both directions of the demand/publication race.
pub(super) fn observe(p: &Pending, cached: u64, cold: u64, wait: u64) {
    let Some(Some(j)) = JOURNAL.get() else { return };
    let id = (
        p.base.as_deref().unwrap_or(p).key().to_owned(),
        p.base.is_some(),
    );
    let mut staged = j.staged.lock().unwrap_or_else(|e| e.into_inner());
    let mut cost = staged.remove(&id).unwrap_or_default();
    cost.cached = cost.cached.max(cached.min(120_000_000));
    cost.cold = cost.cold.max(cold.min(120_000_000));
    cost.wait = cost.wait.max(wait.min(120_000_000));
    if cost.cached.max(cost.cold).max(cost.wait) < 20_000 {
        return;
    }
    if p.made.get().is_some_and(Option::is_none) {
        return;
    }
    if p.asked.load(Acquire) == u64::MAX || p.made.get().is_none() {
        record(&mut staged, id, cost);
        return;
    }
    drop(staged);
    if record(
        &mut j.seen.lock().unwrap_or_else(|e| e.into_inner()),
        id,
        cost,
    ) {
        j.dirty.store(true, Release);
    }
}
fn combine(old: &Rows, seen: &Rows) -> Rows {
    let mut combined = old.clone();
    // At most once per new session, never once per checkpoint.
    for (id, c) in &mut combined {
        if !seen.contains_key(id) {
            c.cached = c.cached * 7 / 8;
            c.cold = c.cold * 7 / 8;
            c.wait = c.wait * 7 / 8;
            c.sessions = c.sessions.saturating_sub(1).max(1);
        }
    }
    for (k, v) in seen {
        let e = combined.entry(k.clone()).or_default();
        e.cached = e.cached.max(v.cached);
        e.cold = e.cold.max(v.cold);
        e.wait = e.wait.max(v.wait);
        e.sessions = e.sessions.saturating_add(1);
    }
    if combined.len() > LIMIT {
        let mut v: Vec<_> = combined.into_iter().collect();
        v.sort_by_key(|(_, c)| std::cmp::Reverse(c.score()));
        combined = v.into_iter().take(LIMIT).collect();
    }
    combined
}
pub(in crate::pipeline) fn dirty() -> bool {
    JOURNAL
        .get()
        .and_then(Option::as_ref)
        .is_some_and(|j| j.dirty.load(Acquire))
}
/// Called only under the existing save serializer. Checkpoint from the
/// immutable start snapshot to count a key at most once per process.
pub(in crate::pipeline) fn checkpoint() {
    let Some(Some(j)) = JOURNAL.get() else { return };
    if !j.dirty.swap(false, AcqRel) {
        return;
    }
    let snapshot = j.seen.lock().unwrap_or_else(|e| e.into_inner()).clone();
    let rows = combine(&j.prior, &snapshot);
    if let Err(error) = atomic_write(&j.path, encode(&rows, &j.epoch).as_bytes(), |_| Ok(())) {
        j.dirty.store(true, Release);
        tracing::warn!(%error,"S3 cost checkpoint failed");
    }
}

fn atomic_write(
    path: &std::path::Path,
    bytes: &[u8],
    after: impl FnOnce(&std::path::Path) -> std::io::Result<()>,
) -> std::io::Result<()> {
    use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
    static SERIAL: AtomicU64 = AtomicU64::new(0);
    let (tmp, mut f) = loop {
        let tmp = path.with_extension(format!(
            "{}.{}.partial",
            std::process::id(),
            SERIAL.fetch_add(1, Relaxed)
        ));
        match std::fs::File::create_new(&tmp) {
            Ok(f) => break (tmp, f),
            Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => continue,
            Err(e) => return Err(e),
        }
    };
    let result = (move |tmp: &std::path::Path| {
        f.write_all(bytes)?;
        f.sync_data()?;
        drop(f);
        after(tmp)?;
        std::fs::rename(tmp, path)
    })(&tmp);
    if result.is_err() {
        let _ = std::fs::remove_file(tmp);
    }
    result
}

// Family expansion is separate from the exact-key journal. Anchor it only
// in observed demand, never in work created by speculation itself.
pub(super) fn has_families() -> bool {
    std::env::var_os("LARP_S3_FAMILIES").is_some_and(|s| s == "1")
        && JOURNAL
            .get()
            .and_then(Option::as_ref)
            .is_some_and(|j| !j.prior.is_empty())
}
pub(super) fn relatives(
    list: &[super::super::created::Listed],
    keys: &[String],
    plan: &Plan,
    drawn: &std::collections::HashSet<String>,
    quads: &std::collections::HashSet<String>,
) -> HashMap<usize, Choice> {
    let mut out = HashMap::new();
    let Some(Some(j)) = JOURNAL.get() else {
        return out;
    };
    if j.prior.is_empty() {
        return out;
    }
    let mut slow = HashMap::new();
    for ((key, quad), cost) in &j.prior {
        if cost.score() < 2_000_000 {
            continue;
        }
        let x = slow.entry(key.as_str()).or_insert((0u64, false));
        x.0 = x.0.max(cost.score());
        x.1 |= *quad;
    }
    let mut families = HashMap::new();
    for (row, key) in list.iter().zip(keys) {
        if matches!(&row.shaders[..], [("compute", _)]) || row.shaders.is_empty() {
            continue;
        }
        if let Some(&(score, quad)) = slow.get(key.as_str()) {
            let entry = families
                .entry(row.shaders.as_slice())
                .or_insert((0u64, false, Vec::new()));
            entry.0 = entry.0.max(score);
            entry.1 |= quad;
        }
    }
    for (i, row) in list.iter().enumerate() {
        if let Some((_, _, ids)) = families.get_mut(row.shaders.as_slice())
            && ids.len() <= 8
        {
            ids.push(i);
        }
    }
    let mut groups: Vec<_> = families.into_values().filter(|x| x.2.len() <= 8).collect();
    groups.sort_unstable_by_key(|x| (std::cmp::Reverse(x.0), x.2[0]));
    let mut budget = 32;
    let mut unique = std::collections::HashSet::new();
    for (_, quad, ids) in groups {
        for i in ids {
            if budget == 0 {
                return out;
            }
            let key = &keys[i];
            if drawn.contains(key)
                || quads.contains(key)
                || plan.contains_key(key)
                || !unique.insert(key)
            {
                continue;
            }
            let mut c = Choice {
                base: Some(usize::MAX),
                quad: None,
            };
            budget -= 1;
            if quad && budget > 0 {
                c.quad = Some(usize::MAX);
                budget -= 1;
            }
            out.insert(i, c);
        }
    }
    out
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn s3_history_is_bounded_versioned_and_idempotent() {
        let epoch = "a".repeat(64);
        let key = "b".repeat(32);
        let obs = Rows::from([(
            (key.clone(), true),
            Cost {
                wait: 5_000_000,
                cached: 4_900_000,
                cold: 0,
                sessions: 0,
            },
        )]);
        let prior = combine(&Rows::new(), &obs);
        let raw = encode(&prior, &epoch);
        assert_eq!(decode(&raw, &epoch), Some(prior.clone()));
        assert!(decode(&raw, "bad").is_none());
        assert!(decode(&(raw.clone() + "!"), &epoch).is_none());
        let dup = raw.split_once('\n').unwrap().1.repeat(2);
        assert!(
            decode(
                &format!(
                    "S3C1 {epoch} {}\n{dup}",
                    blake3::hash(dup.as_bytes()).to_hex()
                ),
                &epoch
            )
            .is_none()
        );
        let one = combine(&prior, &obs);
        assert_eq!(one, combine(&prior, &obs));
        assert_eq!(one[&(key.clone(), true)].sessions, 2);
        let mut p = Plan::from([(
            key.clone(),
            Choice {
                base: Some(1),
                quad: None,
            },
        )]);
        rank(&mut p, &prior);
        assert_eq!(p[&key].quad, Some(0));
        assert_eq!(p[&key].base, Some(EXTRA + 1));
        assert_eq!(p[&key].base_rank(), Some(0));
        let many: Rows = (0..LIMIT + 40)
            .map(|i| {
                (
                    (format!("{i:032x}"), false),
                    Cost {
                        wait: 50_000 + i as u64,
                        sessions: 1,
                        ..Cost::default()
                    },
                )
            })
            .collect();
        let kept = combine(&many, &Rows::new());
        assert_eq!(kept.len(), LIMIT);
        let mut p = Plan::new();
        rank(&mut p, &kept);
        assert_eq!(p.len(), EXTRA);
        assert_eq!(p[&format!("{:032x}", LIMIT + 39)].base, Some(0));
    }
}

#[cfg(test)]
#[test]
#[ignore = "metadata-only real index and journal, isolated directory"]
fn s3_private_catalog() {
    use super::super::{blobs, created};
    let dir = std::path::PathBuf::from(std::env::var_os("SANT_S3_FIXTURE").unwrap());
    assert!(dir.is_absolute() && dir.ends_with("offline-plan"));
    blobs::use_pipeline_cache(dir.clone());
    let list = created::list();
    let loaded = created::containers();
    let keys: Vec<_> = list.iter().map(|row| row.key()).collect();
    let plan = super::resident::plan().expect("verified catalog");
    let mut found = std::collections::BTreeSet::new();
    for (k, row) in keys.iter().zip(&list) {
        let Some(c) = plan.get(k) else { continue };
        assert!(row.shaders.iter().all(|(_, key)| loaded.contains_key(key)));
        if c.base.is_some() {
            found.insert((k.clone(), false));
        }
        if c.quad.is_some() {
            assert!(!matches!(&row.shaders[..], [("compute", _)]));
            found.insert((k.clone(), true));
        }
    }
    let count: usize = plan
        .values()
        .map(|c| usize::from(c.base.is_some()) + usize::from(c.quad.is_some()))
        .sum();
    assert_eq!(list.len(), 83560);
    assert_eq!(count, 3926);
    assert_eq!(found.len(), count);
    let approach = "b281512e131e4f4fba657bf70ab0bc49".to_owned();
    let bridge = "10199eec0965590cb71d34fc058c4b13".to_owned();
    assert!(found.contains(&(approach.clone(), false)) && found.contains(&(bridge.clone(), false)));
    let j = JOURNAL.get().unwrap().as_ref().unwrap();
    assert_eq!(j.prior.len(), 2);
    assert_eq!(plan[&approach].base, Some(1));
    assert_eq!(plan[&bridge].base, Some(0));
    let mut omitted = plan.clone();
    let sibling = "a7267e5b7a32d851029bd4fbc52ef523";
    omitted.remove(sibling);
    let family = relatives(
        &list,
        &keys,
        &omitted,
        &std::collections::HashSet::new(),
        &std::collections::HashSet::new(),
    );
    assert!(family.keys().any(|i| keys[*i] == sibling));
    assert!(family.len() <= 32);
    let skip = relatives(
        &list,
        &keys,
        &omitted,
        &Default::default(),
        &std::collections::HashSet::from([sibling.to_owned()]),
    );
    assert!(!skip.keys().any(|i| keys[*i] == sibling));
    assert!(family.values().all(|c| c.base == Some(usize::MAX)));
    assert!(open().is_none(), "exclusive writer");
    assert!(j.path.starts_with(&dir));
    use std::os::windows::fs::OpenOptionsExt;
    let original = std::fs::read(&j.path).unwrap();
    let exclusive = std::fs::OpenOptions::new().read(true).share_mode(0).open(&j.path).unwrap();
    j.dirty.store(true, Release);
    checkpoint();
    assert!(dirty(), "failed rename must be retried");
    drop(exclusive);
    assert_eq!(std::fs::read(&j.path).unwrap(),original);
    checkpoint();
    assert!(!dirty());
    assert!(!dir.read_dir().unwrap().flatten().any(|e|e.path().extension().is_some_and(|x|x=="partial")));
    let mut rows = j.seen.lock().unwrap();
    rows.insert(
        (bridge.clone(), false),
        Cost {
            wait: 100000,
            ..Cost::default()
        },
    );
    drop(rows);
    for _ in 0..2 {
        j.dirty.store(true, Release);
        checkpoint();
        assert!(!dirty());
        let read = decode(&std::fs::read_to_string(&j.path).unwrap(), &j.epoch).unwrap();
        assert_eq!(read[&(bridge.clone(), false)].sessions, 2);
    }
    println!(
        "S3_CATALOG rows={} keys={} containers={} family={} restored_priority=ok disk_roundtrip=ok",
        list.len(),
        count,
        loaded.len(),
        family.len()
    );
}

#[cfg(test)]
#[test]
fn s3_retry_and_rename() {
    let root = std::env::temp_dir().join(format!(
        "s3-checkpoint-{}-{}",
        std::process::id(),
        std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .unwrap()
            .as_nanos()
    ));
    std::fs::create_dir(&root).unwrap();
    let path = root.join("cost.txt");
    atomic_write(&path, b"old", |_| Ok(())).unwrap();
    assert!(
        atomic_write(&path, b"bad", |_| Err(std::io::Error::other(
            "synthetic failure"
        )))
        .is_err()
    );
    assert!(atomic_write(&root, b"bad", |_| Ok(())).is_err());
    assert_eq!(std::fs::read(&path).unwrap(), b"old");
    atomic_write(&path, b"new", |_| Ok(())).unwrap();
    assert_eq!(std::fs::read(&path).unwrap(), b"new");
    assert_eq!(std::fs::read_dir(&root).unwrap().count(), 1);
    std::fs::remove_file(path).unwrap();
    std::fs::remove_dir(root).unwrap();
}
#[cfg(test)]
#[test]
fn s3_late_expensive_request_and_pair_limit() {
    let mut rows = Rows::new();
    for i in 0..LIMIT {
        record(
            &mut rows,
            (format!("{i:032x}"), true),
            Cost {
                cold: 60000,
                sessions: 1,
                ..Cost::default()
            },
        );
    }
    let key = ("e".repeat(32), true);
    assert!(record(
        &mut rows,
        key.clone(),
        Cost {
            wait: 4700948,
            sessions: 1,
            ..Cost::default()
        }
    ));
    assert!(rows.contains_key(&key));
    assert_eq!(rows.len(), LIMIT);
    let mut p = Plan::new();
    rank(&mut p, &rows);
    assert_eq!(p.len() * 2, EXTRA);
    assert_eq!(p[&key.0].quad, Some(0));
    let p = Pending::new(vec![], None);
    p.mark_family();
    assert!(!p.should_preload_keep());
    p.mark_preload_drawn();
    p.mark_family();
    assert_eq!(p.preload_tier(), super::TIER_DRAWN);
}
