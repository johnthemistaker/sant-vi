from pathlib import Path
g=Path('crates/larp-gpu/src')
def rep(t,a,b):
 assert t.count(a)==1,a
 return t.replace(a,b)
p=g/'dlssfg.rs'
s=p.read_text(encoding='utf8')
s=rep(s,'/// If all six are held by lists or presents, this frame skips generation.','/// When every slot is held by a list or present, this frame skips generation.')
a=s.index('/// Reuses idle copies of the same shape')
s=s[:a]+'''/// Keep at least four pairs for the pipeline. Only the pool can issue a
/// new reference to an idle pair, and its mutex is held during removal.
fn take_cold_pair<T>(pool: &mut Vec<Arc<T>>) -> Option<Arc<T>> {
    if pool.len() <= 4 { return None; }
    let index = pool.iter().rposition(|pair| Arc::strong_count(pair) == 1)?;
    Some(pool.swap_remove(index))
}

/// Called at most once a second under VRAM pressure. Do not compete with
/// recording, wait for a fence, change the generation multiplier or drop a draw.
pub(crate) fn trim_idle_inputs() {
    let retired = COPIES.try_lock().ok().and_then(|mut pool| take_cold_pair(&mut pool));
    drop(retired);
}

'''+s[a:]
s=rep(s,'    fn input_copy_pool_uses_only_idle_slots() {','''    fn trimming_never_takes_flight_references_or_the_four_warm_pairs() {
        let mut pool: Vec<_> = (0..COPY_SLOTS).map(Arc::new).collect();
        let mut held = pool.clone();
        assert!(super::take_cold_pair(&mut pool).is_none());
        held.truncate(3);
        while let Some(pair) = super::take_cold_pair(&mut pool) {
            assert!(*pair >= 3);
            assert_eq!(Arc::strong_count(&pair), 1);
        }
        assert_eq!(pool.len(), 4);
        for active in held {
            assert!(pool.iter().any(|item| Arc::ptr_eq(item, &active)));
        }
        assert!(super::take_cold_pair(&mut pool).is_none());
    }

    #[test]
    fn input_copy_pool_uses_only_idle_slots() {''')
p.write_bytes(s.encode())
p=g/'heaps.rs'
s=p.read_text(encoding='utf8')
s=rep(s,'    let now = crate::host::now_ms();\n    for kind in [Kind::Card,','    crate::dlssfg::trim_idle_inputs();\n    let now = crate::host::now_ms();\n    for kind in [Kind::Card,')
a=s.index('    #[test]\n    fn transient_memory_pressure')
s=s[:a]+'''    #[test]
    fn mirror_growth_and_reaper_have_independent_memory_limits() {
        assert!(!Kind::Mirror.on_card());
        assert_eq!(heap_size_of(Kind::Mirror), 16 * MIRROR_MAX);
        assert!(room_for_mirror(Some(HOST_MARGIN), Some(HOST_MARGIN), false));
        for low in [None, Some(0), Some(HOST_MARGIN - 1)] {
            assert!(!room_for_mirror(low, Some(u64::MAX), false));
            assert!(!room_for_mirror(Some(u64::MAX), low, false));
        }
        assert!(!room_for_mirror(Some(u64::MAX), Some(u64::MAX), true));
        for kind in [Kind::Upload, Kind::ReadBack, Kind::Shared] {
            assert!(asynchronous(kind, false));
            assert!(!asynchronous(kind, true));
        }
        for kind in [Kind::Card, Kind::GeometryTiles, Kind::CardTilesFixed, Kind::Mirror] {
            assert!(!asynchronous(kind, false));
        }
    }

    #[test]
    #[ignore = "standalone WARP allocation and reuse test; run in a separate process"]
    fn wave1c_mirror_warp() {
        use windows::Win32::Graphics::Direct3D::D3D_FEATURE_LEVEL_11_0;
        use windows::Win32::Graphics::Dxgi::{CreateDXGIFactory1, IDXGIAdapter, IDXGIFactory4};
        let mut device: Option<ID3D12Device> = None;
        // SAFETY: request the software adapter only, output lives through the call.
        unsafe {
            let adapter = CreateDXGIFactory1::<IDXGIFactory4>().unwrap().EnumWarpAdapter::<IDXGIAdapter>().unwrap();
            D3D12CreateDevice(&adapter, D3D_FEATURE_LEVEL_11_0, &mut device).unwrap();
        }
        let device = device.unwrap();
        assert!(mirror(&device, 0).is_none());
        assert!(mirror(&device, STEP + 1).is_none());
        assert!(mirror(&device, MIRROR_MAX + STEP).is_none());
        let free = || pools()[Kind::Mirror as usize].heaps[0].as_ref().unwrap().free_bytes;
        let mut held = Vec::new();
        for _ in 0..MIRROR_HEAP / MIRROR_MAX {
            let (resource, ptr) = mirror(&device, MIRROR_MAX).unwrap();
            // SAFETY: the whole 1 MiB mapped buffer is ours.
            unsafe { ptr.write_bytes(0xa5, MIRROR_MAX as usize) };
            held.push(resource);
        }
        assert_eq!(free(), 0);
        let last = held[0].clone();
        drop(held.remove(0));
        assert!(mirror(&device, STEP).is_none());
        drop(last);
        assert_eq!(free(), MIRROR_MAX);
        let (again, ptr) = mirror(&device, MIRROR_MAX).unwrap();
        // SAFETY: the only free range has just been reused and is fully mapped.
        assert!(unsafe { std::slice::from_raw_parts(ptr, MIRROR_MAX as usize) }.iter().all(|&v| v == 0));
        drop(again);
        drop(held);
        assert_eq!(free(), MIRROR_HEAP);
        let begin = std::time::Instant::now();
        for i in 1..=2048 {
            let bytes = (i % 16 + 1) * STEP;
            let (buffer, ptr) = mirror(&device, bytes).unwrap();
            // SAFETY: the first and last bytes lie in the new mapped range.
            unsafe {
                assert_eq!(*ptr, 0);
                assert_eq!(*ptr.add(bytes as usize - 1), 0);
                *ptr = 0xa5;
                *ptr.add(bytes as usize - 1) = 0x5a;
            }
            drop(buffer);
        }
        let elapsed = begin.elapsed();
        let removed = {
            let mut pools = pools();
            let heaps = &mut pools[Kind::Mirror as usize].heaps;
            assert_eq!(heaps.len(), 1);
            let h = heaps[0].take().unwrap();
            assert!(h.empty());
            assert_eq!(h.free, BTreeMap::from([(0, MIRROR_HEAP)]));
            h
        };
        release_now(Kind::Mirror, removed);
        eprintln!("WARP 2048 reuses in {elapsed:?}, one 16 MiB heap, all ranges returned");
    }

'''+s[a:]
p.write_bytes(s.encode())
