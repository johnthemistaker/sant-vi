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
        dirty: AtomicBool::new(false),
    })
}

fn rank(plan: &mut Plan, prior: &Rows) {
    let mut order: Vec<_> = prior.iter().filter(|(_, v)| v.score() >= 200_000).collect();
    order.sort_by_key(|(k, c)| (std::cmp::Reverse(c.score()), *k));
    // Reserve an ordered prefix for measured demand. Never remove a
    // static selection and do not let the prefix grow without bound.
    for v in plan.values_mut() {
        for x in [&mut v.base, &mut v.quad].into_iter().flatten() {
            *x += EXTRA;
        }
    }
    for (index, ((key, quad), _)) in order.into_iter().take(EXTRA).enumerate() {
        let c = plan.entry(key.clone()).or_insert(Choice::default());
        if *quad {
            c.quad = Some(index);
        } else {
            c.base = Some(index);
        }
    }
}
pub(super) fn restore(plan: &mut Plan) {
    if let Some(j) = JOURNAL.get_or_init(open) {
        rank(plan, &j.prior);
    }
}

pub(super) fn observe(p: &Pending, cached: u64, cold: u64, wait: u64) {
    let Some(Some(j)) = JOURNAL.get() else { return };
    if cached.max(cold).max(wait) < 20_000
        || p.asked.load(Acquire) == u64::MAX
        || !p.made.get().is_some_and(Option::is_some)
    {
        return;
    }
    let id = (
        p.base.as_deref().unwrap_or(p).key().to_owned(),
        p.base.is_some(),
    );
    let mut seen = j.seen.lock().unwrap_or_else(|e| e.into_inner());
    if seen.len() >= LIMIT && !seen.contains_key(&id) {
        return;
    }
    let e = seen.entry(id).or_default();
    e.cold = e.cold.max(cold.min(120_000_000));
    e.cached = e.cached.max(cached.min(120_000_000));
    e.wait = e.wait.max(wait.min(120_000_000));
    j.dirty.store(true, Release);
}
fn combine(old: &Rows, seen: &Rows) -> Rows {
    let mut combined = old.clone();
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
    let write = || -> std::io::Result<()> {
        let tmp = j
            .path
            .with_extension(format!("{}.partial", std::process::id()));
        let mut f = std::fs::File::create_new(&tmp)?;
        f.write_all(encode(&rows, &j.epoch).as_bytes())?;
        f.sync_data()?;
        drop(f);
        std::fs::rename(tmp, &j.path)
    };
    if let Err(error) = write() {
        j.dirty.store(true, Release);
        tracing::warn!(%error,"S3 cost checkpoint failed");
    }
}

// Family expansion is separate from the exact-key journal. Anchor it only
// in observed demand, never in work created by speculation itself.
pub(super) fn has_families() -> bool {
    JOURNAL
        .get()
        .and_then(Option::as_ref)
        .is_some_and(|j| !j.prior.is_empty())
}
pub(super) fn relatives(
    list: &[super::super::created::Listed],
    keys: &[String],
    plan: &Plan,
    drawn: &std::collections::HashSet<String>,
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
    for (_, quad, ids) in groups {
        for i in ids {
            if budget == 0 {
                return out;
            }
            let key = &keys[i];
            if drawn.contains(key) || plan.contains_key(key) {
                continue;
            }
            let mut c = Choice {
                base: Some(usize::MAX - 1),
                quad: None,
            };
            budget -= 1;
            if quad && budget > 0 {
                c.quad = Some(usize::MAX - 1);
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
