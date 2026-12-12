//! Split a large immediate title submission at dependency-closed list
//! boundaries so the GPU can run one group while the CPU prepares the next.
//! Each group uses the normal late flight path. The title queue and host
//! submission locks keep the groups ordered across concurrent calls.
//!
//! A cut must keep unknown title writes and setup syncs in the first group.
//! Later preparations must neither change what an earlier preparation
//! reads nor consume writes produced by an earlier group's flight. Duplicate
//! title lists use the original batch so they share their detached recording.
//!
//! `LARP_SEND_AS_PREPARED` defaults to live. Set it to `0` or `off` to disable
//! splitting, or `report` to time proposed cuts in a single submission.
//! `LARP_SEND_AS_PREPARED_PARTS` allows two or three groups. The default three
//! target a quarter, a quarter and a half of the batch's preparation weight.

use std::cell::RefCell;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};
use std::sync::{Mutex, OnceLock};
use std::time::Instant;

use crate::object::This;

const OFF: u8 = 0;
const REPORT: u8 = 1;
const LIVE: u8 = 2;

/// A call below this weight (steps and 64 KiB units of bytes) is not split.
/// Defaults to 512 on <=12T CPUs to avoid over-splitting into 6-8 submits/frame
/// while CPU-bound, and 256 on larger CPUs (`LARP_SEND_AS_PREPARED_MIN_WEIGHT`).
fn min_weight() -> u64 {
    static MIN: OnceLock<u64> = OnceLock::new();
    *MIN.get_or_init(|| {
        std::env::var("LARP_SEND_AS_PREPARED_MIN_WEIGHT")
            .ok()
            .and_then(|v| v.trim().parse().ok())
            .unwrap_or_else(|| {
                let logical = std::thread::available_parallelism().map_or(8, |n| n.get());
                if logical <= 12 { 512 } else { 256 }
            })
    })
}

/// Boundaries looked at and found not closed, at most, in one call.
const MAX_TRIES: usize = 4;

/// The switch's value, read once.
fn mode() -> u8 {
    static MODE: OnceLock<u8> = OnceLock::new();
    *MODE.get_or_init(|| {
        let m = match std::env::var("LARP_SEND_AS_PREPARED").unwrap_or_default().trim().to_ascii_lowercase().as_str() {
            "0" | "off" => OFF,
            "report" => REPORT,
            _ => LIVE,
        };
        if m != OFF {
            FIRST_FRAME.store(crate::frame::current(), Relaxed);
            tracing::info!(
                mode = name(m),
                parts = parts(),
                min_weight = min_weight(),
                "send as prepared: {}",
                if m == REPORT {
                    "groups planned and timed, behaviour unchanged"
                } else {
                    "each group of a submission goes to the queue once prepared"
                }
            );
        }
        m
    })
}

fn name(m: u8) -> &'static str {
    match m {
        REPORT => "report",
        LIVE => "1",
        _ => "off",
    }
}

/// `LARP_SEND_AS_PREPARED_PARTS`: the most groups a call is split into.
/// Defaults to 2 on <=12T CPUs (cuts extra ExecuteCommandLists overhead while
/// still overlapping GPU work) and 3 on >12T CPUs.
fn parts() -> usize {
    static PARTS: OnceLock<usize> = OnceLock::new();
    *PARTS.get_or_init(|| {
        let default = if std::thread::available_parallelism().map_or(8, |n| n.get()) <= 12 {
            2usize
        } else {
            3usize
        };
        std::env::var("LARP_SEND_AS_PREPARED_PARTS")
            .ok()
            .and_then(|v| v.trim().parse().ok())
            .unwrap_or(default)
            .clamp(2, 3)
    })
}

// The counters, since the start.
const CALLS: usize = 0;
const SMALL: usize = 1;
const SPLIT: usize = 2;
const GROUPS: usize = 3;
const EARLY: usize = 4;
const ADVANCE_US: usize = 5;
const SUBMITS: usize = 6;
const OUTSIDE_US: usize = 7;
const PLAN_US: usize = 8;
// Cut-offs: a boundary where a cut was due and could not be made, by the
// first reason found (in this order).
const CUT_TWICE: usize = 9;
const CUT_RUN: usize = 10;
const CUT_TITLE_WRITE: usize = 11;
const CUT_READ_REFRESH: usize = 12;
const CUT_READ_FILL: usize = 13;
const CUT_READ_HOST: usize = 14;
const CUT_READ_COPY: usize = 15;
const MISSED: usize = 16;
const LATER_BLOCKED: usize = 17;
const UNMATCHED: usize = 18;
const ORDER_BAD: usize = 19;
const DEP_UNSENT: usize = 20;
const N: usize = 21;

static TOTAL: [AtomicU64; N] = [const { AtomicU64::new(0) }; N];
static FIRST_FRAME: AtomicU64 = AtomicU64::new(0);

fn add(i: usize, n: u64) {
    TOTAL[i].fetch_add(n, Relaxed);
}

/// Says a must-be-zero event, the first few times.
fn said(counter: &str, what: std::fmt::Arguments) {
    static SAID: AtomicU64 = AtomicU64::new(0);
    if SAID.fetch_add(1, Relaxed) < 40 {
        tracing::warn!("send as prepared (LARP_SEND_AS_PREPARED={}): {counter}: {what}", name(mode()));
    }
}

fn reason_name(r: usize) -> &'static str {
    match r {
        CUT_TWICE => "a list named twice",
        CUT_RUN => "a later list may write unknown title memory or order the submission across queues",
        CUT_TITLE_WRITE => "a later preparation writes what an earlier list reads",
        CUT_READ_REFRESH => "a later refresh of another copy over what an earlier list's shaders write",
        CUT_READ_FILL => "a later fill reads what an earlier list writes",
        CUT_READ_HOST => "a later read on the CPU of what an earlier list writes",
        CUT_READ_COPY => "a later title buffer copy touches what an earlier list writes",
        _ => "?",
    }
}

// Read kinds of a list's steps.
const K_REFRESH: u8 = 0;
const K_FILL: u8 = 1;
const K_HOST: u8 = 2;
const K_COPY: u8 = 3;

/// What a title list's host lists do at submission, as the checks need it.
#[derive(Default)]
struct Summary {
    weight: u64,
    /// A step that may write title memory anywhere.
    run: bool,
    /// What its steps read: (copy for a refresh, else 0; from; to; kind).
    reads: Vec<(usize, usize, usize, u8)>,
    /// What it writes for later preparation to see: shaders' declared
    /// writes, read-backs, card copies (owner, from, to; owner 0 matches
    /// every copy).
    writes: Vec<(usize, usize, usize)>,
    /// Title memory its buffer copies write (from, to).
    title_writes: Vec<(usize, usize)>,
}

/// The summary of `hosts` (one title list's host lists). With `line` (the
/// flights' writes in the air, joined, and by copy), what planning may take
/// to the card is counted among the writes: copies that meet the flights'
/// writes, and the bytes other copies' flights write under a refresh (a
/// refresh followed by card copies closes them as that copy's writes).
fn summary(hosts: &[&super::HostList], line: Option<(&[(usize, usize)], &[(usize, usize, usize)])>) -> Summary {
    use super::Step;
    let mut s = Summary::default();
    for h in hosts {
        let d = h.deferred();
        s.weight += 1;
        for step in &d.copies {
            s.weight += 1;
            match step {
                &Step::Copy(dst, src, len, _) => {
                    s.weight += (len >> 16) as u64;
                    s.reads.push((0, src, src + len, K_COPY));
                    s.reads.push((0, dst, dst + len, K_COPY));
                    s.title_writes.push((dst, dst + len));
                    // A copy may move to the card when it meets a flight.
                    s.writes.push((0, dst, dst + len));
                }
                &Step::Fill(_, src, len, _) => {
                    s.weight += (len >> 16) as u64;
                    s.reads.push((0, src, src + len, K_FILL));
                }
                &Step::HostRead(src, len, _) => s.reads.push((0, src, src + len, K_HOST)),
                Step::Refresh(copy, address, len, _) | Step::Exact(copy, address, len, _) => {
                    let (from, to) = (*address, *address + *len);
                    let mine = std::sync::Arc::as_ptr(copy) as usize;
                    s.reads.push((mine, from, to, K_REFRESH));
                    if matches!(step, Step::Refresh(..))
                        && let Some((w, by)) = line
                        && super::touches_other(w, by, mine, from, to)
                    {
                        // This may update a GPU-visible copy during
                        // preparation, ahead of every list in the group.
                        s.title_writes.push((from, to));
                        for &(o, a, b) in by.iter().filter(|&&(o, a, b)| o != mine && a < to && from < b) {
                            s.writes.push((o, a.max(from), b.min(to)));
                        }
                    }
                }
                Step::GpuWrite(copy, address, len) => {
                    s.writes.push((std::sync::Arc::as_ptr(copy) as usize, *address, *address + *len));
                }
                Step::Run(_) => s.run = true,
                Step::Host(_) => {}
            }
        }
        s.writes.extend(d.writes.iter().map(|&(at, _, len)| (0, at, at.saturating_add(len))));
        for &(_, at, [row, rows, pitch]) in d.backs.iter() {
            if row > 0 && rows > 0 {
                let span = rows.saturating_sub(1).saturating_mul(pitch).saturating_add(row);
                s.writes.push((0, at, at.saturating_add(span)));
            }
        }
    }
    s
}

/// The prefix's writes and reads, joined, for the checks of what follows.
#[derive(Default)]
struct Prefix {
    written: Vec<(usize, usize)>,
    by_copy: Vec<(usize, usize, usize)>,
    read: Vec<(usize, usize)>,
}

impl Prefix {
    fn take(&mut self, summaries: &[Summary]) {
        let writes = || summaries.iter().flat_map(|s| s.writes.iter().copied());
        super::join_ranges(&mut self.written, writes().map(|(_, a, b)| (a, b)));
        super::join_copy_ranges(&mut self.by_copy, writes());
        super::join_ranges(
            &mut self.read,
            summaries.iter().flat_map(|s| s.reads.iter().map(|&(_, a, b, _)| (a, b))),
        );
    }
}

/// Whether `copy`'s refresh of `[from, to)` meets a write of another copy
/// (owner 0, a read-back or a card copy of unknown copy, is another to every
/// copy: a copy is never at address 0).
fn meets_other(p: &Prefix, copy: usize, from: usize, to: usize) -> bool {
    super::touches_other(&p.written, &p.by_copy, copy, from, to)
}

/// Why `rest` is not closed against the prefix `p`, if it is not.
fn rest_reason(p: &Prefix, rest: &[Summary]) -> Option<usize> {
    if rest.iter().any(|s| s.run) {
        return Some(CUT_RUN);
    }
    if rest.iter().flat_map(|s| s.title_writes.iter()).any(|&(a, b)| super::touches(&p.read, a, b)) {
        return Some(CUT_TITLE_WRITE);
    }
    if p.written.is_empty() {
        return None;
    }
    for s in rest {
        for &(copy, a, b, kind) in &s.reads {
            let hit = match kind {
                K_REFRESH => meets_other(p, copy, a, b),
                _ => super::touches(&p.written, a, b),
            };
            if hit {
                return Some(match kind {
                    K_REFRESH => CUT_READ_REFRESH,
                    K_FILL => CUT_READ_FILL,
                    K_HOST => CUT_READ_HOST,
                    _ => CUT_READ_COPY,
                });
            }
        }
    }
    None
}

/// The groups of a call: title-list boundaries `[0, .., n]`, and per title
/// list its host lists' count.
struct Plan {
    bounds: Vec<usize>,
    hosts: Vec<usize>,
    summaries: Vec<Summary>,
}

/// Fast zero-allocation lower-bound weight estimate for `lists` so small
/// submissions (~85%+ of calls) skip `FastSet`, `line()` locking/cloning,
/// and per-list `Summary` heap allocations completely.
fn quick_weight(lists: &[This], threshold: u64) -> u64 {
    use super::Step;
    let mut total = 0u64;
    for &l in lists {
        for h in crate::list::host_lists_of(l) {
            let d = h.deferred();
            total += 1 + d.copies.len() as u64;
            if total >= threshold {
                return total;
            }
            for step in &d.copies {
                match step {
                    &Step::Copy(_, _, len, _) | &Step::Fill(_, _, len, _) => {
                        total += (len >> 16) as u64;
                        if total >= threshold {
                            return total;
                        }
                    }
                    _ => {}
                }
            }
        }
    }
    total
}

/// Plans the cuts of `lists` (the call's lists that run at once).
#[cfg(test)]
fn plan(lists: &[This]) -> Plan {
    plan_with(lists, min_weight())
}

fn plan_with(lists: &[This], threshold: u64) -> Plan {
    let n = lists.len();
    let mut seen = super::FastSet::<This>::default();
    if lists.iter().copied().filter(|list| !list.is_null()).any(|list| !seen.insert(list)) {
        add(CUT_TWICE, 1);
        return Plan { bounds: vec![0, n], hosts: Vec::new(), summaries: Vec::new() };
    }
    let hosts: Vec<Vec<&super::HostList>> = lists.iter().map(|&l| crate::list::host_lists_of(l)).collect();
    let counts: Vec<usize> = hosts.iter().map(Vec::len).collect();
    let (written, by_copy) = {
        let line = super::line();
        (line.written.clone(), line.by_copy.clone())
    };
    let sums: Vec<Summary> = lists.iter().zip(&hosts).map(|(&list, hosts)| {
        let mut summary = summary(hosts, Some((&written, &by_copy)));
        // Keep setup syncs in the first group because they order the whole
        // submission behind earlier work on the other queue.
        summary.run |= crate::list::has_setup_sync(list);
        summary
    }).collect();
    let bounds = cut_bounds_with(&sums, parts(), threshold);
    Plan { bounds, hosts: counts, summaries: sums }
}

#[cfg(test)]
fn cut_bounds(sums: &[Summary], groups: usize) -> Vec<usize> {
    cut_bounds_with(sums, groups, 256)
}

fn cut_bounds_with(sums: &[Summary], groups: usize, threshold: u64) -> Vec<usize> {
    let n = sums.len();
    let total: u64 = sums.iter().map(|s| s.weight).sum();
    if total < threshold {
        add(SMALL, 1);
        return vec![0, n];
    }
    let targets: Vec<u64> = (1..groups).map(|k| total >> (groups - k)).collect();
    let mut bounds = vec![0];
    let mut t = 0;
    let mut weight = 0u64;
    let mut prefix = Prefix::default();
    let mut covered = 0;
    let mut tries = 0;
    for j in 1..n {
        weight += sums[j - 1].weight;
        if t >= targets.len() {
            break;
        }
        if weight < targets[t] {
            continue;
        }
        prefix.take(&sums[covered..j]);
        covered = j;
        match rest_reason(&prefix, &sums[j..]) {
            None => {
                bounds.push(j);
                while t < targets.len() && weight >= targets[t] {
                    t += 1;
                }
            }
            Some(why) => {
                add(why, 1);
                // Each look scans what follows: a few, then the rest goes
                // as one group.
                tries += 1;
                if tries >= MAX_TRIES {
                    break;
                }
            }
        }
    }
    add(MISSED, (targets.len() - t) as u64);
    bounds.push(n);
    bounds
}

/// Candidate lookups for the dependency scan of a planned buffer copy.
/// Keep both the destination and each later copy's source searchable.
/// Results are visited in command order, including zero-length spans
/// whose endpoint can satisfy the existing strict overlap comparisons.
struct CopyScan {
    ranges: Vec<(usize, usize, usize)>,
    max_end: Vec<usize>,
}

pub(super) fn indexed_copy_plan() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var("LARP_SUBMIT_RANGE_INDEX").is_ok_and(|v| {
        matches!(v.trim(), "1" | "on" | "true")
    }))
}

pub(super) fn skip_covered_flights() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var("LARP_SUBMIT_FLIGHT_RANGES").is_ok_and(|v| {
        matches!(v.trim(), "1" | "on" | "true")
    }))
}

/// A short or early-rejected plan never builds an index. Count only
/// linear scans that reached the end of the dependency loop.
#[derive(Default)]
pub(super) struct CopySearch {
    complete_linear: usize,
    scan: Option<CopyScan>,
}

impl CopySearch {
    pub(super) fn finished_linear(&mut self) {
        self.complete_linear += 1;
    }

    pub(super) fn shortlist<I: IntoIterator<Item = (usize, usize, usize)>>(
        &mut self,
        from: usize,
        to: usize,
        steps: usize,
        ranges: impl FnOnce() -> I,
        out: &mut Vec<usize>,
    ) -> bool {
        if self.complete_linear < 3 || steps < 128 {
            return false;
        }
        self.scan.get_or_insert_with(|| CopyScan::new(ranges())).shortlist(from, to, out)
    }
}

impl CopyScan {
    fn new(ranges: impl IntoIterator<Item = (usize, usize, usize)>) -> Self {
        let mut ranges: Vec<_> = ranges.into_iter().collect();
        ranges.sort_unstable_by_key(|&(start, _, _)| start);
        let mut max = 0;
        let max_end = ranges.iter().map(|&(_, end, _)| {
            max = max.max(end);
            max
        }).collect();
        Self { ranges, max_end }
    }

    /// Use the full scan when the range is dense or a long interval makes
    /// the shortlist too wide. The index only removes impossible overlaps.
    fn shortlist(&self, from: usize, to: usize, out: &mut Vec<usize>) -> bool {
        let end = self.ranges.partition_point(|&(start, _, _)| start < to);
        let start = self.max_end[..end].partition_point(|&end| end <= from);
        if end - start > (self.ranges.len() / 4).max(16) {
            return false;
        }
        out.clear();
        out.extend(self.ranges[start..end].iter().filter_map(|&(_, end, slot)| (from < end).then_some(slot)));
        out.sort_unstable();
        out.dedup();
        true
    }
}

/// The call this thread is sending, for the hooks in `Host::submit`.
struct Call {
    mode: u8,
    bounds: Vec<usize>,
    summaries: Vec<Summary>,
    /// Report: where each group's runs end in the one submission.
    run_ends: Vec<usize>,
    /// Live: the group being submitted.
    group: usize,
    /// The last group sent, and the fence value behind it.
    last_sent: Option<(usize, u64)>,
    /// Live: when each group was sent.
    sends: Vec<Instant>,
    /// The submission under way: its start, and each run's preparation's end.
    begun: Option<Instant>,
    prepared: Vec<Instant>,
}

thread_local! {
    static CALL: RefCell<Option<Call>> = const { RefCell::new(None) };
}

/// Clears this thread's call when the send is over, however it ends.
struct Clear;
impl Drop for Clear {
    fn drop(&mut self) {
        CALL.with(|c| *c.borrow_mut() = None);
    }
}

/// From `crate::queue`'s `submit_cut`, for the lists of a call that run at
/// once, sent ahead ([`super::late`]): `false` with the switch off (the
/// caller sends them as before), else they are sent here.
pub(crate) fn execute(host: &super::Host, lists: &[This], queue: usize) -> bool {
    let _sant=crate::timeline::span("sendprep",lists.len() as u64,queue as u64);
    let m = mode();
    if m == OFF {
        return false;
    }
    line_due();
    add(CALLS, 1);
    if lists.len() < 2 {
        add(SMALL, 1);
        return false;
    }
    let threshold = min_weight();
    if quick_weight(lists, threshold) < threshold {
        add(SMALL, 1);
        return false;
    }
    let _plan_start=crate::timeline::now();
    let planning = Instant::now();
    let lock = crate::submitzones::detail_span("sendprep_lock", queue as u64, lists.len() as u64);
    let mut submitted = Some(host.submitted.lock().unwrap_or_else(|e| e.into_inner()));
    drop(lock);
    let plan = plan_with(lists, threshold);
    add(PLAN_US, planning.elapsed().as_micros() as u64);
    let groups = plan.bounds.len() - 1;
    crate::timeline::event("plan",_plan_start,[groups as u64,queue as u64,lists.len() as u64,0,0,0]);
    if groups == 1 {
        return false;
    }
    let _clear = Clear;
    if m == REPORT {
        let (taken, order) = crate::list::detach(lists);
        let mut run_ends = Vec::with_capacity(groups);
        let mut at = 0;
        for g in 0..groups {
            at += plan.hosts[plan.bounds[g]..plan.bounds[g + 1]].iter().sum::<usize>();
            run_ends.push(at);
        }
        if at == order.len() && order.iter().enumerate().all(|(i, &o)| i == o) {
            CALL.with(|c| {
                *c.borrow_mut() = Some(Call {
                    mode: m,
                    bounds: plan.bounds,
                    summaries: Vec::new(),
                    run_ends,
                    group: 0,
                    last_sent: None,
                    sends: Vec::new(),
                    begun: None,
                    prepared: Vec::new(),
                })
            });
        } else {
            add(UNMATCHED, 1);
        }
        drop(host.execute_late_group(taken, order, queue, [0; 2], submitted));
        return true;
    }
    CALL.with(|c| {
        *c.borrow_mut() = Some(Call {
            mode: m,
            bounds: plan.bounds.clone(),
            summaries: plan.summaries,
            run_ends: Vec::new(),
            group: 0,
            last_sent: None,
            sends: Vec::new(),
            begun: None,
            prepared: Vec::new(),
        })
    });
    for g in 0..groups {
        CALL.with(|c| {
            if let Some(call) = c.borrow_mut().as_mut() {
                call.group = g;
            }
        });
        let (taken, order) = crate::list::detach(&lists[plan.bounds[g]..plan.bounds[g + 1]]);
        submitted = host.execute_late_group(taken, order, queue, [0; 2], submitted);
    }
    drop(submitted);
    let sends = CALL.with(|c| c.borrow_mut().as_mut().map(|call| std::mem::take(&mut call.sends))).unwrap_or_default();
    add(GROUPS, sends.len() as u64);
    if sends.len() > 1 {
        add(SPLIT, 1);
        add(EARLY, (sends.len() - 1) as u64);
        let last = sends[sends.len() - 1];
        let advance: u64 = sends[..sends.len() - 1].iter().map(|&t| last.duration_since(t).as_micros() as u64).sum();
        add(ADVANCE_US, advance);
    }
    true
}

/// `Host::submit`, on entry.
pub(super) fn begin() {
    if mode() == OFF {
        return;
    }
    CALL.with(|c| {
        if let Some(call) = c.borrow_mut().as_mut() {
            call.begun = Some(Instant::now());
            call.prepared.clear();
        }
    });
}

/// `Host::submit`: a run's steps have run.
pub(super) fn prepared() {
    if mode() == OFF {
        return;
    }
    CALL.with(|c| {
        if let Some(call) = c.borrow_mut().as_mut() {
            call.prepared.push(Instant::now());
        }
    });
}

/// `Host::submit`: the submission's preparing waits for flights or settles
/// them (a read of what they write, a step that may write title memory, a
/// stale refresh under their writes, a fill's wait, the card's compare
/// results low). Counted for the later groups of a split call: the cost the
/// checks did not foresee.
pub(super) fn blocked() {
    if mode() != LIVE {
        return;
    }
    CALL.with(|c| {
        if let Some(call) = c.borrow().as_ref()
            && call.group > 0
        {
            add(LATER_BLOCKED, 1);
        }
    });
}

/// `Host::submit`: the group was sent with its fence signalled behind it.
pub(super) fn sent(sent: &super::Sent, runs: usize) {
    if mode() == OFF {
        return;
    }
    let super::Sent { queue, fence, back, backs, closed, .. } = sent;
    CALL.with(|c| {
        let mut c = c.borrow_mut();
        let Some(call) = c.as_mut() else { return };
        let now = Instant::now();
        if let Some(begun) = call.begun.take() {
            let outside = match (call.prepared.first(), call.prepared.last()) {
                (Some(&first), Some(&last)) => first.duration_since(begun) + now.duration_since(last),
                _ => now.duration_since(begun),
            };
            add(SUBMITS, 1);
            add(OUTSIDE_US, outside.as_micros() as u64);
        }
        if call.mode == REPORT {
            let groups = call.run_ends.len();
            add(GROUPS, groups as u64);
            if groups > 1 {
                add(SPLIT, 1);
                add(EARLY, (groups - 1) as u64);
            }
            if call.prepared.len() != runs || call.run_ends.last() != Some(&runs) {
                add(UNMATCHED, 1);
                return;
            }
            let advance: u64 = call.run_ends[..groups - 1]
                .iter()
                .filter(|&&end| end > 0)
                .map(|&end| now.duration_since(call.prepared[end - 1]).as_micros() as u64)
                .sum();
            add(ADVANCE_US, advance);
            return;
        }
        // Live: in order, above the group before.
        let g = call.group;
        if let Some((before, value)) = call.last_sent
            && (g <= before || *fence <= value)
        {
            add(ORDER_BAD, 1);
            said(
                "order_violations",
                format_args!("group {g} sent after group {before} (fence {fence} after {value}) on host queue {queue}"),
            );
        }
        call.last_sent = Some((g, *fence));
        call.sends.push(now);
        let end = call.bounds[g + 1];
        let rest = &call.summaries[end..];
        if rest.is_empty() {
            return;
        }
        // Check against this group's actual write ranges, including
        // the card copies that preparation added.
        let mut p = Prefix::default();
        p.take(&call.summaries[call.bounds[g]..end]);
        let more: Vec<(usize, usize, usize)> = back
            .iter()
            .flat_map(|(s, r)| {
                let o = std::sync::Arc::as_ptr(s) as usize;
                r.iter().map(move |&(a, b)| (o, a, b))
            })
            .chain(backs.iter().map(|&(a, b)| (0, a, b)))
            .chain(super::closed_in_line(closed))
            .collect();
        super::join_ranges(&mut p.written, more.iter().map(|&(_, a, b)| (a, b)));
        super::join_copy_ranges(&mut p.by_copy, more);
        if let Some(why) = rest_reason(&p, rest) {
            add(DEP_UNSENT, 1);
            said("sent_with_unsent_dependency", format_args!("group {g} of {}: {}", call.bounds.len() - 1, reason_name(why)));
        }
        add(PLAN_US, now.elapsed().as_micros() as u64);
    });
}

/// The interval's line every 5 s; called at each call with the switch on.
fn line_due() {
    static LINE_MS: AtomicU64 = AtomicU64::new(0);
    static SHOWN: Mutex<([u64; N], u64, u64)> = Mutex::new(([0; N], 0, 0));
    let now = super::now_ms();
    let last = LINE_MS.load(Relaxed);
    if now < last + 5_000 || LINE_MS.compare_exchange(last, now, Relaxed, Relaxed).is_err() {
        return;
    }
    let total: [u64; N] = std::array::from_fn(|i| TOTAL[i].load(Relaxed));
    let frame = crate::frame::current();
    let (d, frames, secs) = {
        let mut shown = SHOWN.lock().unwrap_or_else(|e| e.into_inner());
        let d: [u64; N] = std::array::from_fn(|i| total[i].saturating_sub(shown.0[i]));
        let since = if shown.2 == 0 { FIRST_FRAME.load(Relaxed) } else { shown.1 };
        let secs = (if shown.2 == 0 { 0 } else { now.saturating_sub(shown.2) }) as f64 / 1e3;
        *shown = (total, frame, now.max(1));
        (d, frame.saturating_sub(since).max(1) as f64, secs)
    };
    say(&d, frames, &format!("last {secs:.0} s"));
}

fn say(d: &[u64; N], frames: f64, when: &str) {
    let per = |n: u64| n as f64 / frames;
    let ms = |us: u64| us as f64 / 1e3 / frames;
    let outside = if d[SUBMITS] == 0 { 0.0 } else { d[OUTSIDE_US] as f64 / 1e3 / d[SUBMITS] as f64 };
    tracing::info!(
        "send as prepared (LARP_SEND_AS_PREPARED={}) {when}: frames={frames:.0} calls={} split_calls={} small_calls={} \
         groups_per_frame={:.2} sent_early_per_frame={:.2} ms_gained_per_frame={:.2} ({}) \
         outside_steps_ms_per_submission={outside:.3} submissions={} plan_check_ms_per_frame={:.3} \
         later_groups_waited_for_flights={} unmatched={}; cut-offs: named_twice={} run={} title_write={} read_refresh={} \
         read_fill={} read_host={} read_copy={} targets_missed={}; must be zero: order_violations={} \
         sent_with_unsent_dependency={}",
        name(mode()),
        d[CALLS],
        d[SPLIT],
        d[SMALL],
        per(d[GROUPS]),
        per(d[EARLY]),
        ms(d[ADVANCE_US]),
        if mode() == REPORT {
            "upper bound: planned groups' last list prepared to the send"
        } else {
            "early groups on the queue ahead of their call's last"
        },
        d[SUBMITS],
        ms(d[PLAN_US]),
        d[LATER_BLOCKED],
        d[UNMATCHED],
        d[CUT_TWICE],
        d[CUT_RUN],
        d[CUT_TITLE_WRITE],
        d[CUT_READ_REFRESH],
        d[CUT_READ_FILL],
        d[CUT_READ_HOST],
        d[CUT_READ_COPY],
        d[MISSED],
        d[ORDER_BAD],
        d[DEP_UNSENT],
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn fase25_copy_scan_keeps_reference_order_and_coverage() {
        let mut seed = 0x12dab2f4u32;
        let mut next = || {
            seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
            (seed >> 8) as usize
        };
        let mut ranges = vec![(100, 100, 1), (96, 108, 1), (110, 120, 2), (0, 110, 7)];
        ranges.extend((8..512).flat_map(|slot| {
            let a = next() % 100_000;
            let b = next() % 100_000;
            [(a, a + next() % 256, slot), (b, b + next() % 256, slot)]
        }));
        let index = CopyScan::new(ranges.iter().copied());
        let mut scratch = Vec::new();
        let queries = [(100, 101), (99, 110), (109, 110), (110, 111), (1, 100_000)]
            .into_iter()
            .chain((0..1024).map(|_| {
                let a = next() % 100_000;
                (a, a + next() % 1000)
            }));
        let mut indexed = 0;
        for (from, to) in queries {
            let mut expected: Vec<_> = ranges.iter().filter_map(|&(a, b, slot)| {
                (a < to && from < b).then_some(slot)
            }).collect();
            expected.sort_unstable();
            expected.dedup();
            if index.shortlist(from, to, &mut scratch) {
                indexed += 1;
                assert_eq!(scratch, expected, "{from}..{to}");
            }
        }
        assert!(indexed > 100);
        assert!(!index.shortlist(1, 100_000, &mut scratch));
    }

    #[test]
    fn fase25_copy_search_waits_for_three_complete_scans() {
        let mut search = CopySearch::default();
        let mut scratch = Vec::new();
        for _ in 0..3 {
            let never = || -> std::iter::Empty<_> { panic!("index built before three complete scans") };
            assert!(!search.shortlist(5, 6, 128, never, &mut scratch));
            search.finished_linear();
        }
        let ranges = || [(0, 10, 2), (6, 7, 3)];
        assert!(search.shortlist(5, 6, 128, ranges, &mut scratch));
        assert_eq!(scratch, [2]);
    }

    #[test]
    fn fase25_flight_ranges_keep_owner_and_relay_coverage() {
        let batches = [
            vec![(1, 0, 12), (2, 0, 12), (1, 12, 16)],
            vec![(1, 4, 8), (2, 2, 10), (0, 12, 12)],
            vec![(1, 8, 17), (3, 4, 5)],
            vec![],
            vec![(0, 4, 7)],
        ];
        let (mut written, mut by_copy) = (Vec::new(), Vec::new());
        let (mut reference_written, mut reference_by_copy) = (Vec::new(), Vec::new());
        for (i, batch) in batches.iter().enumerate() {
            let ranges = || batch.iter().copied();
            let changed = super::super::extend_flight_ranges(&mut written, &mut by_copy, ranges, true);
            assert_eq!(changed, !matches!(i, 1 | 3));
            super::super::extend_flight_ranges(&mut reference_written, &mut reference_by_copy, ranges, false);
            assert_eq!(written, reference_written);
            assert_eq!(by_copy, reference_by_copy);
        }

        // The second flight still contributes after the overlapping first
        // flight lands. Rebuild from individual flights, as the relay does.
        let remaining = batches[1..].iter().flatten().copied();
        written.clear();
        by_copy.clear();
        super::super::join_ranges(&mut written, remaining.clone().map(|(_, a, b)| (a, b)));
        super::super::join_copy_ranges(&mut by_copy, remaining);
        assert_eq!(written, [(2, 17)]);
        assert_eq!(by_copy, [(0, 4, 7), (1, 4, 17), (2, 2, 10), (3, 4, 5)]);
    }

    /// CPU-only kernels used by the actual dependency and flight paths.
    #[test]
    #[ignore = "release CPU A/B, no GPU or title"]
    fn fase25_submit_prep_ab() {
        use std::hint::black_box;
        const LOOPS: usize = 512;
        let mut scratch = Vec::new();
        for (case, steps, checks) in [("short", 19, 2), ("sparse_burst", 1024, 98), ("dense_burst", 512, 98)] {
            let ranges: Vec<_> = (0..steps).map(|slot| {
                let from = if case == "dense_burst" { slot } else { slot * 1024 };
                (from, from + 64, slot)
            }).collect();
            let queries: Vec<_> = (0..checks).map(|i| {
                if case == "dense_burst" { (0, steps + 64) } else { (i * 1024 + 12, i * 1024 + 20) }
            }).collect();
            let run = |enabled: bool, scratch: &mut Vec<usize>| {
                let mut search = enabled.then(CopySearch::default);
                let mut hash = 0u64;
                'query: for &(from, to) in black_box(&queries) {
                    let range_iter = || black_box(&ranges).iter().copied();
                    let short = search.as_mut().is_some_and(|search| {
                        search.shortlist(from, to, ranges.len(), range_iter, scratch)
                    });
                    let n = if short { scratch.len() } else { ranges.len() };
                    for i in 0..n {
                        let slot = if short { scratch[i] } else { i };
                        let (a, b, _) = ranges[slot];
                        if a < to && from < b {
                            hash = hash.wrapping_mul(17).wrapping_add(slot as u64 + 1);
                            if case == "dense_burst" {
                                // A conflict often refuses the plan before the full scan.
                                continue 'query;
                            }
                        }
                    }
                    if !short && let Some(search) = &mut search {
                        search.finished_linear();
                    }
                }
                hash
            };
            let expected = run(false, &mut scratch);
            for rep in 0..12 {
                for enabled in [rep % 2 != 0, rep % 2 == 0] {
                    let begin = Instant::now();
                    let mut hash = 0u64;
                    for _ in 0..LOOPS {
                        hash = hash.wrapping_add(black_box(run(enabled, &mut scratch)));
                    }
                    let ns = begin.elapsed().as_nanos();
                    assert_eq!(hash, expected.wrapping_mul(LOOPS as u64));
                    println!(r#"{{"suite":"copy_scan","case":"{case}","rep":{rep},"enabled":{enabled},"iterations":{LOOPS},"ns":{ns},"hash":{hash}}}"#);
                }
            }
        }

        let seed: Vec<_> = (0..1024).map(|i| (i % 16, i * 256, i * 256 + 128)).collect();
        for (case, count) in [("empty", 0), ("covered", 98), ("new_owner", 98)] {
            let mut batch: Vec<_> = seed.iter().take(count).copied().collect();
            if case == "new_owner" {
                for (owner, _, _) in &mut batch {
                    *owner += 16;
                }
            }
            let (mut w, mut by) = (Vec::new(), Vec::new());
            super::super::extend_flight_ranges(&mut w, &mut by, || seed.iter().copied(), false);
            let (mut expected_w, mut expected_by) = (w.clone(), by.clone());
            super::super::extend_flight_ranges(&mut expected_w, &mut expected_by, || batch.iter().copied(), false);
            for rep in 0..12 {
                for enabled in [rep % 2 != 0, rep % 2 == 0] {
                    let mut snapshots = vec![(w.clone(), by.clone()); LOOPS];
                    let begin = Instant::now();
                    let mut publish = 0usize;
                    for (written, by_copy) in &mut snapshots {
                        publish += usize::from(super::super::extend_flight_ranges(
                            written, by_copy, || black_box(&batch).iter().copied(), enabled,
                        ));
                    }
                    let ns = begin.elapsed().as_nanos();
                    for (written, by_copy) in snapshots {
                        assert_eq!(written, expected_w);
                        assert_eq!(by_copy, expected_by);
                    }
                    assert_eq!(publish, if enabled && case != "new_owner" { 0 } else { LOOPS });
                    println!(r#"{{"suite":"flight_ranges","case":"{case}","rep":{rep},"enabled":{enabled},"iterations":{LOOPS},"ns":{ns},"publish":{publish}}}"#);
                }
            }
        }
    }

    #[test]
    fn only_heavy_batches_are_split_at_title_list_boundaries() {
        let mut lists = [63, 64, 128].map(|weight| Summary { weight, ..Summary::default() });
        assert_eq!(cut_bounds(&lists, 3), [0, 3]);
        lists[0].weight += 1;
        assert_eq!(cut_bounds(&lists, 3), [0, 1, 2, 3]);
        assert_eq!(cut_bounds(&lists, 2), [0, 2, 3]);
    }

    #[test]
    fn duplicate_title_lists_keep_their_single_submission() {
        // The duplicate guard returns before the title lists are inspected.
        let list: This = std::ptr::dangling();
        assert_eq!(plan(&[list, list]).bounds, [0, 2]);
    }

    #[test]
    fn rejects_a_cut_with_a_dependency_in_either_direction() {
        let mut prefix = Prefix::default();
        prefix.take(&[Summary {
            reads: vec![(1, 10, 20, K_REFRESH)],
            writes: vec![(1, 30, 40)],
            ..Summary::default()
        }]);
        assert_eq!(rest_reason(&prefix, &[Summary { run: true, ..Summary::default() }]), Some(CUT_RUN));
        let write = Summary { title_writes: vec![(19, 22)], ..Summary::default() };
        assert_eq!(rest_reason(&prefix, &[write]), Some(CUT_TITLE_WRITE));
        for (kind, reason) in [(K_REFRESH, CUT_READ_REFRESH), (K_FILL, CUT_READ_FILL), (K_HOST, CUT_READ_HOST), (K_COPY, CUT_READ_COPY)] {
            let read = Summary { reads: vec![(2, 35, 45, kind)], ..Summary::default() };
            assert_eq!(rest_reason(&prefix, &[read]), Some(reason));
        }
        let read = Summary { reads: vec![(1, 35, 45, K_REFRESH), (0, 40, 50, K_HOST)], ..Summary::default() };
        assert_eq!(rest_reason(&prefix, &[read]), None);
    }
}

