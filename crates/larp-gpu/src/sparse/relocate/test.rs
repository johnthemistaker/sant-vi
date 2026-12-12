use super::*;
use crate::heaps::{Kind, tiles};
use crate::hostmem::Pool::Geometry;
use crate::rt::gpu_test::{Device, resource};
use std::time::{Duration, Instant};

fn signal(q: &ID3D12CommandQueue, f: &ID3D12Fence, n: u64) {
    unsafe { q.Signal(f, n).unwrap() }
}
fn wait(f: &ID3D12Fence, n: u64) {
    let began = Instant::now();
    unsafe {
        while f.GetCompletedValue() < n {
            assert!(began.elapsed() < Duration::from_secs(10));
            std::thread::yield_now();
        }
        assert_eq!(f.GetCompletedValue(), n);
    }
}
fn cap() -> u64 {
    crate::heaps::geometry_heaps().iter().map(|h| h.2).sum()
}

#[test]
#[ignore = "standalone D3D12 geometry COPY -> graphics -> COPY"]
fn d3d_relocate() {
    let dev = Device::new();
    let chunk = crate::pieces::chunk_size();
    let mb = 1u64 << 20;
    let slots = (16 * mb / chunk) as usize;
    let scratch = scratch(&dev.d).unwrap();
    let per = [12usize, 12, 12, 12, 4, 4, 4, 4, 4, 4, 4, 4];
    let width = 80 * mb;
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: width,
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        Flags: D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
        ..Default::default()
    };
    let mut buf = None;
    unsafe {
        dev.d
            .CreateReservedResource(&desc, D3D12_RESOURCE_STATE_COMMON, None, &mut buf)
            .unwrap()
    };
    let buf: ID3D12Resource = buf.unwrap();
    let va = unsafe { buf.GetGPUVirtualAddress() };
    let mut e = Entry {
        resource: buf.clone(),
        chunk,
        width,
        class: Class::Geometry,
        chunks: BTreeMap::new(),
        dead: false,
    };
    let mut holes = vec![];
    let mut ops = vec![];
    let mut c = 0;
    for n in per {
        for j in 0..slots {
            let t = tiles(&dev.d, Kind::Card, Geometry, chunk).unwrap();
            if j >= n * slots / 16 {
                holes.push(t);
                continue;
            }
            ops.push(Op {
                resource: buf.clone(),
                tile: (u64::from(c) * chunk / TILE) as u32,
                tiles: (chunk / TILE) as u32,
                heap: Some((t.heap().clone(), (t.at() / TILE) as u32)),
            });
            e.chunks.insert(
                c,
                Chunk {
                    users: 1,
                    tiles: t,
                    mapped: true,
                    idle_at: None,
                },
            );
            c += 1;
        }
    }
    drop(holes);
    let combined = std::env::var_os("SANT_MIX").is_some();
    if !combined || enabled() { assert_eq!(cap(), 192 * mb); }
    assert_eq!(u64::from(c) * chunk, width);
    let id = 123;
    assert!(registry().buffers.insert(id, e).is_none());
    let before = cap();

    let up = resource(
        &dev.d,
        width,
        D3D12_HEAP_TYPE_UPLOAD,
        D3D12_RESOURCE_STATE_GENERIC_READ,
    );
    let back = resource(
        &dev.d,
        width,
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let word = |i: u32| i.wrapping_mul(0x91231237) ^ i.rotate_right(5);
    // SAFETY: this test owns both queues, all resources and all mappings.
    // Every submitted list and every former tile is held to its own fence.
    unsafe {
        let copy: ID3D12CommandQueue = dev
            .d
            .CreateCommandQueue(&D3D12_COMMAND_QUEUE_DESC {
                Type: D3D12_COMMAND_LIST_TYPE_COPY,
                ..Default::default()
            })
            .unwrap();
        let cf: ID3D12Fence = dev.d.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
        let gf: ID3D12Fence = dev.d.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
        let list = |ty| {
            let alloc: ID3D12CommandAllocator = dev.d.CreateCommandAllocator(ty).unwrap();
            let l: ID3D12GraphicsCommandList =
                dev.d.CreateCommandList(0, ty, &alloc, None).unwrap();
            (alloc, l)
        };
        let mut ptr = std::ptr::null_mut();
        up.Map(0, None, Some(&mut ptr)).unwrap();
        for i in 0..width / 4 {
            ptr.cast::<u32>().add(i as usize).write(word(i as u32));
        }
        up.Unmap(0, None);
        update(&dev.q, &mut ops);
        // Mapping descriptors are temporary. Keeping them here would hold
        // every original heap beyond its last fence, unlike sparse::send.
        drop(ops);
        signal(&dev.q, &gf, 1);
        copy.Wait(&gf, 1).unwrap();
        let (_alloc, l) = list(D3D12_COMMAND_LIST_TYPE_COPY);
        l.CopyBufferRegion(&buf, 0, &up, 0, width);
        l.Close().unwrap();
        copy.ExecuteCommandLists(&[Some(l.cast().unwrap())]);
        signal(&copy, &cf, 1);
        dev.q.Wait(&cf, 1).unwrap();
        // Cancel one reservation before submission, no map or ownership change.
        let dx0 = dev.mem();
        let initial = crate::heaps::card_pieces();
        if cap() > 0 {
            let pending = if adaptive() {
                prepare_evacuation(&scratch, &evacuation_candidates(crate::heaps::geometry_heaps()))
            } else {
                prepare(&scratch, &candidates(true).unwrap())
            }.unwrap();
            assert!(pending.bytes > 0);
            drop(pending);
        }
        assert_eq!(initial, crate::heaps::card_pieces());
        let mut value = 1;
        let mut moved = 0u64;
        let began = Instant::now();
        if enabled() {
            for _ in 0..12 {
                let placement_began = Instant::now();
                let plan = if adaptive() {
                    prepare_evacuation(&scratch, &evacuation_candidates(crate::heaps::geometry_heaps()))
                } else {
                    candidates(true).and_then(|from| prepare(&scratch, &from))
                };
                let Some(plan) = plan else { break };
                let placement_us = placement_began.elapsed().as_micros();
                let cap_in = cap();
                let (_a, l) = list(D3D12_COMMAND_LIST_TYPE_DIRECT);
                plan.record(&l);
                l.Close().unwrap();
                plan.send(&dev.q, &l.cast().unwrap());
                moved += plan.bytes;
                value += 1;
                signal(&dev.q, &gf, value);
                let old = plan.commit();
                assert_eq!(cap(), cap_in);
                wait(&gf, value);
                drop(old);
                println!("GEOM_MOVE adaptive={} allocated_us={placement_us} elapsed_us={} reserved_before={cap_in} reserved_after={}", adaptive(), placement_began.elapsed().as_micros(), cap());
                assert_eq!(va, buf.GetGPUVirtualAddress());
            }
            assert!(moved > 0 && cap() < before);
        }
        let move_us = began.elapsed().as_micros();
        if combined {
            // The same 80 MiB of reserved geometry remains mapped while
            // fixed RT tiles and transient copies press on the DEFAULT heaps.
            let pins: Vec<_> = (0..16).map(|_| tiles(&dev.d, Kind::Card, crate::hostmem::Pool::RayTracing, mb).unwrap()).collect();
            let transient_readback = resource(&dev.d, 8 * mb, D3D12_HEAP_TYPE_READBACK, D3D12_RESOURCE_STATE_COPY_DEST);
            for k in 0..5 {
                let tick = Instant::now();
                let live: Vec<_> = (0..8).map(|_|crate::heaps::buffer(&dev.d, Kind::Card, crate::hostmem::Pool::Bind,
                    32*mb, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_FLAG_NONE).unwrap()).collect();
                let allocated = tick.elapsed().as_micros();
                let (_a, cmd) = list(D3D12_COMMAND_LIST_TYPE_DIRECT);
                for (index, b) in live.iter().enumerate() {
                    let offset = index as u64 * mb;
                    cmd.CopyBufferRegion(b, 0, &up, offset, mb);
                    cmd.ResourceBarrier(&[crate::host::transition(b, D3D12_RESOURCE_STATE_COPY_DEST, D3D12_RESOURCE_STATE_COPY_SOURCE)]);
                    cmd.CopyBufferRegion(&transient_readback, offset, b, 0, mb);
                }
                cmd.Close().unwrap();
                dev.q.ExecuteCommandLists(&[Some(cmd.cast().unwrap())]);
                value+=1;
                signal(&dev.q,&gf,value);
                wait(&gf,value);
                let elapsed=tick.elapsed().as_micros();
                let [local,shared]=dev.mem();
                println!("MIX adaptive={} k={k} allocation_us={allocated} elapsed_us={elapsed} local={local} shared={shared} cap={} move_us={move_us}", adaptive(), crate::heaps::card_pieces().0);
                transient_readback.Map(0, None, Some(&mut ptr)).unwrap();
                let data = std::slice::from_raw_parts(ptr.cast::<u32>(), (8 * mb / 4) as usize);
                assert!(data.iter().enumerate().all(|(i, &v)| v == word(i as u32)));
                transient_readback.Unmap(0, Some(&D3D12_RANGE::default()));
                drop(live);
            }
            drop(pins);
        }
        // This wait is required even when this test has already observed the
        // same fence on CPU. Check a COPY read over every original VA.
        copy.Wait(&gf, value).unwrap();
        let (_read_alloc, r) = list(D3D12_COMMAND_LIST_TYPE_COPY);
        r.CopyBufferRegion(&back, 0, &buf, 0, width);
        r.Close().unwrap();
        copy.ExecuteCommandLists(&[Some(r.cast().unwrap())]);
        signal(&copy, &cf, 2);
        wait(&cf, 2);
        back.Map(0, None, Some(&mut ptr)).unwrap();
        let data = std::slice::from_raw_parts(ptr.cast::<u32>(), (width / 4) as usize);
        assert!(data.iter().enumerate().all(|(i, &v)| v == word(i as u32)));
        back.Unmap(0, Some(&D3D12_RANGE::default()));
        let dx = dev.mem();
        println!(
            "GEOM chunk={} before={} after={} moved={} us={} local_before={} local_after={} shared_after={} verified={} va_same=true",
            chunk,
            before,
            cap(),
            moved,
            move_us,
            dx0[0],
            dx[0],
            dx[1],
            width
        );
        update(
            &dev.q,
            &mut [Op {
                resource: buf,
                tile: 0,
                tiles: (width / TILE) as u32,
                heap: None,
            }],
        );
        signal(&dev.q, &gf, value + 1);
        wait(&gf, value + 1);
        drop(registry().buffers.remove(&id));
    }
}
