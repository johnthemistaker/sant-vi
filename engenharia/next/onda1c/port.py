from pathlib import Path
g=Path('crates/larp-gpu/src')
def read(name):return (g/name).read_text(encoding='utf8')
def save(name,t):(g/name).write_bytes(t.encode('utf8'))
def rep(s,old,new):
 assert s.count(old)==1,old
 return s.replace(old,new)
p='heaps.rs'
s=read(p)
s=rep(s,'    GeometryTiles = 5,','''    GeometryTiles = 5,
    /// CPU-visible mirrors only. Never mixed with title-owned or tiled memory.
    Mirror = 6,''')
s=rep(s,'const KINDS: usize = 6;', '''const KINDS: usize = 7;
// One host-only heap. No reservation until the first eligible request.
const MIRROR_HEAP: u64 = 16 << 20;
const MIRROR_MAX: u64 = 1 << 20;
const HOST_MARGIN: u64 = 2 << 30;

fn room_for_mirror(ram: Option<u64>, commit: Option<u64>, pressure: bool) -> bool {
    !pressure && ram.is_some_and(|n| n >= HOST_MARGIN) && commit.is_some_and(|n| n >= HOST_MARGIN)
}''')
s=rep(s,'        Kind::GeometryTiles => GEOMETRY_HEAP,','''        Kind::GeometryTiles => GEOMETRY_HEAP,
        Kind::Mirror => MIRROR_HEAP,''')
s=rep(s,'    if !crate::perf_flags::upload_heap_retain() && !crate::perf_flags::heap_grow_one() {\n        return;\n    }\n','')
s=rep(s,'    PRESSURE.store(pressure, Ordering::Relaxed);','''    let pressure = pressure || !room_for_mirror(
        crate::host::available_physical_ram(), crate::host::available_commit_headroom(), false,
    );
    PRESSURE.store(pressure, Ordering::Relaxed);
    // No mapped data or in-flight list may still refer to an empty mirror.
    let now = crate::host::now_ms();
    let spare = {
        let mut all = pools();
        all[Kind::Mirror as usize].heaps.iter_mut().find(|s| {
            s.as_ref().is_some_and(|h| h.empty() && (pressure || spare_idle(h.empty_since, now)))
        }).and_then(Option::take)
    };
    release(Kind::Mirror, spare);''')
s=rep(s,'    let now = crate::host::now_ms();\n    let mut retired = Vec::new();','    let mut retired = Vec::new();')
a=s.index('    if !retired.is_empty() {\n        retire_uploads')
b=s.index('/// A piece of `len` bytes of a heap',a)
s=s[:a]+'''    for heap in retired {
        release(Kind::Upload, Some(heap));
    }
}

/// Only hand an empty PC heap to a waiting worker. No queued batches.
/// Under pressure or with an occupied worker, release on the caller.
fn offload(kind: Kind, heap: Heap) -> Result<(), Heap> {
    use std::sync::{OnceLock, mpsc};
    static REAPER: OnceLock<Option<mpsc::SyncSender<(Kind, Heap)>>> = OnceLock::new();
    let worker = REAPER.get_or_init(|| {
        let (tx, rx) = mpsc::sync_channel(0);
        std::thread::Builder::new().name("sant-pc-heap-release".into()).spawn(move || {
            use windows::Win32::System::Threading::{
                GetCurrentThread, SetThreadPriority, THREAD_PRIORITY_BELOW_NORMAL,
            };
            // SAFETY: adjusts only the new worker's priority.
            unsafe { let _ = SetThreadPriority(GetCurrentThread(), THREAD_PRIORITY_BELOW_NORMAL); }
            for (kind, heap) in rx {
                release_now(kind, heap);
            }
        }).ok().map(|_| tx)
    });
    let Some(tx) = worker else { return Err(heap) };
    tx.try_send((kind, heap)).map_err(|e| match e {
        mpsc::TrySendError::Full((_, heap)) | mpsc::TrySendError::Disconnected((_, heap)) => heap,
    })
}

fn asynchronous(kind: Kind, pressure: bool) -> bool {
    !pressure && matches!(kind, Kind::Upload | Kind::ReadBack | Kind::Shared)
}

'''+s[b:]
s=rep(s,'    let one = crate::perf_flags::heap_grow_one();','    let one = kind == Kind::Mirror || crate::perf_flags::heap_grow_one();')
a=s.index('        let fullest = pool\n')
b=s.index('        if let Some((_, i, at, n))',a)
s=s[:a]+'''        // The first heap wins equal occupancy, as in min_by_key.
        // Skip fragmented maps that cannot improve the result.
        let mut fullest = None;
        let mut best = u64::MAX;
        for (i, slot) in pool.heaps.iter().enumerate() {
            let Some(h) = slot else { continue };
            if h.free_bytes < len || h.free_bytes >= best {
                continue;
            }
            if let Some((&at, &n)) = h.free.iter().find(|&(_, &n)| n >= len) {
                best = h.free_bytes;
                fullest = Some((best, i, at, n));
                if best == len {
                    break;
                }
            }
        }
'''+s[b:]
s=rep(s,'        if pool.growth != Growth::Ready && !pool.growth.allowed(crate::host::now_ms()) {','''        if kind == Kind::Mirror && pool.heaps.iter().any(Option::is_some) {
            return None;
        }
        if pool.growth != Growth::Ready && !pool.growth.allowed(crate::host::now_ms()) {''')
s=rep(s,'    let made = grow(device, kind, len)?;', '''    if kind == Kind::Mirror && !room_for_mirror(
        crate::host::available_physical_ram(), crate::host::available_commit_headroom(),
        PRESSURE.load(Ordering::Relaxed),
    ) {
        return None;
    }
    let made = grow(device, kind, len)?;''')
s=rep(s,'            Kind::Shared => D3D12_HEAP_PROPERTIES {','            Kind::Shared | Kind::Mirror => D3D12_HEAP_PROPERTIES {')
s=rep(s,'        if kind.on_card() || retain {','        if kind.on_card() || retain || kind == Kind::Mirror {')
s=rep(s,'        if retain && pool.heaps.iter()', '        if retain && !PRESSURE.load(Ordering::Relaxed) && pool.heaps.iter()')
s=rep(s,'''    if let Some(h) = released {
        crate::hostmem::heap_of_pieces_gone(kind.place(), h.size);
        COUNT[3].fetch_add(1, Ordering::Relaxed);
        drop(h);
    }''','''    let Some(h) = released else { return };
    if asynchronous(kind, PRESSURE.load(Ordering::Relaxed)) {
        if let Err(h) = offload(kind, h) {
            release_now(kind, h);
        }
    } else {
        release_now(kind, h);
    }
}

fn release_now(kind: Kind, h: Heap) {
    let size = h.size;
    drop(h);
    crate::hostmem::heap_of_pieces_gone(kind.place(), size);
    COUNT[3].fetch_add(1, Ordering::Relaxed);''')
s=rep(s,'assert_eq!(Kind::GeometryTiles as usize, KINDS - 1);','assert_eq!(Kind::Mirror as usize, KINDS - 1);')
s=rep(s,'''            crate::hostmem::piece_back(piece.pool, piece.kind.place(), piece.len);
            give(piece.kind, piece.heap, piece.at, piece.len);''','''            // The last COM reference and all previously submitted GPU
            // work must both be gone before a mapped range is zeroed.
            if piece.kind == Kind::Mirror && crate::host::started() > crate::host::finished() {
                crate::host::retire(piece);
            }''')
s=rep(s,'/// A buffer of `size` bytes of `kind` for `pool`, placed in a heap of ours,','''impl Drop for Piece {
    fn drop(&mut self) {
        crate::hostmem::piece_back(self.pool, self.kind.place(), self.len);
        give(self.kind, self.heap, self.at, self.len);
    }
}

/// Mandy-style small mapped copies. The full aligned range, including
/// any padding read by views, must look like a new zeroed allocation.
pub(crate) fn mirror(device: &ID3D12Device, size: u64) -> Option<(ID3D12Resource, *mut u8)> {
    if size == 0 || size > MIRROR_MAX || !size.is_multiple_of(STEP) {
        return None;
    }
    let resource = buffer(device, Kind::Mirror, crate::hostmem::Pool::Copies, size,
        D3D12_RESOURCE_STATE_COMMON, D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS)?;
    let mut ptr = std::ptr::null_mut();
    // SAFETY: exclusive piece, not yet published. Map covers the whole buffer.
    unsafe {
        resource.Map(0, None, Some(&mut ptr)).ok()?;
        if ptr.is_null() { return None; }
        ptr.cast::<u8>().write_bytes(0, size as usize);
    }
    Some((resource, ptr.cast()))
}

/// A buffer of `size` bytes of `kind` for `pool`, placed in a heap of ours,''')
s=rep(s,'    if len > MOST {','    if len > MOST || (kind == Kind::Mirror && len > MIRROR_MAX) {')
save(p,s)
p='shadow.rs';t=read(p)
t=rep(t,'    let Some((buffer, data)) = host.shared_buffer(crate::hostmem::Pool::Copies, size) else {','''    let Some((buffer, data)) = crate::heaps::mirror(&host.device, size)
        .or_else(|| host.shared_buffer(crate::hostmem::Pool::Copies, size)) else {''')
save(p,t)
