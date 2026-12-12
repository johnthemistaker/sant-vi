//! Index whole streaming textures as their existing upload drain publishes them.
use super::*;
use std::sync::Weak;
use std::time::Instant;

const SAMPLE_MS: u64 = 250;
const BUSY_MS: u64 = 16;
const RETRY_MS: u64 = 500;
const QUIET_MS: u64 = 750;
const GROWTH_MS: u64 = 1500;
const STABLE_MS: u64 = 300;
const SOURCE_TRIES: usize = 8;
const MAX_HANDLES: usize = 24;
const MAX_SLOTS: usize = 64;
const MAX_PLACEMENT_US: u128 = 650;

#[derive(Default)]
pub(crate) struct Index {
    images: HashMap<usize, Image>,
    by_heap: HashMap<u64, BTreeSet<usize>>,
    policy: Policy,
    kept_copy: Option<(u64, Vec<CompactionMove>)>,
}

struct Image {
    source: Weak<Hosted>,
    name: Option<Name>,
    handles: BTreeSet<u64>,
    heap: Option<u64>,
    changed: u64,
}

#[derive(Default)]
struct Policy {
    growth: u64,
    until: u64,
    last_move: Option<(u64, u64)>,
    scan: smallvec::SmallVec<[heap::EvacuationBlock; 32]>,
    cursor: usize,
}

impl Policy {
    fn growth_quiet(&mut self, now: u64, growth: u64) -> bool {
        if growth != self.growth {
            let new = growth.saturating_sub(self.growth);
            self.growth = growth;
            if new >= 2
                || self
                    .last_move
                    .is_some_and(|(at, _)| now.saturating_sub(at) < GROWTH_MS)
            {
                self.until = now.saturating_add(GROWTH_MS);
            }
        }
        now >= self.until
    }
}

impl Index {
    fn show(&mut self, handle: u64, source: &Arc<Hosted>, name: Option<Name>) {
        let key = Arc::as_ptr(source) as usize;
        let row = self.images.entry(key).or_insert_with(|| Image {
            source: Arc::downgrade(source),
            name,
            handles: BTreeSet::new(),
            heap: None,
            changed: 0,
        });
        if row.handles.insert(handle) {
            row.changed = crate::host::now_ms();
        }
        self.ready(source);
    }

    pub(crate) fn ready(&mut self, source: &Arc<Hosted>) {
        let key = Arc::as_ptr(source) as usize;
        let Some(row) = self.images.get_mut(&key).filter(|row| row.heap.is_none()) else {
            return;
        };
        let Some(resource) = source.made() else {
            return;
        };
        let id = heap::heap_id(resource).unwrap_or(0);
        row.heap = Some(id);
        if id != 0 {
            self.by_heap.entry(id).or_default().insert(key);
        }
    }

    fn unshow(&mut self, handle: u64, source: &Arc<Hosted>, keep: bool) {
        let key = Arc::as_ptr(source) as usize;
        let Some(row) = self.images.get_mut(&key) else {
            return;
        };
        if row.handles.remove(&handle) {
            row.changed = crate::host::now_ms();
        }
        if !row.handles.is_empty() || keep {
            self.ready(source);
        } else {
            self.remove(key);
        }
    }

    pub(crate) fn forget_unused(&mut self, source: &Arc<Hosted>) {
        let key = Arc::as_ptr(source) as usize;
        if self
            .images
            .get(&key)
            .is_some_and(|row| row.handles.is_empty())
        {
            self.remove(key);
        }
    }

    fn remove(&mut self, key: usize) -> Option<Image> {
        let row = self.images.remove(&key)?;
        if let Some(id) = row.heap
            && let Some(members) = self.by_heap.get_mut(&id)
        {
            members.remove(&key);
            if members.is_empty() {
                self.by_heap.remove(&id);
            }
        }
        Some(row)
    }

    pub(crate) fn replace(&mut self, old: &Arc<Hosted>, new: &Arc<Hosted>) {
        let Some(mut row) = self.remove(Arc::as_ptr(old) as usize) else {
            return;
        };
        row.source = Arc::downgrade(new);
        row.heap = None;
        row.changed = crate::host::now_ms();
        self.images.insert(Arc::as_ptr(new) as usize, row);
        self.ready(new);
    }
}

impl Store {
    pub(in super::super) fn compact_show(
        &mut self,
        handle: u64,
        r: &Record,
        source: &Arc<Hosted>,
        name: Option<Name>,
        whole: bool,
    ) {
        if heap::mode() == 2 {
            self.compact_unshow(handle, r);
            if whole {
                self.compact.show(handle, source, name);
            }
        }
    }

    pub(in super::super) fn compact_unshow(&mut self, handle: u64, r: &Record) {
        let Some((_, _, source)) = &r.shown else {
            return;
        };
        let keep = r
            .shown_name
            .and_then(|name| self.by_name.get(&name))
            .is_some_and(|stored| Arc::ptr_eq(&stored.hosted, source));
        self.compact.unshow(handle, source, keep);
    }
}

// Only inspect members of the candidate heap. Native counts detect pieces
// held by unindexed, incomplete, queued, or lingering resources.
fn gather(
    m: &Mips,
    block: heap::EvacuationBlock,
    now: u64,
    active: bool,
    finished: u64,
    complete: &impl Fn(&Hosted, u64) -> bool,
) -> Option<Vec<Group>> {
    let members = m.store.compact.by_heap.get(&block.id)?;
    if members.len() as u64 != block.allocations {
        return None;
    }
    let mut groups = Vec::with_capacity(members.len());
    let (mut handles, mut slots) = (0, 0);
    for key in members {
        let row = m.store.compact.images.get(key)?;
        handles += row.handles.len();
        if handles > MAX_HANDLES || now.saturating_sub(row.changed) < STABLE_MS {
            return None;
        }
        let source = row.source.upgrade()?;
        if !complete(&source, finished) {
            return None;
        }
        let users = row.handles.len();
        let name = row.name;
        match name {
            Some(name) => {
                let stored = m.store.by_name.get(&name)?;
                if !Arc::ptr_eq(&stored.hosted, &source) || stored.users as usize != users {
                    return None;
                }
            }
            None if users != 1 => return None,
            None => {}
        }
        let mut indices = Vec::with_capacity(users);
        for &handle in &row.handles {
            let (at, generation) = parts(handle)?;
            let slot = m.slots.get(at as usize)?;
            let r = slot.record.as_ref()?;
            if !active
                || slot.generation != generation
                || r.loaded.is_some()
                || !r.shown_whole
                || !r.changes.is_empty()
                || r.shown_name != name
                || !r
                    .shown
                    .as_ref()
                    .is_some_and(|(_, _, h)| Arc::ptr_eq(h, &source))
                || !crate::texevents::stable_for_compaction(handle, &source)
            {
                return None;
            }
            slots += Hosted::compaction_slot_count(handle);
            if slots > MAX_SLOTS {
                return None;
            }
            indices.push(at as usize);
        }
        groups.push(Group {
            source,
            name,
            indices,
            blocked: false,
        });
    }
    let bytes = groups
        .iter()
        .try_fold(0, |bytes, group| Some(bytes + group.source.bytes()?))?;
    (bytes == block.used).then_some(groups)
}

pub(crate) fn compact_adaptive(
    device: &ID3D12Device,
    number: u64,
    queues_idle: impl FnOnce() -> bool,
    complete: impl Fn(&Hosted, u64) -> bool,
    publish: impl Fn(&Hosted, ID3D12Resource, u64, u64) -> Arc<Hosted>,
    send: impl FnOnce(&[CompactionMove]) -> bool,
) -> Vec<u64> {
    static NEXT: AtomicU64 = AtomicU64::new(0);
    static ARMED: AtomicU64 = AtomicU64::new(0);
    static NEXT_IDLE: AtomicU64 = AtomicU64::new(0);
    static KEPT_COPY: AtomicU64 = AtomicU64::new(0);
    let kept = KEPT_COPY.load(Relaxed);
    if kept != 0 {
        if crate::host::finished() < kept {
            return Vec::new();
        }
        let Ok(mut guard) = MIPS.try_lock() else {
            return Vec::new();
        };
        KEPT_COPY.store(0, Relaxed);
        if let Some(m) = guard.as_mut()
            && let Some((copied, moves)) = m.store.compact.kept_copy.take()
        {
            let unchanged = moves.iter().all(|job| {
                job.group
                    .name
                    .and_then(|name| m.store.by_name.get(&name))
                    .is_some_and(|stored| {
                        stored.users == 0 && Arc::ptr_eq(&stored.hosted, &job.group.source)
                    })
            });
            if crate::f2::on() {
                crate::f2::emit(
                    "texture_kept_copy",
                    format_args!(
                        "submission={number} copied={copied} published={unchanged} textures={}",
                        moves.len(),
                    ),
                );
            }
            if unchanged {
                return install(m, moves, copied, publish);
            }
        }
        return Vec::new();
    }
    let now = crate::host::now_ms();
    let scan_due = now >= NEXT.load(Relaxed);
    if !scan_due && (now >= ARMED.load(Relaxed) || now < NEXT_IDLE.load(Relaxed)) {
        return Vec::new();
    }
    NEXT_IDLE.store(now.saturating_add(BUSY_MS), Relaxed);
    let began = Instant::now();
    let mut queues_idle = Some(queues_idle);
    let native = if scan_due {
        NEXT.store(now.saturating_add(SAMPLE_MS), Relaxed);
        ARMED.store(0, Relaxed);
        let Some(figures) = crate::cardmem::figures() else {
            return Vec::new();
        };
        if figures.used < figures.target() {
            return Vec::new();
        }
        heap::evacuation_blocks()
    } else {
        if !queues_idle.take().is_some_and(|idle| idle()) {
            return Vec::new();
        }
        None
    };
    let Ok(mut guard) = MIPS.try_lock() else {
        return Vec::new();
    };
    let Some(m) = guard.as_mut() else {
        return Vec::new();
    };
    let policy = &mut m.store.compact.policy;
    if let Some((blocks, growth)) = native {
        if !policy.growth_quiet(now, growth) {
            NEXT.store(policy.until, Relaxed);
            return Vec::new();
        }
        policy.scan.clear();
        policy.scan.extend_from_slice(blocks.as_ref());
    } else if scan_due {
        return Vec::new();
    }
    let count = policy.scan.len();
    if count == 0 {
        return Vec::new();
    }
    let growth = policy.growth;
    let active = queues_idle.is_none_or(|idle| idle());
    if !active {
        ARMED.store(now.saturating_add(SAMPLE_MS), Relaxed);
    }
    let completed = if active {
        number.saturating_sub(1)
    } else {
        crate::host::finished()
    };
    let mut considered = 0;
    for _ in 0..count.min(SOURCE_TRIES) {
        let policy = &mut m.store.compact.policy;
        let block = policy.scan[policy.cursor % count];
        policy.cursor = policy.cursor.wrapping_add(1);
        if policy
            .last_move
            .is_some_and(|(at, id)| id == block.id && now.saturating_sub(at) < GROWTH_MS)
        {
            continue;
        }
        considered += 1;
        let Some(groups) = gather(m, block, now, active, completed, &complete) else {
            continue;
        };
        let trace = crate::f2::on();
        let reserved_before = if trace {
            crate::texheap::bytes().map_or(0, |[reserved, _]| reserved)
        } else {
            0
        };
        let mut moves = Vec::with_capacity(groups.len());
        let mut left = block.used;
        let placing = Instant::now();
        for group in groups {
            if placing.elapsed().as_micros() > MAX_PLACEMENT_US {
                break;
            }
            let Some(old) = group.source.made() else {
                break;
            };
            if !heap::copyable(device, old, group.source.desc()) {
                break;
            }
            let Some((into, bytes)) = heap::relocate(device, old, block.id, left) else {
                break;
            };
            left -= bytes;
            moves.push(CompactionMove { group, into, bytes });
        }
        // Reservations roll back together on failure. Dropping them cannot
        // change any registry entry or release a still-referenced source.
        let sent = left == 0
            && !moves.is_empty()
            && heap::evacuation_unchanged(moves[0].from(), block)
            && send(&moves);
        if trace {
            crate::f2::emit(
                "texture_evacuation",
                format_args!(
                    "submission={number} id={} capacity={} source_bytes={} placed={} submitted={sent} active={active} reserved_before={reserved_before} growth={growth} cpu_us={}",
                    block.id,
                    block.capacity,
                    block.used,
                    moves.len(),
                    began.elapsed().as_micros(),
                ),
            );
        }
        ARMED.store(0, Relaxed);
        if sent {
            m.store.compact.policy.last_move = Some((now, block.id));
            NEXT.store(now.saturating_add(QUIET_MS), Relaxed);
            if active {
                return install(m, moves, number, publish);
            }
            // A cache hit can become visible immediately. Keep serving the
            // old, complete version until this graphics copy has landed.
            m.store.compact.kept_copy = Some((number, moves));
            KEPT_COPY.store(number, Relaxed);
            return Vec::new();
        }
        NEXT.store(now.saturating_add(RETRY_MS), Relaxed);
        return Vec::new();
    }
    if scan_due && crate::f2::on() {
        crate::f2::emit(
            "texture_probe",
            format_args!(
                "submission={number} candidates={count} examined={considered} active={active} growth={growth} cpu_us={}",
                began.elapsed().as_micros(),
            ),
        );
    }
    Vec::new()
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn transient_growth_postpones_maintenance_and_allows_recovery() {
        let mut policy = Policy::default();
        assert!(policy.growth_quiet(100, 1));
        assert!(!policy.growth_quiet(200, 3));
        assert!(!policy.growth_quiet(1699, 3));
        assert!(policy.growth_quiet(1700, 3));
        policy.last_move = Some((1800, 17));
        assert!(!policy.growth_quiet(1810, 4));
        assert!(policy.growth_quiet(3310, 4));
    }
}
