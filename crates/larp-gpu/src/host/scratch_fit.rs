//! Smaller private chunks for command lists. Ownership, alignment and
//! descriptor publication are unchanged. Never split an individual request.
use super::{SCRATCH_CHUNK, SCRATCH_FIRST};
use std::sync::OnceLock;

pub(super) fn size(previous: Option<u64>, len: u64) -> u64 {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    let enabled =
        *ENABLED.get_or_init(|| std::env::var_os("LARP_SCRATCH_FIT").is_some_and(|v| v == "1"));
    choose(previous, len, enabled)
}

fn choose(previous: Option<u64>, len: u64, enabled: bool) -> u64 {
    if previous.is_none() && len <= SCRATCH_FIRST {
        return SCRATCH_FIRST;
    }
    if enabled && previous.unwrap_or_default() <= SCRATCH_FIRST && len <= 1 << 20 {
        return 1 << 20;
    }
    SCRATCH_CHUNK
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::rt::gpu_test::{Device, resource};
    use std::time::Instant;
    use windows::Win32::Graphics::Direct3D12::*;

    #[test]
    fn grants_one_entire_request_and_limits_growth_steps() {
        for len in [
            16,
            256,
            SCRATCH_FIRST,
            SCRATCH_FIRST + 16,
            1 << 20,
            (1 << 20) + 16,
            SCRATCH_CHUNK,
        ] {
            for last in [
                None,
                Some(SCRATCH_FIRST),
                Some(1 << 20),
                Some(SCRATCH_CHUNK),
            ] {
                for enabled in [false, true] {
                    let size = choose(last, len, enabled);
                    assert!(size >= len && size <= SCRATCH_CHUNK);
                    assert_eq!(size % 65536, 0);
                    if last >= Some(1 << 20) {
                        assert_eq!(size, SCRATCH_CHUNK);
                    }
                }
            }
        }
    }

    #[test]
    #[ignore = "standalone GPU_UPLOAD fence and staged scratch byte comparison"]
    fn d3d_scratch_growth() {
        let ba = std::env::var_os("SANT_MEM_BA").is_some();
        for enabled in [ba, !ba] {
            let mut dev = Device::new();
            let mut pool = super::super::Spare::new();
            let back = resource(
                &dev.d,
                48 << 20,
                D3D12_HEAP_TYPE_READBACK,
                D3D12_RESOURCE_STATE_COPY_DEST,
            );
            for (cycle, counts) in [
                vec![1; 32],
                (0..32).map(|i| [12, 18, 8, 2][i % 4]).collect(),
                vec![1; 32],
                vec![16; 32],
                vec![48; 8],
                vec![16; 32],
            ]
            .into_iter()
            .enumerate()
            {
                let unit = 32u64 << 10;
                let mut expected = Vec::new();
                let mut live = Vec::new();
                let mut allocations = 0;
                let mut output = 0;
                let now = Instant::now();
                for (list, count) in counts.into_iter().enumerate() {
                    let mut previous = None;
                    let mut n = count;
                    while n > 0 {
                        let size = choose(previous, unit, enabled);
                        previous = Some(size);
                        let used = n.min(size / unit);
                        let b = pool.take(size).unwrap_or_else(|| {
                            allocations += 1;
                            resource(
                                &dev.d,
                                size,
                                D3D12_HEAP_TYPE_GPU_UPLOAD,
                                D3D12_RESOURCE_STATE_GENERIC_READ,
                            )
                        });
                        let val = (cycle * 33 + list + 7) as u8;
                        let bytes = used * unit;
                        // SAFETY: each resource is exclusive until after run's fence.
                        unsafe {
                            let mut data = std::ptr::null_mut();
                            b.Map(0, Some(&D3D12_RANGE::default()), Some(&mut data))
                                .unwrap();
                            let mut writes = super::super::table_page::Writes::default();
                            for j in 0..used {
                                let dst = data.cast::<u8>().add((j * unit) as usize);
                                let src = writes.reserve(dst as usize, 1024);
                                std::ptr::write_bytes(src as *mut u8, val, 1024);
                                std::ptr::write_bytes(dst.add(1024), val, (unit - 1024) as usize);
                            }
                            writes.flush();
                            b.Unmap(0, None);
                            assert!(output + bytes <= 48 << 20);
                            dev.list.CopyBufferRegion(&back, output, &b, 0, bytes);
                        }
                        live.push((b, size));
                        expected.push((output, bytes, val));
                        output += bytes;
                        n -= used;
                    }
                }
                let record_us = now.elapsed().as_micros();
                dev.run(0);
                let fence_us = now.elapsed().as_micros();
                let [local, shared] = dev.mem();
                let reserved = pool.bytes + live.iter().map(|x| x.1).sum::<u64>();
                unsafe {
                    let mut data = std::ptr::null_mut();
                    back.Map(0, None, Some(&mut data)).unwrap();
                    for (at, n, v) in expected {
                        let got = std::slice::from_raw_parts(
                            data.cast::<u8>().add(at as usize),
                            n as usize,
                        );
                        assert!(got.iter().all(|&b| b == v));
                    }
                    back.Unmap(0, Some(&D3D12_RANGE::default()));
                }
                println!(
                    "SCRATCH enabled={enabled} cycle={cycle} allocated={allocations} reserved={reserved} local={local} shared={shared} record_us={record_us} fence_us={fence_us} verified={output}"
                );
                for (b, size) in live {
                    drop(pool.give(b, size, super::super::SPARE_MOST));
                }
            }
        }
    }
}
