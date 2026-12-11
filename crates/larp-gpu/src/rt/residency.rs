//! High-residency version of the same producer and consumer. Use actual
//! reserved buffers, tile mappings and the runtime's relocation shader.
use super::*;
use crate::heaps::{self, Kind, replay::tile_map};
use crate::hostmem::Pool::RayTracing;
const MB: u64 = 1 << 20;
#[test]
#[ignore = "maps and retires a synthetic RT pool on the dedicated device"]
fn d3d_residency() {
    let mut dev = Device::new();
    let mut pool = None;
    let d = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: 512 * MB,
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        Flags: D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
        ..Default::default()
    };
    unsafe {
        dev.d
            .CreateReservedResource(&d, D3D12_RESOURCE_STATE_UNORDERED_ACCESS, None, &mut pool)
            .unwrap();
    }
    let pool: ID3D12Resource = pool.unwrap();
    let gpu = unsafe { pool.GetGPUVirtualAddress() };
    let (geos, n, v) = (192u32, 32768u32, 17000u32);
    let mut raw = Vec::new();
    for i in 0..v + geos {
        raw.extend([i + 13, i * 7 + 91, i * 127 + 37, 0].map(|x| (x as f32).to_bits()));
    }
    let ib = raw.len() as u64 * 4;
    raw.extend((0..n * 3).map(|x| (x * 47) % v));
    let input = dev.upload(&raw);
    let src = unsafe { input.GetGPUVirtualAddress() };
    let descs: Vec<_> = (0..geos)
        .map(|g| desc(v, n, 6, src + ib, src + 16 * u64::from(g), 0, true))
        .collect();
    let writers =
        [TRIANGLES, INDEXED].map(|s| pass(&dev.d, "positions", s, &TRIANGLES_ROOT).unwrap());
    let clone = pass(&dev.d, "relocate", COPY, &COPY_ROOT).unwrap();
    let readers = [false, true].map(|dual| reader(&dev.d, dual));
    let req = geos * 512;
    let size = u64::from(req) * 36;
    let result = resource(
        &dev.d,
        size,
        D3D12_HEAP_TYPE_DEFAULT,
        D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
    );
    let back = resource(
        &dev.d,
        size,
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let mut oracle = None;
    for k in 0..8 {
        for arm in if k % 2 == 0 { [0, 1] } else { [1, 0] } {
            let indexed = arm == 1;
            let (bytes, _, used) = production_plan(&descs, indexed);
            assert_eq!(indexed, used);
            let len = bytes.next_multiple_of(16);
            let chunks = len.div_ceil(MB);
            let second = chunks * MB;
            assert!(second * 2 <= d.Width);
            let start = Instant::now();
            let mut leases = Vec::new();
            let mut snapshots = Vec::new();
            for copy in 0..2 {
                for j in copy * chunks..(copy + 1) * chunks {
                    let t = heaps::tiles(&dev.d, Kind::Card, RayTracing, MB).unwrap();
                    tile_map(&dev, &pool, (j * 16) as u32, &t, true);
                    leases.push(t);
                }
                dev.stamp(0);
                if copy == 0 {
                    dev.bind(&writers[arm]);
                    assert_eq!(
                        record_positions(&dev.list, gpu, 0, len, &descs, indexed, &mut None),
                        geos * n
                    );
                } else {
                    dev.bind(&clone);
                    let quads = (len / 16) as u32;
                    let groups = quads.div_ceil(64).min(MOST_GROUPS);
                    let words = [0, second as u32, quads, groups * 64];
                    unsafe {
                        dev.list
                            .SetComputeRoot32BitConstants(0, 4, words.as_ptr().cast(), 0);
                        dev.list.SetComputeRootUnorderedAccessView(1, gpu);
                        dev.list.Dispatch(groups, 1, 1);
                    }
                }
                unsafe {
                    dev.list.ResourceBarrier(&[uav_barrier()]);
                }
                dev.stamp(1);
                dev.bind(&readers[arm]);
                unsafe {
                    // Probe the first 512 primitives of every geometry, including the last page.
                    let c = [(second * copy) as u32, geos, 512, req];
                    dev.list
                        .SetComputeRoot32BitConstants(0, 4, c.as_ptr().cast(), 0);
                    dev.list.SetComputeRootUnorderedAccessView(1, gpu);
                    dev.list
                        .SetComputeRootUnorderedAccessView(2, result.GetGPUVirtualAddress());
                    dev.list.Dispatch(req.div_ceil(64), 1, 1);
                    dev.list.ResourceBarrier(&[transition(
                        &result,
                        D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                        D3D12_RESOURCE_STATE_COPY_SOURCE,
                    )]);
                    dev.list.CopyResource(&back, &result);
                    dev.list.ResourceBarrier(&[transition(
                        &result,
                        D3D12_RESOURCE_STATE_COPY_SOURCE,
                        D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                    )]);
                }
                let times = dev.run(2);
                let (cap, free, _) = heaps::card_pieces();
                assert_eq!(cap - free, (copy + 1) * chunks * MB);
                let [local, shared] = dev.mem();
                let hash = unsafe {
                    let mut ptr = std::ptr::null_mut();
                    back.Map(0, None, Some(&mut ptr)).unwrap();
                    let data = std::slice::from_raw_parts(ptr.cast::<u32>(), (req * 9) as usize);
                    for i in 0..req {
                        let g = i / 512;
                        let p = i % 512;
                        for corner in 0..3 {
                            let off = ((g + (((3 * p + corner) * 47) % v)) * 4) as usize;
                            let at = (i * 9 + corner * 3) as usize;
                            assert_eq!(&data[at..at + 3], &raw[off..off + 3]);
                        }
                    }
                    let hash = blake3::hash(std::slice::from_raw_parts(ptr.cast(), size as usize));
                    back.Unmap(0, Some(&D3D12_RANGE::default()));
                    hash
                };
                assert_eq!(*oracle.get_or_insert(hash), hash);
                snapshots.push((copy, cap, local, shared, times[0], hash));
            }
            for (i, t) in leases.iter().enumerate() {
                tile_map(&dev, &pool, (i * 16) as u32, t, false);
            }
            dev.run(0);
            drop(leases);
            let (left, free, _) = heaps::card_pieces();
            assert_eq!(free, left);
            let us = start.elapsed().as_secs_f64() * 1e6;
            for (copy, cap, local, shared, time, hash) in snapshots {
                println!(
                    "RESROW {k} {arm} {copy} {bytes} {chunks} {cap} {local} {shared} {time:.3} {us:.3} {left} {hash}"
                );
            }
        }
    }
}
