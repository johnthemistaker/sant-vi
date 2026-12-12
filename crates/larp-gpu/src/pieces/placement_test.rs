//! Real span ownership, map, retire, idle expiry, and reallocation.
//! Every hole was a live span and every surviving byte is checked.
use super::*;
use crate::rt::gpu_test::{Device, resource};
use crate::sparse::{Class, Sparse};
use std::time::{Duration, Instant};
use windows::Win32::Graphics::Direct3D12::*;

#[test]
#[ignore = "isolated sparse geometry, real idle grace and GPU readback"]
fn d3d_packed_working_set() {
    assert_eq!(
        std::env::var("SANT_MAP_FENCE").as_deref(),
        Ok("1"),
        "standalone readback requires the graphics mapping fence"
    );
    let host = crate::host::host().unwrap();
    let mut dev = Device::new();
    let size = chunk_size();
    let units = (size / UNIT) as u32;
    let quarter = units / 4;
    let width = 24 * size;
    let sparse = Sparse::new(width, size, D3D12_RESOURCE_STATE_COMMON, Class::Geometry).unwrap();
    let b = sparse.resource();
    let va = unsafe { b.GetGPUVirtualAddress() };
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
    let mut free = BTreeMap::from([(0, 24 * units)]);
    let mut held = Vec::new();
    let mut holes = Vec::new();
    for i in 0..96u32 {
        let start = take_units(&mut free, quarter).unwrap();
        let span = sparse.span(u64::from(start) * UNIT, size / 4).unwrap();
        let entry = (span, start, quarter, (i + 1) as u8);
        // Make a large low hole, and two adjacent free quarters
        // within each later chunk. Never fabricate the backing bitset.
        if i < 32 || matches!(i % 4, 1 | 2) {
            holes.push(entry)
        } else {
            held.push(entry)
        }
    }
    assert!(free.is_empty());
    crate::sparse::send(host);
    let init = |start: u32, n: u32, byte: u8| {
        let at = (u64::from(start) * UNIT) as usize;
        unsafe {
            let mut p = std::ptr::null_mut();
            up.Map(0, Some(&D3D12_RANGE::default()), Some(&mut p))
                .unwrap();
            std::ptr::write_bytes(p.cast::<u8>().add(at), byte, (u64::from(n) * UNIT) as usize);
            up.Unmap(0, None);
        }
    };
    for &(_, start, n, v) in held.iter().chain(&holes) {
        init(start, n, v);
    }
    unsafe {
        dev.list.CopyBufferRegion(b, 0, &up, 0, width);
    }
    dev.run(0);
    let initial = dev.mem()[0];
    for (span, start, n, _) in holes {
        drop(span);
        give(&mut free, start, n);
    }
    assert_eq!(free.len(), 17);
    // Cross the real 2 second grace. send waits for its map fence in this
    // test process only. Production uses the submission's retirement.
    std::thread::sleep(Duration::from_millis(2050));
    crate::sparse::send(host);
    let expired = dev.mem()[0];
    let held_bytes = || crate::sparse::placement_bytes(&sparse);
    assert_eq!(held_bytes(), 16 * size);
    let mode = std::env::var("LARP_HELD_FIT").unwrap();
    let begin = Instant::now();
    for i in 0..16u32 {
        let n = quarter * 2;
        let chosen = if packed_fit_enabled() {
            sparse
                .packed_fit(&free, n, UNIT, FIT_LOOK)
                .map(|(_, run, at)| (run, at))
        } else if fit_enabled() {
            let tries = fit_tries(&free, n, FIT_LOOK);
            sparse
                .first_held(&tries, UNIT, u64::from(n) * UNIT)
                .map(|i| tries[i])
        } else {
            None
        };
        let start = if let Some((run, at)) = chosen {
            take_at(&mut free, run, at, n);
            at
        } else {
            take_units(&mut free, n).unwrap()
        };
        held.push((
            sparse
                .span(u64::from(start) * UNIT, u64::from(n) * UNIT)
                .unwrap(),
            start,
            n,
            (160 + i) as u8,
        ));
    }
    let choose_us = begin.elapsed().as_micros();
    crate::sparse::send(host);
    let map_us = begin.elapsed().as_micros();
    let local = dev.mem()[0];
    assert_eq!(
        held_bytes(),
        if fit_enabled() || packed_fit_enabled() {
            16 * size
        } else {
            24 * size
        }
    );
    let mut writes = Vec::new();
    for &(_, start, n, v) in &held[32..] {
        init(start, n, v);
        let at = u64::from(start) * UNIT;
        writes.push((at, u64::from(n) * UNIT));
    }
    let copy = Instant::now();
    unsafe {
        for (at, len) in writes {
            dev.list.CopyBufferRegion(b, at, &up, at, len);
        }
    }
    dev.run(0);
    let copy_us = copy.elapsed().as_micros();
    let mut verified = 0u64;
    unsafe {
        for &(_, start, n, _) in &held {
            let at = u64::from(start) * UNIT;
            dev.list
                .CopyBufferRegion(&back, at, b, at, u64::from(n) * UNIT);
        }
        dev.run(0);
        let mut p = std::ptr::null_mut();
        back.Map(0, None, Some(&mut p)).unwrap();
        for &(_, start, n, v) in &held {
            let len = u64::from(n) * UNIT;
            let ptr = p.cast::<u8>().add((u64::from(start) * UNIT) as usize);
            assert!(
                std::slice::from_raw_parts(ptr, len as usize)
                    .iter()
                    .all(|&x| x == v)
            );
            verified += len;
        }
        back.Unmap(0, Some(&D3D12_RANGE::default()));
        assert_eq!(va, b.GetGPUVirtualAddress());
    }
    assert_eq!(verified, 16 * size);
    println!(
        "PLACEMENT mode={mode} size={size} verified={verified} initial={initial} expired={expired} final={local} held={} choose_us={choose_us} map_us={map_us} copy_us={copy_us} va_same=true",
        held_bytes()
    );
    drop(held);
    drop(sparse);
    crate::sparse::send(host);
}
