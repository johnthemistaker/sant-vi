//! Select and publish a batch using the normal streaming handles and registry.

use super::*;
use crate::texheap::compaction as heap;

#[path = "adaptive.rs"]
mod adaptive;
pub(crate) use adaptive::{Index, compact_adaptive};

const MAX_BYTES: u64 = 32 << 20;
const MAX_TEXTURES: usize = 48;
const MAX_REFUSALS: u32 = 4;

struct Group {
    source: Arc<Hosted>,
    name: Option<Name>,
    indices: Vec<usize>,
    blocked: bool,
}

pub(crate) struct CompactionMove {
    group: Group,
    pub(crate) into: ID3D12Resource,
    bytes: u64,
}

impl CompactionMove {
    pub(crate) fn from(&self) -> &ID3D12Resource {
        self.group
            .source
            .made()
            .expect("selected compaction source")
    }

    pub(crate) fn rest(&self) -> D3D12_RESOURCE_STATES {
        self.group.source.rest()
    }
}

/// The caller serializes submissions and submits a direct list before this
/// publishes anything. No CPU wait is required to order the physical copy.
pub(crate) fn compact_streaming(
    device: &ID3D12Device,
    number: u64,
    complete: impl Fn(&Hosted, u64) -> bool,
    publish: impl Fn(&Hosted, ID3D12Resource, u64, u64) -> Arc<Hosted>,
    send: impl FnOnce(&[CompactionMove]) -> bool,
) -> Vec<u64> {
    if !heap::enabled() {
        return Vec::new();
    }
    static LAST_FRAME: AtomicU64 = AtomicU64::new(0);
    let frame = crate::frame::current().saturating_add(1);
    if LAST_FRAME.fetch_max(frame, Relaxed) >= frame {
        return Vec::new();
    }
    // A descriptor that once showed another handle need not be covered
    // by the same-handle hold. Do not expose its replacement while an
    // earlier submission can still fetch that descriptor. Never wait here.
    if !safe_publication(number, crate::host::finished()) {
        return Vec::new();
    }
    let Some(scan) = heap::candidates() else {
        return Vec::new();
    };
    // Upkeep can wait for another frame when a worker is publishing texture data.
    let Ok(mut guard) = MIPS.try_lock() else {
        return Vec::new();
    };
    let Some(m) = guard.as_mut() else {
        return Vec::new();
    };
    let finished = crate::host::finished();
    let sparse = scan.as_ref();
    let mut groups = HashMap::new();
    for (index, slot) in m.slots.iter().enumerate() {
        let Some(r) = slot.record.as_ref() else {
            continue;
        };
        let Some((_, _, source)) = r.shown.as_ref() else {
            continue;
        };
        let picked = groups.entry(Arc::as_ptr(source)).or_insert_with(|| {
            if !complete(source, finished) {
                return None;
            }
            let id = heap::heap_id(source.made()?)?;
            let rank = sparse.iter().position(|&other| other == id)?;
            let group = Group {
                source: source.clone(),
                name: r.shown_name,
                indices: Vec::new(),
                blocked: false,
            };
            Some((rank, id, group))
        });
        let Some((_, _, group)) = picked else {
            continue;
        };
        // Loaded handles can also be named by objects or read_now. Ordinary
        // mip handles expose read-only views, with old descriptor holds intact.
        group.blocked |= !crate::texevents::stable_for_compaction(
            handle_of(index as u32, slot.generation), source)
            || r.loaded.is_some()
            || !r.shown_whole
            || !r.changes.is_empty()
            || group.name != r.shown_name;
        group.indices.push(index);
    }
    let mut candidates: Vec<_> = groups
        .into_values()
        .flatten()
        .filter(|(_, _, group)| {
            !group.blocked
                && match group.name {
                    Some(name) => m.store.by_name.get(&name).is_some_and(|stored| {
                        Arc::ptr_eq(&stored.hosted, &group.source)
                            && stored.users as usize == group.indices.len()
                    }),
                    None => group.indices.len() == 1,
                }
        })
        .collect();
    candidates.sort_unstable_by_key(|(rank, _, group)| (*rank, group.indices[0]));
    let mut moves = Vec::new();
    let (mut moved_bytes, mut refused) = (0, 0);
    for (_, id, group) in candidates {
        if moves.len() >= MAX_TEXTURES || moved_bytes >= MAX_BYTES || refused >= MAX_REFUSALS {
            break;
        }
        let Some(old) = group.source.made() else {
            continue;
        };
        if !heap::copyable(device, old, group.source.desc()) {
            continue;
        }
        let Some((into, bytes)) = heap::relocate(device, old, id, MAX_BYTES - moved_bytes) else {
            refused += 1;
            continue;
        };
        moved_bytes += bytes;
        moves.push(CompactionMove { group, into, bytes });
    }
    let sent = !moves.is_empty() && send(&moves);
    if (sent || refused != 0 || !moves.is_empty()) && crate::f2::on() {
        crate::f2::emit(
            "texture_move",
            format_args!(
                "submission={number} submitted={sent} placed={} bytes={moved_bytes} refused={refused}",
                moves.len(),
            ),
        );
    }
    if !sent {
        return Vec::new();
    }

    install(m, moves, number, publish)
}

fn install(
    m: &mut Mips,
    moves: Vec<CompactionMove>,
    number: u64,
    publish: impl Fn(&Hosted, ID3D12Resource, u64, u64) -> Arc<Hosted>,
) -> Vec<u64> {
    let mut refreshed = Vec::new();
    for CompactionMove { group, into, bytes } in moves {
        let new = publish(&group.source, into, bytes, number);
        if heap::mode() == 2 {
            m.store.compact.replace(&group.source, &new);
        }
        if let Some(stored) = group.name.and_then(|name| m.store.by_name.get_mut(&name)) {
            stored.hosted = new.clone();
        }
        for index in group.indices {
            let slot = &mut m.slots[index];
            let handle = handle_of(index as u32, slot.generation);
            let r = slot
                .record
                .as_mut()
                .expect("compaction holds the handle lock");
            let (first, shape, hosted) = r
                .shown
                .as_mut()
                .expect("compaction selected a shown texture");
            crate::texevents::handle_shows(handle, r.key, *first, shape.clone(), new.clone());
            *hosted = new.clone();
            refreshed.push(handle);
        }
    }
    // The descriptor path can consult MIPS. Remake slots after returning.
    refreshed
}

fn safe_publication(number: u64, completed: u64) -> bool {
    number > 0 && completed >= number - 1
}

#[cfg(test)]
#[test]
fn no_publication_while_an_older_reader_may_run() {
    assert!(!safe_publication(0, 0));
    assert!(safe_publication(1, 0));
    assert!(!safe_publication(23, 21));
    assert!(safe_publication(23, 22));
}
