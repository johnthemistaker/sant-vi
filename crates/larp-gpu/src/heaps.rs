//! Host buffers cut from heaps of ours, for the buffers a frame makes and
//! lets go.
//!
//! A committed buffer is an allocation of the graphics kernel's on
//! Microsoft's runtime (`crate::made`): made and freed every frame by the
//! hundred, they keep the card at paging work. A placed buffer is a piece of
//! a heap that stays: making one maps nothing, and letting it go gives its
//! piece back for the next. vkd3d-proton cuts its buffers so by itself.
//!
//! A piece is whole multiples of 64 KiB, the alignment D3D12 places a
//! buffer on; it is given back when the host destroys the buffer, by a
//! private-data object of the buffer's that the host releases then (as
//! `crate::host`'s `Gone`). The layer lets a buffer go only once the
//! submissions that name it have finished (`crate::host::retire`, a list's
//! reset), so a piece is never taken again while the card may use it.
//!
//! What a piece holds when it is taken again is what the buffer before it
//! held: a committed buffer starts zeroed, a placed one does not. So only
//! buffers whose taker writes every byte it reads later are cut here: upload
//! memory the CPU fills, read-back buffers a copy fills, ray tracing's
//! structures, scratch, decoded inputs, instance arrays and compacted sizes
//! (zeroed by their maker), and a list's indirect arguments. Host copies of
//! title memory, which are read where nothing was written, stay committed
//! (the fed graphics heap's is placed over a heap of its own, new and
//! zeroed: `Host::uav_buffer_in_heap`).
//!
//! A piece may also be taken with no buffer in it ([`Tiles`]): the memory
//! that tiles of a reserved buffer are mapped to, ray tracing's structure
//! memory and positions' pool (`crate::sparse`), whose takers write every
//! byte before it is read too.
//!
//! **Heaps go back.** A piece is taken from the fullest heap that has room
//! for it, so that pieces gather in few heaps and the others empty. A heap
//! with every piece free is released, but for one spare of each kind kept
//! empty for the next buffers: made and let go every frame, they would
//! otherwise make and release a heap at the boundary. When memory use
//! reaches the target on a tight-budget card, the sweep can release a card
//! spare that has stayed empty for several seconds. A heap's number stays
//! its own while it lives (pieces name it); a released
//! one's number is taken by the next heap made. Releasing is safe once every
//! piece is free: a buffer's piece is given back when the host destroys the
//! buffer, and a [`Tiles`] only once no tile is mapped to it and no
//! submission may use it.
//!
//! **The lock.** `POOLS` protects the table of heaps and their free pieces.
//! The driver call that makes a heap is made with no lock held; the heap is
//! installed under the lock afterwards, its number looked for again there
//! ([`take`]). A heap is released after the lock is let go ([`put_back`]).

use std::collections::BTreeMap;
use std::ffi::c_void;
use std::sync::Mutex;
use std::sync::atomic::{AtomicU32, AtomicU64, Ordering};

use windows::Win32::Graphics::Direct3D12::*;
use windows::Win32::Graphics::Dxgi::Common::DXGI_SAMPLE_DESC;
use windows::core::{GUID, HRESULT, IUnknown, Interface};

/// A heap's size, and the largest buffer cut from one (larger ones are
/// committed, as before).
const HEAP: u64 = 128 << 20;
const MOST: u64 = 32 << 20;
/// What a buffer is placed on (`D3D12_DEFAULT_RESOURCE_PLACEMENT_ALIGNMENT`).
const STEP: u64 = 64 << 10;
/// Let buffers made every frame keep reusing the spare under pressure.
const SPARE_IDLE_MS: u64 = 5_000;

/// Where a buffer's memory is and how it is reached.
#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(usize)]
pub(crate) enum Kind {
    /// The card's memory; shaders may write it.
    Card = 0,
    /// Upload memory, mapped for writing.
    Upload = 1,
    /// Read-back memory.
    ReadBack = 2,
    /// System memory the CPU maps (write-back) and shaders read and write
    /// (`Host::shared_buffer`'s).
    Shared = 3,
}

impl Kind {
    /// Where its heaps lie, for `crate::hostmem`.
    fn place(self) -> crate::hostmem::Place {
        if self == Kind::Card { crate::hostmem::Place::Card } else { crate::hostmem::Place::Pc }
    }
}

// One common spare and one COMMON/DEFAULT allocator. Tiles advance from
// zero (preserving consecutive heap offsets for UpdateTileMappings).
// Short-lived buffers come from the other end. Either class can still
// consume the whole heap, even when the other class is absent.
#[derive(Clone,Copy)]
struct Layout {
    bytes: u64,
    ends: bool,
}

const ORIGINAL: Layout = Layout { bytes: HEAP, ends: false };

fn layout(kind: Kind) -> Layout {
    if kind != Kind::Card { return ORIGINAL; }
    static SELECTED: std::sync::OnceLock<Layout> = std::sync::OnceLock::new();
    *SELECTED.get_or_init(|| {
        let layout = match std::env::var("LARP_CARD_HEAPS").as_deref() {
            Ok("mixed64") => Layout { bytes: 64 << 20, ends: false },
            Ok("ends128") => Layout { bytes: HEAP, ends: true },
            Ok("ends64") => Layout { bytes: 64 << 20, ends: true },
            _ => return ORIGINAL,
        };
        tracing::info!(bytes=layout.bytes, ends=layout.ends, "Sant-VI DEFAULT buffer heaps");
        layout
    })
}

// All DEFAULT bands live in one pool. The existing one-spare rule
// therefore holds across classes as well as across sizes.
#[derive(Clone,Copy,Debug,PartialEq,Eq)]
enum Band {General, Fixed, Geometry}

fn adaptive_spare() -> bool {
    static ADAPTIVE: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ADAPTIVE.get_or_init(|| std::env::var_os("LARP_HEAP_SPARE").is_some_and(|v| v == "adaptive"))
}

fn compatible_band(current: Band, requested: Band, empty: bool, same_size: bool, adaptive: bool) -> bool {
    current == requested || (adaptive && empty && same_size && current != Band::General && requested != Band::General)
}

fn band(kind:Kind,tile:Option<crate::hostmem::Pool>,bytes:u64)->Band{
    if kind!=Kind::Card{return Band::General}
    static MODE:std::sync::OnceLock<String>=std::sync::OnceLock::new();
    let mode=MODE.get_or_init(||std::env::var("LARP_TILE_HEAPS").unwrap_or_default()).as_str();
    match tile{
        Some(crate::hostmem::Pool::RayTracing) if bytes<=4<<20 && matches!(mode,"rt"|"split")=>Band::Fixed,
        Some(crate::hostmem::Pool::Geometry) if bytes<=16<<20 && mode=="split"=>Band::Geometry,
        _=>Band::General
    }
}
struct Heap {
    band:Band,
    born_ms: u64,
    generation: u64,
    released_at: u64,
    capacity: u64,
    heap: ID3D12Heap,
    /// Free pieces: offset to length, none touching another.
    free: BTreeMap<u64, u64>,
    /// Their bytes.
    free_bytes: u64,
    /// When a DEFAULT heap became completely free, cleared on reuse.
    empty_since: Option<u64>,
}

impl Heap {
    fn empty(&self) -> bool {
        self.free_bytes == self.capacity
    }
}

#[derive(Default)]
struct Pool {
    /// By number; `None`: released, the number free for the next heap made.
    heaps: Vec<Option<Heap>>,
    /// Said once: no more heaps of this kind can be made.
    refused: bool,
    retry_at: [u64; 3],
}
// SAFETY: D3D12 heaps are free-threaded.
unsafe impl Send for Pool {}

static POOLS: Mutex<[Pool; 4]> = Mutex::new([
    Pool { heaps: Vec::new(), refused: false, retry_at: [0; 3] },
    Pool { heaps: Vec::new(), refused: false, retry_at: [0; 3] },
    Pool { heaps: Vec::new(), refused: false, retry_at: [0; 3] },
    Pool { heaps: Vec::new(), refused: false, retry_at: [0; 3] },
]);

/// Buffers placed, buffers given back, pieces lost (a buffer that took no
/// private data), heaps released.
static COUNT: [AtomicU64; 4] = [const { AtomicU64::new(0) }; 4];

fn pools() -> std::sync::MutexGuard<'static, [Pool; 4]> {
    POOLS.lock().unwrap_or_else(|e| e.into_inner())
}

/// A piece of `len` bytes of a heap of `kind`: the heap, its number and the
/// offset. Taken from the fullest heap with a free piece that long (module
/// comment, "Heaps go back"), first fit within it; a heap is made when none
/// has room.
///
/// `POOLS` protects the table only: the heap is made with no lock held, so
/// that a creation (a driver call of up to 128 MiB) never holds up the buffers the
/// host gives back ([`put_back`]) or another take that finds room. The made
/// heap is then installed under the lock, in a free number looked for again
/// (one may have been released meanwhile), with its first piece cut from it.
/// A heap is in `POOLS` only once installed, so nothing cuts from it or
/// releases it before. Two takes short of room at once make a heap each; one
/// that empties goes by the rule for empty heaps, as any other.
#[track_caller]
fn take(device: &ID3D12Device, kind: Kind, len: u64, tile: Option<crate::hostmem::Pool>) -> Option<(ID3D12Heap, usize, u64)> {
    let policy = layout(kind);
    let high = policy.ends && tile.is_none();
    let band=band(kind,tile,len);
    let adaptive = kind == Kind::Card && adaptive_spare();
    let bytes = match band {Band::General=>policy.bytes, Band::Fixed|Band::Geometry=>16<<20};
    debug_assert!(len > 0 && len <= bytes && len.is_multiple_of(STEP));
    {
        let mut pools = pools();
        let pool = &mut pools[kind as usize];
        let fullest = pool
            .heaps
            .iter()
            .enumerate()
            .filter_map(|(i, h)| {
                let h = h.as_ref()?;
                if h.free_bytes < len || !compatible_band(h.band, band, h.empty(), h.capacity == bytes, adaptive) {
                    return None;
                }
                let (&at, &n) = if high {
                    h.free.iter().rev().find(|&(_, &n)| n >= len)?
                } else {
                    h.free.iter().find(|&(_, &n)| n >= len)?
                };
                Some((h.free_bytes, i, at, n))
            })
            .min_by_key(|&(free, ..)| free);
        if let Some((_, i, at, n)) = fullest
            && let Some(h) = pool.heaps[i].as_mut()
        {
            // Fully empty 16 MiB tile heaps have the same D3D12 description.
            // Once the spare is loaned, the new class owns it until empty.
            h.band = band;
            h.free.remove(&at);
            if n > len {
                h.free.insert(if high { at } else { at + len }, n - len);
            }
            let at = if high { at + (n - len) } else { at };
            h.free_bytes -= len;
            h.empty_since = None;
            return Some((h.heap.clone(), i, at));
        }
        if pool.refused || (adaptive && pool.retry_at[band as usize] > crate::host::now_ms()) {
            return None;
        }
    }
    let desc = D3D12_HEAP_DESC {
        SizeInBytes: bytes,
        Properties: match kind {
            Kind::Card => D3D12_HEAP_PROPERTIES { Type: D3D12_HEAP_TYPE_DEFAULT, ..Default::default() },
            Kind::Upload => D3D12_HEAP_PROPERTIES { Type: D3D12_HEAP_TYPE_UPLOAD, ..Default::default() },
            Kind::ReadBack => D3D12_HEAP_PROPERTIES { Type: D3D12_HEAP_TYPE_READBACK, ..Default::default() },
            Kind::Shared => D3D12_HEAP_PROPERTIES {
                Type: D3D12_HEAP_TYPE_CUSTOM,
                CPUPageProperty: D3D12_CPU_PAGE_PROPERTY_WRITE_BACK,
                MemoryPoolPreference: D3D12_MEMORY_POOL_L0,
                ..Default::default()
            },
        },
        Alignment: 0,
        Flags: D3D12_HEAP_FLAG_ALLOW_ONLY_BUFFERS,
    };
    let mut heap: Option<ID3D12Heap> = None;
    // SAFETY: plain creation.
    let made = unsafe { device.CreateHeap(&desc, &mut heap) };
    let Some(heap) = made.ok().and(heap) else {
        let mut pools = pools();
        let pool = &mut pools[kind as usize];
        if adaptive {
            pool.retry_at[band as usize] = crate::host::now_ms().saturating_add(250);
        } else if !pool.refused {
            pool.refused = true;
            tracing::warn!(kind = kind as usize, "no heap for placed buffers: buffers of this kind are committed from now on");
        }
        return None;
    };
    crate::made::at("heap of placed buffers", bytes);
    crate::hostmem::heap_of_pieces(kind.place(), bytes);
    crate::host::name(&heap, || "a heap of placed buffers".into());
    let mut free = BTreeMap::new();
    let at = if high { bytes - len } else { 0 };
    if bytes > len {
        free.insert(if high { 0 } else { len }, bytes - len);
    }
    let made = Heap { band, born_ms: crate::host::now_ms(), generation: crate::f2::id(), released_at: 0, capacity: bytes, heap: heap.clone(), free, free_bytes: bytes - len, empty_since: None };
    let mut pools = pools();
    let pool = &mut pools[kind as usize];
    let number = match pool.heaps.iter().position(Option::is_none) {
        Some(i) => {
            pool.heaps[i] = Some(made);
            i
        }
        None => {
            pool.heaps.push(Some(made));
            pool.heaps.len() - 1
        }
    };
    Some((heap, number, at))
}

/// Gives a placed buffer's piece back ([`put_back`]), counted.
fn give(kind: Kind, heap: usize, at: u64, len: u64) {
    put_back(kind, heap, at, len);
    COUNT[1].fetch_add(1, Ordering::Relaxed);
}

/// A piece free again: joined with the free pieces beside it. A heap it
/// leaves empty is released unless it is its kind's spare (module comment,
/// "Heaps go back").
fn put_back(kind: Kind, heap: usize, mut at: u64, mut len: u64) {
    let released = {
        let mut pools = pools();
        let pool = &mut pools[kind as usize];
        let Some(Some(h)) = pool.heaps.get_mut(heap) else { return };
        h.released_at = crate::host::finished();
        h.free_bytes += len;
        if let Some((&before, &n)) = h.free.range(..at).next_back()
            && before + n == at
        {
            h.free.remove(&before);
            at = before;
            len += n;
        }
        if let Some(&n) = h.free.get(&(at + len)) {
            h.free.remove(&(at + len));
            len += n;
        }
        h.free.insert(at, len);
        if !h.empty() {
            return;
        }
        if kind == Kind::Card {
            h.empty_since = Some(crate::host::now_ms());
        }
        let new_band = h.band;
        let other = pool.heaps.iter().enumerate().find_map(|(i, h)| {
            (i != heap).then_some(h.as_ref()).flatten().filter(|h| h.empty()).map(|h| (i, h.band))
        });
        other.and_then(|(i, spare_band)| {
            // Preserve the larger reserve when it can serve general churn.
            // An empty 16 MiB reserve can already serve either tile band.
            let general = kind == Kind::Card && adaptive_spare()
                && new_band == Band::General && spare_band != Band::General;
            pool.heaps[if general { i } else { heap }].take()
        })
    };
    // Dropped outside the lock: the host's release of the heap.
    release(kind, released);
}

fn release(kind: Kind, released: Option<Heap>) {
    if let Some(h) = released {
        crate::hostmem::heap_of_pieces_gone(kind.place(), h.capacity);
        if kind==Kind::Card && crate::f2::on(){
            crate::f2::emit("heap_exit",format_args!("id={} capacity={} age_ms={} last_return_completed={} completed={}",h.generation,h.capacity,crate::host::now_ms().saturating_sub(h.born_ms),h.released_at,crate::host::finished()));
        }
        COUNT[3].fetch_add(1, Ordering::Relaxed);
        drop(h);
    }
}

fn spare_idle(empty_since: Option<u64>, now: u64) -> bool {
    empty_since.is_some_and(|since| now.saturating_sub(since) >= SPARE_IDLE_MS)
}

/// Releases a cold, fully empty DEFAULT heap under local memory pressure.
/// The pool lock covers the age check and removal, so a racing allocation
/// either gets the heap and clears its age or searches for another one.
pub(crate) fn trim_idle_card_spare() {
    if !crate::cardmem::tight_budget() || !crate::cardmem::figures().is_some_and(|f| f.used >= f.target()) {
        return;
    }
    let now = crate::host::now_ms();
    let released = {
        let mut pools = pools();
        pools[Kind::Card as usize].heaps.iter_mut()
            .find(|h| h.as_ref().is_some_and(|h| spare_idle(h.empty_since, now)))
            .and_then(Option::take)
    };
    release(Kind::Card, released);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn only_empty_compatible_tile_spares_can_change_bands() {
        assert!(compatible_band(Band::Fixed, Band::Fixed, false, true, false));
        assert!(compatible_band(Band::Fixed, Band::Geometry, true, true, true));
        assert!(!compatible_band(Band::Fixed, Band::Geometry, false, true, true));
        assert!(!compatible_band(Band::Fixed, Band::Geometry, true, false, true));
        assert!(!compatible_band(Band::Fixed, Band::Geometry, true, true, false));
        assert!(!compatible_band(Band::General, Band::Geometry, true, true, true));
    }

    #[test]
    fn trim_requires_a_continuously_empty_spare() {
        assert!(!spare_idle(None, 20_000));
        assert!(!spare_idle(Some(1_000), 999));
        assert!(!spare_idle(Some(1_000), 1_000 + SPARE_IDLE_MS - 1));
        assert!(spare_idle(Some(1_000), 1_000 + SPARE_IDLE_MS));
        assert!(!spare_idle(Some(6_001), 6_001));
    }
}

/// The piece a placed buffer lies in, given back when the host destroys the
/// buffer: private data of the buffer, a minimal COM object (its first
/// field the table of `IUnknown`'s three methods). Its bytes are counted in
/// `pool` (`crate::hostmem`) while it is taken.
#[repr(C)]
struct Piece {
    methods: &'static Methods,
    refs: AtomicU32,
    pool: crate::hostmem::Pool,
    kind: Kind,
    heap: usize,
    at: u64,
    len: u64,
}

#[repr(C)]
struct Methods {
    query: unsafe extern "system" fn(*mut c_void, *const GUID, *mut *mut c_void) -> HRESULT,
    add_ref: unsafe extern "system" fn(*mut c_void) -> u32,
    release: unsafe extern "system" fn(*mut c_void) -> u32,
}

static METHODS: Methods = Methods { query: Piece::query, add_ref: Piece::add_ref, release: Piece::release };

/// The key of a [`Piece`] in a buffer's private data.
const KEY: GUID = GUID::from_u128(0x8f3a_2c51_6d0b_4e7a_9c14_5b2e_71d8_a6f3);

impl Piece {
    unsafe extern "system" fn query(this: *mut c_void, iid: *const GUID, out: *mut *mut c_void) -> HRESULT {
        if out.is_null() {
            return windows::Win32::Foundation::E_POINTER;
        }
        // SAFETY: the caller's pointers; `this` is a live `Piece`.
        unsafe {
            if !iid.is_null() && *iid == IUnknown::IID {
                Piece::add_ref(this);
                *out = this;
                return windows::Win32::Foundation::S_OK;
            }
            *out = std::ptr::null_mut();
        }
        windows::Win32::Foundation::E_NOINTERFACE
    }

    unsafe extern "system" fn add_ref(this: *mut c_void) -> u32 {
        // SAFETY: a live `Piece`.
        unsafe { &*this.cast::<Piece>() }.refs.fetch_add(1, Ordering::Relaxed) + 1
    }

    unsafe extern "system" fn release(this: *mut c_void) -> u32 {
        // SAFETY: a live `Piece`.
        let left = unsafe { &*this.cast::<Piece>() }.refs.fetch_sub(1, Ordering::AcqRel) - 1;
        if left == 0 {
            // SAFETY: the last reference: made by `Box::into_raw` in `buffer`.
            let piece = unsafe { Box::from_raw(this.cast::<Piece>()) };
            crate::hostmem::piece_back(piece.pool, piece.kind.place(), piece.len);
            give(piece.kind, piece.heap, piece.at, piece.len);
        }
        left
    }
}

/// A buffer of `size` bytes of `kind` for `pool`, placed in a heap of ours,
/// starting in `state` with `flags`; `None` where it is too large for one
/// or no heap can be made (the caller makes a committed one, as before).
/// Its bytes are not zeroed.
#[track_caller]
pub(crate) fn buffer(
    device: &ID3D12Device,
    kind: Kind,
    pool: crate::hostmem::Pool,
    size: u64,
    state: D3D12_RESOURCE_STATES,
    flags: D3D12_RESOURCE_FLAGS,
) -> Option<ID3D12Resource> {
    let len = size.max(1).next_multiple_of(STEP);
    if len > MOST {
        return None;
    }
    let (heap, number, at) = take(device, kind, len, None)?;
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: size.max(1),
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        SampleDesc: DXGI_SAMPLE_DESC { Count: 1, Quality: 0 },
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        Flags: flags,
        ..Default::default()
    };
    let mut made: Option<ID3D12Resource> = None;
    // SAFETY: a heap of ours and a piece of it nothing else lies in.
    let placed = unsafe { device.CreatePlacedResource(&heap, at, &desc, state, None, &mut made) };
    let Some(buffer) = placed.as_ref().ok().and(made) else {
        give(kind, number, at, len);
        static SAID: std::sync::Once = std::sync::Once::new();
        SAID.call_once(|| {
            tracing::warn!(
                error = ?placed.err(),
                size,
                kind = kind as usize,
                "a buffer could not be placed in a heap of ours: committed instead (said once)"
            );
        });
        return None;
    };
    let piece = Box::into_raw(Box::new(Piece {
        methods: &METHODS,
        refs: AtomicU32::new(1),
        pool,
        kind,
        heap: number,
        at,
        len,
    }));
    // SAFETY: a COM object of ours, its first field its method table; the
    // `IUnknown` made here owns the reference it was made with.
    let unknown = unsafe { IUnknown::from_raw(piece.cast()) };
    // SAFETY: a plain call on a live buffer; the host takes a reference of
    // its own, and releases it when it destroys the buffer.
    if unsafe { buffer.SetPrivateDataInterface(&KEY, &unknown) }.is_err() {
        // The piece is given back when `unknown` goes, right here: keep it
        // out of the heap instead, so that nothing else is placed in it
        // while this buffer lives.
        std::mem::forget(unknown);
        COUNT[2].fetch_add(1, Ordering::Relaxed);
    }
    // Counted while taken; a lost piece stays counted, as it stays taken.
    crate::hostmem::piece(pool, kind.place(), len);
    COUNT[0].fetch_add(1, Ordering::Relaxed);
    Some(buffer)
}

/// A piece of a heap of ours with no buffer placed in it: memory that tiles of a reserved
/// resource are mapped to (`crate::sparse`). Counted in its pool (`crate::hostmem`) while it is
/// held, and given back when it is dropped: its holder drops it only once no tile is mapped to
/// it and no submission that may use it is running, so a piece is never another buffer's while
/// the card may reach it through a mapping.
/// A piece that was one buffer's is another's only in a later submission: D3D12 needs no
/// aliasing barrier there ("the synchronization definition of ExecuteCommandLists is equivalent
/// to an aliasing barrier", `CreatePlacedResource`), and a buffer needs no initialization.
pub(crate) struct Tiles {
    heap: ID3D12Heap,
    number: usize,
    at: u64,
    len: u64,
    kind: Kind,
    pool: crate::hostmem::Pool,
}

// SAFETY: D3D12 heaps are free-threaded.
unsafe impl Send for Tiles {}
// SAFETY: as above.
unsafe impl Sync for Tiles {}

impl Tiles {
    pub(crate) fn number(&self)->usize{self.number}
    /// The heap it lies in.
    pub(crate) fn heap(&self) -> &ID3D12Heap {
        &self.heap
    }

    /// Its offset in the heap, in bytes (on 64 KiB, a tile's size).
    pub(crate) fn at(&self) -> u64 {
        self.at
    }
}

impl Drop for Tiles {
    fn drop(&mut self) {
        crate::hostmem::piece_back(self.pool, self.kind.place(), self.len);
        put_back(self.kind, self.number, self.at, self.len);
    }
}

/// A piece of `len` bytes (whole 64 KiB tiles, at most the largest piece a buffer is cut from)
/// of a heap of `kind` for `pool`, with no buffer in it; `None` where it is larger or no heap
/// has room and none can be made.
pub(crate) fn tiles(device: &ID3D12Device, kind: Kind, pool: crate::hostmem::Pool, len: u64) -> Option<Tiles> {
    if len == 0 || !len.is_multiple_of(STEP) || len > MOST {
        return None;
    }
    let (heap, number, at) = take(device, kind, len, Some(pool))?;
    crate::hostmem::piece(pool, kind.place(), len);
    Some(Tiles { heap, number, at, len, kind, pool })
}

/// For the line of `crate::made`: buffers placed and given back since the
/// start, pieces lost, heaps held, heaps released since the start.
pub(crate) fn counts() -> [u64; 5] {
    let heaps = pools().iter().map(|p| p.heaps.iter().flatten().count() as u64).sum();
    [
        COUNT[0].load(Ordering::Relaxed),
        COUNT[1].load(Ordering::Relaxed),
        COUNT[2].load(Ordering::Relaxed),
        heaps,
        COUNT[3].load(Ordering::Relaxed),
    ]
}

#[cfg(test)]
pub(crate) mod replay;

/// Empty globals between standalone GPU replay arms using distinct devices.
#[cfg(test)]
pub(crate) fn clear_replay_spare() {
    let spare = {
        let mut pools = pools();
        let pool = &mut pools[Kind::Card as usize];
        assert!(pool.heaps.iter().flatten().all(Heap::empty));
        pool.heaps.iter_mut().find_map(Option::take)
    };
    release(Kind::Card, spare);
}

/// Backing, free bytes and largest contiguous hole, including the single spare.
pub(crate) fn card_pieces() -> (u64,u64,u64) {
    let mut result=(0,0,0);
    for h in pools()[Kind::Card as usize].heaps.iter().flatten(){
        result.0+=h.capacity;
        result.1+=h.free_bytes;
        result.2=result.2.max(h.free.values().copied().max().unwrap_or(0));
    }
    result
}

pub(crate) fn trace_heaps() {
    let now=crate::host::now_ms();
    let snapshots:Vec<_>=pools()[Kind::Card as usize].heaps.iter().flatten().map(|h|{
        (h.band,h.generation,h.capacity,h.capacity-h.free_bytes,h.free.values().max().copied().unwrap_or(0),h.empty(),now.saturating_sub(h.born_ms),h.empty_since.map(|e|now.saturating_sub(e)),h.released_at)
    }).collect();
    for (band,id,capacity,occupied,largest,empty,age,idle,finished) in snapshots {
        crate::f2::emit("default", format_args!("id={id} band={band:?} capacity={capacity} occupied={occupied} largest={largest} empty={empty} age_ms={age} idle_ms={idle:?} last_return_completed={finished}"));
    }
}

#[cfg(test)]
#[test]
fn only_bounded_rt_and_geometry_are_segregated(){
    for k in [Kind::Upload,Kind::Shared,Kind::ReadBack]{
        assert_eq!(band(k,Some(crate::hostmem::Pool::RayTracing),STEP),Band::General);
    }
    assert_eq!(band(Kind::Card,None,STEP),Band::General);
    assert_eq!(band(Kind::Card,Some(crate::hostmem::Pool::RayTracing),5<<20),Band::General);
    assert_eq!(band(Kind::Card,Some(crate::hostmem::Pool::Geometry),17<<20),Band::General);
}

/// A relocation is never allowed to allocate another heap or touch RT.
pub(crate) fn geometry_heaps()->Vec<(usize,u64,u64)>{
    pools()[Kind::Card as usize].heaps.iter().enumerate().filter_map(|(i,h)|{
        let h=h.as_ref()?;
        (h.band==Band::Geometry).then_some((i,h.free_bytes,h.capacity))
    }).collect()
}

pub(crate) fn fuller_geometry(source:&Tiles)->Option<Tiles>{
    let len=source.len;
    let pool=source.pool;
    if source.kind!=Kind::Card || pool!=crate::hostmem::Pool::Geometry {return None}
    let (heap,number,at)={
        let mut ps=pools();
        let p=&mut ps[Kind::Card as usize];
        let old=p.heaps.get(source.number)?.as_ref()?;
        if old.band!=Band::Geometry || old.free_bytes<old.capacity/4 {return None}
        let (_,number,at,size)=p.heaps.iter().enumerate().filter_map(|(i,h)|{
            let h=h.as_ref()?;
            if i==source.number || h.band!=Band::Geometry || h.free_bytes>=old.free_bytes{return None}
            let (&at,&n)=h.free.iter().find(|&(_, &n)|n>=len)?;
            Some((h.free_bytes,i,at,n))
        }).min()?;
        let h=p.heaps[number].as_mut()?;
        h.free.remove(&at);
        if size>len{h.free.insert(at+len,size-len);}
        h.free_bytes-=len;
        h.empty_since=None;
        (h.heap.clone(),number,at)
    };
    crate::hostmem::piece(pool,Kind::Card.place(),len);
    Some(Tiles{heap,number,at,len,pool,kind:Kind::Card})
}
