use super::*;
use crate::host::transition;
use crate::hostmem::Pool::RayTracing;
use crate::rt::gpu_test::{Device, resource};
use std::time::Instant;
const MB: u64 = 1 << 20;
fn stats() -> (u64, u64, u64, u64) {
    let pools = pools();
    let p = &pools[Kind::Card as usize];
    assert!(!p.refused);
    let (mut cap, mut live, mut spare, mut biggest) = (0, 0, 0, 0);
    for h in p.heaps.iter().flatten() {
        let mut last = None;
        let mut free = 0;
        for (&at, &len) in &h.free {
            assert!(last.is_none_or(|end| end < at));
            assert_eq!((at % STEP, len % STEP), (0, 0));
            assert!(len > 0 && at + len <= h.capacity);
            last = Some(at + len);
            free += len;
            biggest = biggest.max(len);
        }
        assert_eq!(h.free_bytes, free);
        cap += h.capacity;
        live += h.capacity - free;
        if h.empty() {
            spare += h.capacity;
            assert!(h.empty_since.is_some())
        }
    }
    assert!(spare <= layout(Kind::Card).bytes);
    (cap, live, spare, biggest)
}
fn row(dev: &Device, case: &str, phase: &str, k: u32, live: u64, start: Instant) {
    let us = start.elapsed().as_secs_f64() * 1e6;
    if crate::f2::on(){trace_heaps();}
    let (cap, taken, spare, longest) = stats();
    assert_eq!(taken, live);
    let [local, shared] = dev.mem();
    println!(
        "HEAPROW {case} {phase} {k} {cap} {live} {spare} {longest} {local} {shared} {us:.3} {}",
        counts()[4]
    );
}
fn placed(dev: &Device, n: u64) -> ID3D12Resource {
    buffer(
        &dev.d,
        Kind::Card,
        RayTracing,
        n,
        D3D12_RESOURCE_STATE_COPY_DEST,
        D3D12_RESOURCE_FLAG_NONE,
    )
    .expect("placed buffer")
}
pub(crate) fn tile_map(dev: &Device, r: &ID3D12Resource, offset: u32, tile: &Tiles, on: bool) {
    let coord = [D3D12_TILED_RESOURCE_COORDINATE {
        X: offset,
        ..Default::default()
    }];
    let counts = [(tile.len / STEP) as u32];
    let region = [D3D12_TILE_REGION_SIZE {
        NumTiles: counts[0],
        ..Default::default()
    }];
    let flags = [if on {
        D3D12_TILE_RANGE_FLAG_NONE
    } else {
        D3D12_TILE_RANGE_FLAG_NULL
    }];
    let offsets = [if on { (tile.at() / STEP) as u32 } else { 0 }];
    unsafe {
        dev.q.UpdateTileMappings(
            r,
            1,
            Some(coord.as_ptr()),
            Some(region.as_ptr()),
            on.then_some(tile.heap()),
            1,
            Some(flags.as_ptr()),
            Some(offsets.as_ptr()),
            Some(counts.as_ptr()),
            D3D12_TILE_MAPPING_FLAG_NONE,
        );
    }
}
fn sequence(dev: &mut Device, case: &str, pattern: &[(u64, u64)], second: &[u64], iterations: u32) {
    let tile_bytes: u64 = pattern.iter().map(|p| p.1).sum();
    let mut reserved = None;
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: tile_bytes,
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        ..Default::default()
    };
    unsafe {
        dev.d
            .CreateReservedResource(&desc, D3D12_RESOURCE_STATE_COPY_DEST, None, &mut reserved)
            .unwrap()
    };
    let reserved: ID3D12Resource = reserved.unwrap();
    let bytes = pattern.len() as u64 * 8;
    let up = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_UPLOAD,
        D3D12_RESOURCE_STATE_GENERIC_READ,
    );
    let read = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let mut leases = vec![];
    let mut buffers = vec![];
    let init = Instant::now();
    let mut off = 0;
    for &(temp, n) in pattern {
        let buf = placed(dev, temp);
        let t = tiles(&dev.d, Kind::Card, RayTracing, n).unwrap();
        tile_map(dev, &reserved, (off / STEP) as u32, &t, true);
        leases.push(t);
        buffers.push(buf);
        off += n;
    }
    let live = tile_bytes + pattern.iter().map(|p| p.0).sum::<u64>();
    row(dev, case, "mapped", 0, live, init);
    let words: Vec<u32> = (0..pattern.len() as u32 * 2)
        .map(|i| 0x12340000 + i)
        .collect();
    unsafe {
        let mut ptr = std::ptr::null_mut();
        up.Map(0, None, Some(&mut ptr)).unwrap();
        std::ptr::copy_nonoverlapping(words.as_ptr(), ptr.cast(), words.len());
        up.Unmap(0, None);
        off = 0;
        for (i, b) in buffers.iter().enumerate() {
            dev.list
                .CopyBufferRegion(&reserved, off, &up, i as u64 * 8, 4);
            dev.list.CopyBufferRegion(b, 0, &up, i as u64 * 8 + 4, 4);
            off += pattern[i].1;
        }
        for b in buffers.iter().chain(std::iter::once(&reserved)) {
            dev.list.ResourceBarrier(&[transition(
                b,
                D3D12_RESOURCE_STATE_COPY_DEST,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
            )]);
        }
        off = 0;
        for (i, b) in buffers.iter().enumerate() {
            dev.list
                .CopyBufferRegion(&read, i as u64 * 8, &reserved, off, 4);
            dev.list.CopyBufferRegion(&read, i as u64 * 8 + 4, b, 0, 4);
            off += pattern[i].1;
        }
    }
    let in_flight = buffers.clone();
    drop(buffers);
    assert_eq!(stats().1, live);
    dev.run(0);
    unsafe {
        let mut ptr = std::ptr::null_mut();
        read.Map(0, None, Some(&mut ptr)).unwrap();
        assert_eq!(
            std::slice::from_raw_parts(ptr.cast::<u32>(), words.len()),
            words
        );
        read.Unmap(0, Some(&D3D12_RANGE::default()));
    }
    drop(in_flight);
    row(dev, case, "retired", 0, tile_bytes, Instant::now());
    let mut peak = 0;
    for k in 1..=iterations {
        let start = Instant::now();
        let tmp: Vec<_> = second.iter().map(|&n| placed(dev, n)).collect();
        row(
            dev,
            case,
            "reuse",
            k,
            tile_bytes + second.iter().sum::<u64>(),
            start,
        );
        let cap = stats().0;
        if k > 1 {
            assert_eq!(cap, peak);
        }
        peak = cap;
        // Overwrite newly taken pieces. A wrong free-list merge would overwrite a live mapping.
        unsafe {
            for b in &tmp {
                dev.list.CopyBufferRegion(b, 0, &up, 4, 4);
            }
            let mut at = 0;
            for (i, t) in leases.iter().enumerate() {
                dev.list
                    .CopyBufferRegion(&read, i as u64 * 8, &reserved, at, 4);
                at += t.len;
            }
        }
        dev.run(0);
        unsafe {
            let mut ptr = std::ptr::null_mut();
            read.Map(0, None, Some(&mut ptr)).unwrap();
            assert_eq!(
                std::slice::from_raw_parts(ptr.cast::<u32>(), words.len()),
                words
            );
            read.Unmap(0, Some(&D3D12_RANGE::default()));
        }
        drop(tmp);
        row(dev, case, "idle", k, tile_bytes, Instant::now());
    }
    off = 0;
    for t in &leases {
        tile_map(dev, &reserved, (off / STEP) as u32, t, false);
        off += t.len;
    }
    assert_eq!(stats().1, tile_bytes);
    dev.run(0);
    drop(leases);
    row(dev, case, "drained", 0, 0, Instant::now());
    let spare = {
        let mut p = pools();
        p[0].heaps.iter_mut().find_map(Option::take)
    };
    assert!(spare.as_ref().is_some_and(Heap::empty));
    release(Kind::Card, spare);
    assert_eq!(stats().0, 0);
}
#[test]
#[ignore = "private D3D12 allocator replay"]
fn d3d_heaps() {
    let mut dev = Device::new();
    println!("HEAPMODE {:?}", std::env::var("LARP_CARD_HEAPS"));
    assert!(tiles(&dev.d, Kind::Card, RayTracing, STEP - 1).is_none());
    assert!(tiles(&dev.d, Kind::Card, RayTracing, MOST + STEP).is_none());
    let cases = [
        ("pins", vec![(31 * MB, MB); 16], vec![32 * MB; 8]),
        ("dense", vec![(4 * MB, 4 * MB); 64], vec![4 * MB; 64]),
        ("small", vec![(STEP, STEP); 256], vec![STEP; 256]),
        (
            "mixed",
            (0..40)
                .map(|i| {
                    (
                        [(3 * MB), 7 * MB, 11 * MB, 17 * MB, MB][i % 5],
                        [STEP, MB, 4 * MB][i % 3],
                    )
                })
                .collect(),
            (0..24).map(|i| [16 * MB, 9 * MB, 13 * MB][i % 3]).collect(),
        ),
        ("tiles", vec![(STEP, 4 * MB); 112], vec![20 * MB; 4]),
    ];
    for (label, p, q) in cases {
        sequence(&mut dev, label, &p, &q, 6);
    }
    assert_eq!(counts()[0], counts()[1]);
    assert_eq!(counts()[2], 0);
    // Concurrent fresh blocks and slot reuse, all ownership dropped after each scoped run.
    for _ in 0..4 {
        let d = &dev.d;
        std::thread::scope(|s| {
            for _ in 0..6 {
                s.spawn(move || {
                    for _ in 0..10 {
                        let v: Vec<_> = (0..5)
                            .map(|_| tiles(d, Kind::Card, RayTracing, MB).unwrap())
                            .collect();
                        drop(v);
                    }
                });
            }
        });
        assert_eq!(stats().1, 0);
    }
}

#[test]
#[ignore = "standalone D3D12 comparison of RT/geometry spare recreation"]
fn d3d_tile_spare_ab() {
    use crate::hostmem::Pool::Geometry;
    assert_eq!(band(Kind::Card, Some(Geometry), MB), Band::Geometry, "use LARP_TILE_HEAPS=split");
    let mut dev = Device::new();
    let mut reserved: Option<ID3D12Resource> = None;
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: MB,
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        SampleDesc: DXGI_SAMPLE_DESC { Count: 1, Quality: 0 },
        ..Default::default()
    };
    unsafe {
        dev.d.CreateReservedResource(&desc, D3D12_RESOURCE_STATE_COMMON, None, &mut reserved).unwrap();
    }
    let reserved = reserved.unwrap();
    let up = resource(&dev.d, MB, D3D12_HEAP_TYPE_UPLOAD, D3D12_RESOURCE_STATE_GENERIC_READ);
    let read = resource(&dev.d, MB, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
    let mut generations = std::collections::BTreeSet::new();
    let mut ptr = std::ptr::null_mut();
    for cycle in 0..12 {
        let tick = Instant::now();
        let pool = if cycle % 2 == 0 { RayTracing } else { Geometry };
        let piece = tiles(&dev.d, Kind::Card, pool, MB).unwrap();
        let generation = pools()[0].heaps[piece.number()].as_ref().unwrap().generation;
        generations.insert(generation);
        let take_us = tick.elapsed().as_micros();
        let value = 0x39u8 + cycle;
        tile_map(&dev, &reserved, 0, &piece, true);
        unsafe {
            up.Map(0, None, Some(&mut ptr)).unwrap();
            std::ptr::write_bytes(ptr.cast::<u8>(), value, MB as usize);
            up.Unmap(0, None);
            dev.list.CopyBufferRegion(&reserved, 0, &up, 0, MB);
        }
        dev.run(0);
        unsafe { dev.list.CopyBufferRegion(&read, 0, &reserved, 0, MB) };
        dev.run(0);
        unsafe {
            read.Map(0, None, Some(&mut ptr)).unwrap();
            let bytes = std::slice::from_raw_parts(ptr.cast::<u8>(), MB as usize);
            assert!(bytes.iter().all(|&b| b == value));
            read.Unmap(0, Some(&D3D12_RANGE::default()));
        }
        tile_map(&dev, &reserved, 0, &piece, false);
        dev.run(0);
        drop(piece);
        let [local, shared] = dev.mem();
        println!("TILE_SPARE adaptive={} cycle={cycle} generation={generation} take_us={take_us} total_us={} local={local} shared={shared} reserved={}", adaptive_spare(), tick.elapsed().as_micros(), card_pieces().0);
        assert_eq!(card_pieces().0, 16 * MB);
    }
    assert_eq!(generations.len(), if adaptive_spare() { 1 } else { 7 });
    clear_replay_spare();
}
