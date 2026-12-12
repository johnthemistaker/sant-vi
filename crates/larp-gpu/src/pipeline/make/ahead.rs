//! Predict expensive first uses without putting speculative jobs in the
//! title's completion count. A live creation or a verified catalogue entry supplies the descriptor.
//! It contains neither a host description nor a blob name. All driver/cache
//! identity decisions are still made by HostPipeline::new and blobs::pipeline.
use super::{
    Arc, AtomicBool, AtomicU64, Duration, HostPipeline, Instant, Mutex, OnceLock, Ordering, Pending,
};
use std::{
    collections::HashMap,
    io::{self, Read, Write},
    path::Path,
};

const FILE: &str = "first-use-v1.txt";
const MAX_HINTS: usize = 4096;
const MAX_BYTES: u64 = 128 + 33 * MAX_HINTS as u64;
const KEEP: usize = 64;
const WINDOW: Duration = Duration::from_secs(90);
pub(super) const LANES: usize = 2;

// Let a just-created pipeline go directly to demand. Pause guesses for
// the duration of any unexpected first use and a quiet interval afterwards.
// Running driver calls are not cancellable. This gate only prevents starts.
const FIRST_BATCH_MS: u64 = 12;
const QUIET_MS: u64 = 100;

#[derive(Default)]
struct Pacing {
    active: AtomicU64,
    until_ms: AtomicU64,
}

impl Pacing {
    fn delay(&self, ms: u64) -> Duration {
        if self.active.load(Ordering::Acquire) != 0 {
            return Duration::from_millis(QUIET_MS);
        }
        Duration::from_millis(
            self.until_ms
                .load(Ordering::Acquire)
                .max(FIRST_BATCH_MS)
                .saturating_sub(ms),
        )
    }

    fn enter(&self) {
        self.active.fetch_add(1, Ordering::AcqRel);
    }

    fn leave(&self, ms: u64) {
        self.until_ms
            .fetch_max(ms.saturating_add(QUIET_MS), Ordering::Release);
        self.active.fetch_sub(1, Ordering::AcqRel);
    }
}

struct Plan {
    pace: Pacing,
    start: Instant,
    ranks: HashMap<String, usize>,
    previous: Vec<String>,
    history: Mutex<Vec<String>>,
    dirty: AtomicBool,
    closed: AtomicBool,
    shelf: Mutex<Vec<(Arc<Pending>, u64)>>,
    catalog: Vec<super::catalog::Recipe>,
    hold_bytes: u64,
    make_cached: bool,
    tried: AtomicU64,
    skipped: AtomicU64,
    built: AtomicU64,
    failed: AtomicU64,
    taken: AtomicU64,
    elapsed_us: AtomicU64,
}
static PLAN: OnceLock<Option<Plan>> = OnceLock::new();

fn plan() -> Option<&'static Plan> {
    PLAN.get().and_then(Option::as_ref)
}

fn read(path: &Path) -> Option<Vec<String>> {
    let mut data = String::new();
    std::fs::File::open(path)
        .ok()?
        .take(MAX_BYTES + 1)
        .read_to_string(&mut data)
        .ok()?;
    if data.len() as u64 > MAX_BYTES {
        return None;
    }
    let (header, body) = data.split_once('\n')?;
    if !body.ends_with('\n')
        || header.strip_prefix("VIAHEAD1 ")? != blake3::hash(body.as_bytes()).to_hex().as_str()
    {
        return None;
    }
    let mut keys = Vec::new();
    for k in body.lines() {
        if keys.len() == MAX_HINTS || k.len() != 32 || !k.bytes().all(|c| c.is_ascii_hexdigit()) {
            return None;
        }
        keys.push(k.to_owned());
    }
    Some(keys)
}

fn write(path: &Path, keys: &[String]) -> io::Result<()> {
    let body = keys.join("\n") + "\n";
    let tmp = path.with_extension(format!("{}.tmp", std::process::id()));
    let mut file = std::fs::File::create(&tmp)?;
    writeln!(file, "VIAHEAD1 {}", blake3::hash(body.as_bytes()).to_hex())?;
    file.write_all(body.as_bytes())?;
    file.sync_data()?;
    drop(file);
    std::fs::rename(tmp, path)
}

fn merge(recent: &[String], previous: &[String]) -> (Vec<String>, HashMap<String, usize>) {
    let mut rank = HashMap::new();
    let mut ordered = Vec::new();
    for k in recent.iter().chain(previous) {
        if !rank.contains_key(k) {
            rank.insert(k.clone(), ordered.len());
            ordered.push(k.clone());
            if ordered.len() == MAX_HINTS {
                break;
            }
        }
    }
    (ordered, rank)
}

fn load() -> Option<Plan> {
    if !super::wait_all_graphics() || std::env::var_os("LARP_PSO_AHEAD").is_some_and(|v| v == "0") {
        return None;
    }
    let dir = super::super::blobs::dir()?;
    let start = Instant::now();
    let learned = read(&dir.join(FILE)).unwrap_or_default();
    let seed = std::env::var_os("LARP_PSO_SEED")
        .and_then(|file| {
            let keys = read(Path::new(&file));
            if keys.is_none() {
                tracing::warn!("pipeline ahead: ignored invalid or unavailable seed");
            }
            keys
        })
        .unwrap_or_default();
    let (previous, mut ranks) = merge(&learned, &seed);
    let catalog = super::catalog::read();
    if !catalog.is_empty() {
        ranks = catalog
            .iter()
            .enumerate()
            .map(|(i, r)| (r.identity(), i))
            .collect();
    }
    let hold_bytes = std::env::var("LARP_PSO_HOLD_MIB")
        .ok()
        .and_then(|s| s.parse::<u64>().ok())
        .unwrap_or(48)
        .min(128)
        << 20;
    let make_cached = std::env::var_os("LARP_PSO_DISK_CREATE").is_some_and(|s| s == "1");
    tracing::info!(
        learned = learned.len(),
        seed = seed.len(),
        distinct = ranks.len(),
        lanes = LANES,
        keep = KEEP,
        catalog = catalog.len(),
        hold_bytes,
        make_cached,
        load_us = start.elapsed().as_micros() as u64,
        "pipeline ahead: sparse catalogue or live lazy creations"
    );
    Some(Plan {
        pace: Pacing::default(),
        catalog,
        hold_bytes,
        make_cached,
        start,
        ranks,
        previous,
        history: Mutex::new(Vec::new()),
        dirty: AtomicBool::new(false),
        closed: AtomicBool::new(false),
        shelf: Mutex::new(Vec::new()),
        tried: AtomicU64::new(0),
        skipped: AtomicU64::new(0),
        built: AtomicU64::new(0),
        failed: AtomicU64::new(0),
        taken: AtomicU64::new(0),
        elapsed_us: AtomicU64::new(0),
    })
}

/// Only matched creations pay for a per-key gate. No raw pointers, command
/// lists or GPU resources other than an unsubmitted PSO and its root.
pub(super) struct Slot {
    rank: usize,
    queued: AtomicBool,
    started: AtomicBool,
    // For live hints only. A refused admission can retry on a later bind.
    // Once retained, the same field sets its maximum unused lifetime.
    deadline_ms: AtomicU64,
    value: Mutex<Option<Box<HostPipeline>>>,
}
pub(super) fn attach(p: &mut Pending) {
    let Some(plan) = PLAN.get_or_init(load).as_ref() else {
        return;
    };
    if plan.closed.load(Ordering::Relaxed) {
        return;
    }
    if let Some(&rank) = plan.ranks.get(p.key()) {
        let _ = p.ahead.set(Box::new(Slot {
            rank,
            queued: AtomicBool::new(false),
            started: AtomicBool::new(false),
            deadline_ms: AtomicU64::new(0),
            value: Mutex::new(None),
        }));
    }
}
pub(super) fn offer(p: &Arc<Pending>) {
    let Some(slot) = p.ahead.get() else { return };
    if slot.rank == HINT || slot.queued.swap(true, Ordering::Relaxed)
        || p.shaders.is_empty()
        || super::super::skipped_shader(&p.shaders).is_some()
        || !super::workers()
    {
        return;
    }
    let mut q = super::QUEUE.lock().unwrap_or_else(|e| e.into_inner());
    if !open() {
        return;
    }
    p.queued_at.store(crate::f2::now(), Ordering::Release);
    q.ahead.insert(slot.rank, p.clone());
    // notify_one can repeatedly wake a worker above the in-world cap.
    if q.ahead.len() <= LANES {
        super::AVAILABLE.notify_all();
    }
}

const HINT: usize = usize::MAX;
const HINT_LIFETIME_MS: u64 = 2_000;
const RETRY_MS: u64 = 250;

impl Slot {
    fn may_retry(&self) -> bool {
        self.rank == HINT && !self.queued.load(Ordering::Acquire)
            && crate::host::now_ms() >= self.deadline_ms.load(Ordering::Relaxed)
    }

    // Called by the sole hint worker when no Create was attempted.
    fn defer_hint(&self) {
        if self.rank == HINT {
            self.deadline_ms.store(crate::host::now_ms() + RETRY_MS, Ordering::Relaxed);
            self.queued.store(false, Ordering::Release);
        }
    }
}

pub(crate) fn hints_enabled() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| super::adaptive::enabled() &&
        std::env::var_os("LARP_PSO_BIND_HINT").is_some_and(|x| x == "1"))
}

/// An actual recorded bind is stronger evidence than a prediction. Never
/// wait on a producer, retain a title object, or treat a bind as a draw.
/// A missed admission falls through to normal demand, including on failure.
pub(in crate::pipeline) fn bind_hint(p: &Arc<Pending>) {
    if super::adaptive::lanes() != 1 || p.made.get().is_some()
        || p.ahead.get().is_some_and(|s| !s.may_retry())
        || p.asked.load(Ordering::Acquire) != u64::MAX
        || p.shaders.is_empty() || !open() || super::adaptive::busy()
        || super::super::skipped_shader(&p.shaders).is_some()
        || !plan().is_some_and(|plan| !plan.catalog.is_empty() && plan.hold_bytes != 0)
    {
        return;
    }
    // The regular admission and claim both use this lock. A caller
    // entering after installation must observe the same gate in take().
    let Ok(mut q) = super::QUEUE.try_lock() else { return };
    if q.hints.len() >= 8 || !q.requested.is_empty() || !open()
        || p.queue_state.load(Ordering::Relaxed) != super::NOT_QUEUED
        || p.asked.load(Ordering::Acquire) != u64::MAX
    {
        return;
    }
    // Reuse the same gate across retries. Never replace a gate that
    // might already be observed by a foreground claim.
    let slot = p.ahead.get_or_init(|| Box::new(Slot {
        rank: HINT,
        queued: AtomicBool::new(false),
        started: AtomicBool::new(false),
        deadline_ms: AtomicU64::new(0),
        value: Mutex::new(None),
    }));
    if !slot.may_retry() || slot.queued.swap(true, Ordering::AcqRel) {
        return;
    }
    p.queued_at.store(crate::f2::now(), Ordering::Release);
    q.hints.push_back(p.clone());
    if q.hints.len() == 1 { super::AVAILABLE.notify_all(); }
}

pub(super) fn launch_catalog() {
    if let Some(p) = plan() {
        super::catalog::launch(&p.catalog);
    }
}
pub(in crate::pipeline) fn world() {
    super::adaptive::world();
    if plan().is_some_and(|p| p.catalog.is_empty()) {
        stop();
    }
}
pub(in crate::pipeline) fn open() -> bool {
    plan().is_some_and(|p| {
        !p.closed.load(Ordering::Acquire) && (!p.catalog.is_empty() || p.start.elapsed() < WINDOW)
    })
}

thread_local! {static PAYLOAD:std::cell::Cell<u64>=const{std::cell::Cell::new(0)};}
pub(in crate::pipeline) fn payload(n: usize) {
    if probing() {
        PAYLOAD.set(n as u64);
    }
}

pub(in crate::pipeline) fn stop() {
    if let Some(p) = plan()
        && !p.closed.swap(true, Ordering::AcqRel)
    {
        p.dirty.store(true, Ordering::Release);
    }
}

// A predicted key still in the queue is a miss too. If the caller got to
// it first, prioritize the foreground burst until there is idle time again.
fn missed(slot: Option<&Slot>) -> bool {
    slot.is_none_or(|s| !s.started.load(Ordering::Acquire))
}

// Called once per first ask. The stored order is the order of demand,
// including disk hits. Speculation never trains itself.
pub(super) fn note(p: &Pending) -> Option<Unexpected> {
    if let Some(plan) = plan() {
        let mut h = plan.history.lock().unwrap_or_else(|e| e.into_inner());
        if p.base.is_none() && h.len() < MAX_HINTS {
            h.push(p.key.clone());
            plan.dirty.store(true, Ordering::Release);
        }
        if !plan.ranks.is_empty() && open() && missed(p.ahead.get().map(Box::as_ref)) {
            plan.pace.enter();
            return Some(Unexpected(plan));
        }
    }
    None
}

pub(super) struct Unexpected(&'static Plan);
impl Drop for Unexpected {
    fn drop(&mut self) {
        self.0.pace.leave(self.0.start.elapsed().as_millis() as u64);
    }
}

pub(super) fn pause() -> Duration {
    plan().map_or(Duration::ZERO, |p| {
        p.pace.delay(p.start.elapsed().as_millis() as u64)
    })
}

pub(in crate::pipeline) fn dirty() -> bool {
    super::adaptive::dirty() || plan().is_some_and(|p| p.dirty.load(Ordering::Acquire))
}

thread_local! {
    static PROBE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
}
pub(in crate::pipeline) fn probing() -> bool {
    PROBE.get()
}
fn probe<T>(work: impl FnOnce() -> T) -> T {
    struct Guard;
    impl Drop for Guard {
        fn drop(&mut self) {
            PROBE.set(false)
        }
    }
    PROBE.set(true);
    let _guard = Guard;
    work()
}

pub(super) fn device_available() -> bool {
    #[cfg(test)]
    if super::super::replay::standalone() {
        return true;
    }
    crate::host::device_ready() && super::HEARTBEAT.load(Ordering::Relaxed) != 0
}

static DRAINED: std::sync::Condvar = std::sync::Condvar::new();
struct Active;
impl Drop for Active {
    fn drop(&mut self) {
        let mut q = super::QUEUE.lock().unwrap_or_else(|e| e.into_inner());
        q.ahead_active -= 1;
        if q.ahead_active == 0 {
            DRAINED.notify_all();
        }
    }
}

/// A console close has a deadline. Never extend the gameplay load barrier.
/// Only final shutdown gives running probes a bounded chance to enqueue
/// their blobs before the ordinary writer flush.
pub(in crate::pipeline) fn shutdown() {
    if plan().is_none() {
        return;
    }
    stop();
    let mut q = super::QUEUE.lock().unwrap_or_else(|e| e.into_inner());
    q.hints.clear();
    q.ahead.clear();
    let (q, _) = DRAINED
        .wait_timeout_while(q, Duration::from_secs(2), |q| q.ahead_active > 0)
        .unwrap_or_else(|e| e.into_inner());
    let active = q.ahead_active;
    drop(q);
    if active > 0 {
        tracing::warn!(
            active,
            "pipeline ahead: shutdown timed out, late blobs may be lost"
        );
    }
}

fn admitted(commit: Option<u64>, memory: Option<crate::cardmem::Figures>) -> bool {
    commit.is_some_and(|n| n >= super::COMMIT_LOW_BYTES)
        && memory.is_some_and(|m| m.used < m.target())
}

fn room() -> bool {
    admitted(super::avail_commit_bytes(), memory())
}
fn memory() -> Option<crate::cardmem::Figures> {
    #[cfg(test)]
    if super::super::replay::standalone() {
        return super::super::replay::memory_for_probe();
    }
    crate::cardmem::figures()
}

/// Neither the queue nor the shelf is locked across a driver call. A real
/// request can only join its own running compile, never an unrelated job.
/// It sets asked before acquiring this gate. If it got here first the
/// probe is cancelled, even if demand is still inside the compiler.
pub(super) fn run(p: &Arc<Pending>) {
    let _active = Active;
    let Some(plan) = plan() else { return };
    let Some(slot) = p.ahead.get() else { return };
    if !open() {
        return;
    }
    let busy = super::adaptive::busy();
    if !room() || busy {
        if slot.rank == HINT {
            slot.defer_hint();
            return;
        }
        if plan.catalog.is_empty() && !busy {
            stop();
        } else {
            plan.pace.until_ms.fetch_max(
                plan.start.elapsed().as_millis() as u64 + if busy { 10 } else { 500 },
                Ordering::Release,
            );
            let mut q = super::QUEUE.lock().unwrap_or_else(|e| e.into_inner());
            if open() && p.asked.load(Ordering::Relaxed) == u64::MAX {
                q.ahead.insert(slot.rank, p.clone());
            }
            plan.dirty.store(true, Ordering::Release);
        }
        return;
    }
    let mut value = slot.value.lock().unwrap_or_else(|e| e.into_inner());
    if p.asked.load(Ordering::Relaxed) != u64::MAX || !open() {
        return;
    }
    if slot.rank == HINT {
        // Only the single in-world lane accepts hints. Do not issue an
        // expensive Create when no space remains for the result: this
        // also prevents a burst from repeatedly reopening its own blobs.
        let shelf = plan.shelf.lock().unwrap_or_else(|e| e.into_inner());
        let hints = shelf.iter().filter(|(item,_)| item.ahead.get().is_some_and(|s| s.rank == HINT)).count();
        if hints >= 4 || shelf.len() >= 128 ||
            shelf.iter().map(|x| x.1).sum::<u64>() + (2 << 20) > plan.hold_bytes {
            slot.defer_hint();
            return;
        }
    }
    let mut event = p.trace("probe_failed", p.queued_at.load(Ordering::Acquire));
    slot.started.store(true, Ordering::Release);
    plan.tried.fetch_add(1, Ordering::Relaxed);
    let start = Instant::now();
    PAYLOAD.set(0);
    let selected = !plan.catalog.is_empty();
    let create_cached = selected && plan.make_cached && plan.hold_bytes != 0;
    if super::adaptive::enabled() && selected && !create_cached && plan.hold_bytes == 0 {
        // Opt-in materialization-only arm. Never imply that a disk hit
        // yielded an object when the caller chose zero residency.
        crate::f2::source("materialize_only");
    }
    // Stage ordinary translations first. If a different key is now
    // blocking, return the driver lane to it before starting Create.
    // A speculative failure leaves no negative cache. Quad fallback
    // and any shader replacements are resolved by the regular builder.
    if super::adaptive::enabled() {
        #[cfg(test)]
        let standalone = super::super::replay::standalone();
        #[cfg(not(test))]
        let standalone = false;
        if !standalone {
            if !probe(|| p.shaders.iter().all(|s| s.translated().is_some())) {
                plan.failed.fetch_add(1, Ordering::Relaxed);
                return;
            }
            if p.asked.load(Ordering::Acquire) == u64::MAX
                && (!open() || super::adaptive::busy() || !room())
            {
                plan.elapsed_us.fetch_add(start.elapsed().as_micros() as u64, Ordering::Relaxed);
                crate::f2::Pso::outcome(&mut event, "dxil_ready_deferred");
                slot.started.store(false, Ordering::Release);
                if slot.rank == HINT {
                    slot.defer_hint();
                    return;
                }
                let mut q = super::QUEUE.lock().unwrap_or_else(|e| e.into_inner());
                if open() && slot.rank != HINT {
                    q.ahead.insert(slot.rank, p.clone());
                }
                return;
            }
        }
    }
    let (made, passed) = probe(|| {
        super::super::blobs::unless_on_disk(!create_cached, || {
            HostPipeline::new(&p.shaders, p.graphics_state(), p.base.is_some())
        })
    });
    plan.elapsed_us
        .fetch_add(start.elapsed().as_micros() as u64, Ordering::Relaxed);
    if passed {
        crate::f2::Pso::outcome(&mut event, "disk_index");
        plan.skipped.fetch_add(1, Ordering::Relaxed);
    } else if let Some(made) = made {
        plan.built.fetch_add(1, Ordering::Relaxed);
        let mut shelf = plan.shelf.lock().unwrap_or_else(|e| e.into_inner());
        // Driver allocation sizes aren't public. Budget actual blob bytes
        // plus source containers and a floor per object. Bound the process
        // separately via available commit and the adapter budget.
        let charge = PAYLOAD.get().max(64 << 10)
            + p.shaders
                .iter()
                .map(|s| s.container.len() as u64)
                .sum::<u64>();
        let retain = if selected {
            // At most four not-yet-consumed first-bind guesses. They
            // cannot push out a ranked object or exceed the common budget.
            let room = slot.rank != HINT || shelf.iter().filter(|(p,_)| p.ahead.get().is_some_and(|s| s.rank == HINT)).count() < 4;
            room && shelf.len() < 128 && shelf.iter().map(|r| r.1).sum::<u64>() + charge <= plan.hold_bytes
        } else {
            shelf.len() < KEEP
        };
        if open() && retain {
            crate::f2::Pso::outcome(&mut event, "retained");
            if slot.rank == HINT {
                slot.deadline_ms.store(crate::host::now_ms() + HINT_LIFETIME_MS, Ordering::Relaxed);
            }
            shelf.push((p.clone(), charge));
            *value = Some(Box::new(made));
        } else if p.asked.load(Ordering::Relaxed) != u64::MAX {
            crate::f2::Pso::outcome(&mut event, "handoff");
            // An active demand will take this value immediately.
            *value = Some(Box::new(made));
        } else {
            crate::f2::Pso::outcome(&mut event, "retention_limit");
        }
    } else {
        // Do not set Pending::made, warmed or queue_state on a failure.
        plan.failed.fetch_add(1, Ordering::Relaxed);
    }
}

pub(super) fn take(p: &Pending) -> Option<HostPipeline> {
    let slot = p.ahead.get()?;
    let h = slot
        .value
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .take()?;
    if let Some(plan) = plan() {
        if !plan.catalog.is_empty() {
            plan.shelf
                .lock()
                .unwrap_or_else(|e| e.into_inner())
                .retain(|(item, _)| !std::ptr::eq(item.as_ref(), p));
        }
        crate::f2::source("retained");
        plan.taken.fetch_add(1, Ordering::Relaxed);
    }
    Some(*h)
}

/// Residency checks are separate from disk checkpoints. The sweep
/// only queues work. All COM releases run on the writer, outside locks.
pub(in crate::pipeline) fn resident() -> bool {
    super::adaptive::enabled() && open() && plan().is_some_and(|p| {
        p.shelf.try_lock().is_ok_and(|s| !s.is_empty())
    })
}

pub(in crate::pipeline) fn trim() -> usize {
    let Some(p) = plan() else { return 0 };
    let mut expired = 0;
    let pressure = !p.catalog.is_empty() && device_available() && !room();
    let closed = !open();
    if closed || pressure || hints_enabled() {
        let retained = if !closed && super::adaptive::enabled() {
            let level = if pressure {
                super::adaptive::pressure(super::avail_commit_bytes(), memory())
            } else {
                super::adaptive::Pressure::Normal
            };
            let now = crate::host::now_ms();
            let mut shelf = p.shelf.lock().unwrap_or_else(|e| e.into_inner());
            // Only recycle the capacity, never restart speculative Create
            // for an expired hint. Expiry also works below the pressure floor.
            let mut cut: Vec<_> = shelf.extract_if(.., |(item, _)| {
                item.asked.load(Ordering::Acquire) == u64::MAX &&
                item.ahead.get().is_some_and(|s| {
                    s.rank == HINT && now >= s.deadline_ms.load(Ordering::Relaxed)
                })
            }).collect();
            if level != super::adaptive::Pressure::Normal {
                shelf.sort_by_key(|(item, charge)| {
                    let recipe = item.ahead.get().and_then(|s| p.catalog.get(s.rank));
                    recipe.map_or(0, |r| {
                        super::adaptive::value(r.phase, r.cost, *charge, super::adaptive::lanes() == 1)
                    })
                });
            }
            let requested = super::adaptive::cut(level, shelf.iter().rev().map(|r| r.1));
            let remaining = if level == super::adaptive::Pressure::Critical {
                requested
            } else {
                requested.saturating_sub(cut.len())
            };
            cut.extend(shelf.drain(..remaining));
            let n = cut.len();
            let left = shelf.len();
            let estimated_left = shelf.iter().map(|r| r.1).sum::<u64>();
            drop(shelf);
            if n > 0 {
                tracing::info!(?level, n, left, estimated_left, "PSO selective pressure release");
            }
            cut
        } else {
            std::mem::take(&mut *p.shelf.lock().unwrap_or_else(|e| e.into_inner()))
        };
        let mut bytes = 0u64;
        for (item, charge) in retained {
            if let Some(s) = item.ahead.get() {
                let value = s.value.lock().unwrap_or_else(|e| e.into_inner()).take();
                if value.is_some() {
                    s.started.store(false, Ordering::Release);
                }
                if value.is_some() && crate::f2::on() {
                    crate::f2::emit(
                        "discard",
                        format_args!(
                            "key={} reason={}",
                            item.key(),
                            if closed { "window_closed" } else if pressure { "budget" } else { "hint_timeout" }
                        ),
                    );
                }
                if value.is_some() { expired += 1; bytes += charge; }
            }
        }
        if expired > 0 {
            tracing::info!(expired, estimated_bytes=bytes, "PSO shelf reclaimed");
        }
    }
    expired
}

pub(in crate::pipeline) fn save() {
    super::adaptive::save();
    let Some(p) = plan() else { return };
    let expired = if !open() || !super::adaptive::enabled() { trim() } else { 0 };
    if !p.dirty.swap(false, Ordering::AcqRel) {
        return;
    }
    let history = p.history.lock().unwrap_or_else(|e| e.into_inner()).clone();
    if !history.is_empty()
        && let Some(dir) = super::super::blobs::dir()
    {
        let (keys, _) = merge(&history, &p.previous);
        if let Err(error) = write(&dir.join(FILE), &keys) {
            p.dirty.store(true, Ordering::Release);
            tracing::warn!(%error,"pipeline ahead: history not saved");
        }
    }
    tracing::info!(
        asks = history.len(),
        tried = p.tried.load(Ordering::Relaxed),
        on_disk = p.skipped.load(Ordering::Relaxed),
        built = p.built.load(Ordering::Relaxed),
        failed = p.failed.load(Ordering::Relaxed),
        taken = p.taken.load(Ordering::Relaxed),
        expired,
        worker_us = p.elapsed_us.load(Ordering::Relaxed),
        "pipeline ahead: checkpoint"
    );
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn hint_admission_can_retry_without_another_slot_or_busy_loop() {
        let slot = Slot {
            rank: HINT,
            queued: AtomicBool::new(true),
            started: AtomicBool::new(false),
            deadline_ms: AtomicU64::new(0),
            value: Mutex::new(None),
        };
        assert!(!slot.may_retry());
        slot.defer_hint();
        assert!(!slot.queued.load(Ordering::Acquire));
        assert!(slot.deadline_ms.load(Ordering::Relaxed) >= RETRY_MS);
        slot.deadline_ms.store(0, Ordering::Relaxed);
        assert!(slot.may_retry());
        slot.queued.store(true, Ordering::Release);
        assert!(!slot.may_retry());
    }

    #[test]
    fn prediction_that_did_not_start_does_not_count_as_coverage() {
        let slot = Slot {
            rank: 5,
            queued: AtomicBool::new(true),
            started: AtomicBool::new(false),
            deadline_ms: AtomicU64::new(0),
            value: Mutex::new(None),
        };
        assert!(missed(None));
        assert!(missed(Some(&slot)));
        slot.started.store(true, Ordering::Release);
        assert!(!missed(Some(&slot)));
    }

    #[test]
    fn unexpected_requests_stop_starts_until_the_last_one_finishes() {
        let p = Pacing::default();
        assert_eq!(p.delay(0), Duration::from_millis(FIRST_BATCH_MS));
        assert_eq!(p.delay(20), Duration::ZERO);
        p.enter();
        p.enter();
        p.leave(1000);
        assert!(!p.delay(1900).is_zero());
        p.leave(2000);
        assert_eq!(p.delay(2099), Duration::from_millis(1));
        assert!(p.delay(2100).is_zero());
    }

    #[test]
    fn bounded_recent_first_without_duplicates() {
        let keys: Vec<_> = (0..MAX_HINTS + 2).map(|n| format!("{n:032x}")).collect();
        let (out, ranks) = merge(&[keys[2].clone(), keys[0].clone(), keys[2].clone()], &keys);
        assert_eq!(out.len(), MAX_HINTS);
        assert_eq!(ranks.len(), MAX_HINTS);
        assert_eq!(ranks[&keys[2]], 0);
        assert_eq!(ranks[&keys[0]], 1);
        assert_eq!(ranks[&keys[1]], 2);
        assert!(!ranks.contains_key(&keys[MAX_HINTS]));
    }

    #[test]
    fn rejects_other_versions_torn_files_and_path_like_keys() {
        let path = std::env::temp_dir().join(format!("psos-{}-history.txt", std::process::id()));
        let keys = vec!["10".repeat(16), "a0".repeat(16)];
        write(&path, &keys).unwrap();
        assert_eq!(read(&path).unwrap(), keys);
        write(&path, &keys[..1]).unwrap();
        assert_eq!(read(&path).unwrap(), keys[..1]);
        let good = std::fs::read(&path).unwrap();
        for i in [0, 10, good.len() - 6, good.len() - 1] {
            let mut corrupt = good.clone();
            corrupt[i] ^= 1;
            std::fs::write(&path, &corrupt).unwrap();
            assert!(read(&path).is_none());
        }
        std::fs::write(&path, &good[..good.len() - 2]).unwrap();
        assert!(read(&path).is_none());
        write(&path, &["/".repeat(32)]).unwrap();
        assert!(read(&path).is_none());
        write(&path, &vec!["10".repeat(16); MAX_HINTS + 2]).unwrap();
        assert!(read(&path).is_none());
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn shared_quad_translation_is_single_flight() {
        use std::sync::atomic::AtomicUsize;
        let cell = OnceLock::new();
        let gate = Mutex::new(());
        let calls=AtomicUsize::new(0);
        let barrier=std::sync::Barrier::new(6);
        std::thread::scope(|s| {
            for i in 0..6 {
                let execute = || super::super::super::quad_once(&gate,&cell,||{
                    calls.fetch_add(1,Ordering::SeqCst);
                    std::thread::sleep(Duration::from_millis(5));
                    Some(72u32)
                });
                let fence=&barrier;
                s.spawn(move ||{
                    fence.wait();
                    let result=if i<4 {probe(execute)} else {execute()};
                    assert_eq!(result,Some(&72));
                });
            }
        });
        assert_eq!(calls.load(Ordering::SeqCst),1);
    }

    #[test]
    fn failed_speculative_translation_is_retryable_and_demand_failure_is_final() {
        let cell: OnceLock<Option<u32>> = OnceLock::new();
        assert!(probe(|| super::super::super::timed(&cell, || None)).is_none());
        assert!(cell.get().is_none());
        assert!(!probing());
        assert!(super::super::super::timed(&cell, || None).is_none());
        assert!(matches!(cell.get(), Some(None)));
        assert!(super::super::super::timed(&cell, || panic!("cached failure")).is_none());
    }

    #[test]
    fn admission_needs_real_card_and_system_room() {
        let mut m = crate::cardmem::Figures {
            budget: 7 << 30,
            system: 7 << 30,
            used: 0,
        };
        let commit = super::super::COMMIT_LOW_BYTES;
        assert!(!admitted(None, Some(m)));
        assert!(!admitted(Some(commit), None));
        assert!(!admitted(Some(commit - 1), Some(m)));
        m.used = m.target();
        assert!(!admitted(Some(commit), Some(m)));
        m.used -= 1;
        assert!(admitted(Some(commit), Some(m)));
    }

    #[test]
    fn probe_does_not_leak_into_later_demand_after_panic() {
        assert!(std::panic::catch_unwind(|| probe(|| panic!("injected"))).is_err());
        assert!(!probing());
    }
}
