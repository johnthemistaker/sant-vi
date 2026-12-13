from pathlib import Path
f=Path("src/crates/larp-gpu/src/heaps.rs")
s=f.read_text().replace('struct Heap {','''// One common spare and one COMMON/DEFAULT allocator. Tiles advance from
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

struct Heap {
    capacity: u64,''').replace('self.free_bytes == HEAP','self.free_bytes == self.capacity')
s=s.replace('fn take(device: &ID3D12Device, kind: Kind, len: u64)','fn take(device: &ID3D12Device, kind: Kind, len: u64, tile: bool)')
a=s.index('    {',s.index('fn take('))
s=s[:a]+'''    let policy = layout(kind);
    let high = policy.ends && !tile;
    let bytes = policy.bytes;
    debug_assert!(len > 0 && len <= bytes && len.is_multiple_of(STEP));
'''+s[a:]
s=s.replace('let (&at, &n) = h.free.iter().find(|&(_, &n)| n >= len)?;', '''if h.free_bytes < len { return None; }
                let (&at, &n) = if high {
                    h.free.iter().rev().find(|&(_, &n)| n >= len)?
                } else {
                    h.free.iter().find(|&(_, &n)| n >= len)?
                };''')
s=s.replace('''            if n > len {
                h.free.insert(at + len, n - len);
            }''','''            if n > len {
                h.free.insert(if high { at } else { at + len }, n - len);
            }
            let at = if high { at + (n - len) } else { at };''')
s=s.replace('SizeInBytes: HEAP,','SizeInBytes: bytes,').replace('at("heap of placed buffers", HEAP);','at("heap of placed buffers", bytes);').replace('heap_of_pieces(kind.place(), HEAP);','heap_of_pieces(kind.place(), bytes);').replace('heap_of_pieces_gone(kind.place(), HEAP);','heap_of_pieces_gone(kind.place(), h.capacity);')
s=s.replace('''    if HEAP > len {
        free.insert(len, HEAP - len);
    }
    let made = Heap { heap: heap.clone(), free, free_bytes: HEAP - len, empty_since: None };''','''    let at = if high { bytes - len } else { 0 };
    if bytes > len {
        free.insert(if high { 0 } else { len }, bytes - len);
    }
    let made = Heap { capacity: bytes, heap: heap.clone(), free, free_bytes: bytes - len, empty_since: None };''')
s=s.replace('Some((heap, number, 0))','Some((heap, number, at))')
s=s.replace('take(device, kind, len)?','take(device, kind, len, false)?',1).replace('take(device, kind, len)?','take(device, kind, len, true)?')
s=s.replace('a driver call of 128 MiB','a driver call of up to 128 MiB')
assert 'HEAP - len' not in s
f.write_bytes(s.encode())

