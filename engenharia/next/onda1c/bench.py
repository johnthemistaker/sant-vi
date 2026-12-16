from pathlib import Path
p=Path('crates/larp-gpu/src/heaps.rs')
s=p.read_text('utf8')
a=s.index('        let removed = {',s.index('fn wave1c_mirror_warp'))
s=s[:a]+'''        // WARP comparison. Model the original CPU-visible committed buffer,
        // including Map, and touch exactly the same first and last bytes.
        let props = D3D12_HEAP_PROPERTIES {
            Type: D3D12_HEAP_TYPE_CUSTOM,
            CPUPageProperty: D3D12_CPU_PAGE_PROPERTY_WRITE_BACK,
            MemoryPoolPreference: D3D12_MEMORY_POOL_L0,
            ..Default::default()
        };
        let mut times = [Vec::new(), Vec::new()];
        for run in 0..10 {
            let begin = std::time::Instant::now();
            for i in 1..=512 {
                let bytes = (i % 16 + 1) * STEP;
                let (buffer, ptr) = if run % 2 == 0 {
                    let desc = D3D12_RESOURCE_DESC {
                        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER, Width: bytes, Height: 1,
                        DepthOrArraySize: 1, MipLevels: 1, SampleDesc: DXGI_SAMPLE_DESC { Count: 1, Quality: 0 },
                        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR, Flags: D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
                        ..Default::default()
                    };
                    let mut buffer: Option<ID3D12Resource> = None;
                    let mut data = std::ptr::null_mut();
                    // SAFETY: WARP device and CPU-visible host allocation.
                    unsafe {
                        device.CreateCommittedResource(&props, D3D12_HEAP_FLAG_NONE, &desc,
                            D3D12_RESOURCE_STATE_COMMON, None, &mut buffer).unwrap();
                        let buffer = buffer.unwrap();
                        buffer.Map(0, None, Some(&mut data)).unwrap();
                        (buffer, data.cast::<u8>())
                    }
                } else {
                    mirror(&device, bytes).unwrap()
                };
                assert!(!ptr.is_null());
                // SAFETY: the mapped region covers both bytes.
                unsafe {
                    assert_eq!(*ptr, 0);
                    assert_eq!(*ptr.add(bytes as usize - 1), 0);
                    *ptr = 0xa5;
                    *ptr.add(bytes as usize - 1) = 0x5a;
                }
                drop(buffer);
            }
            times[run % 2].push(begin.elapsed().as_micros());
        }
        eprintln!("WARP 512 allocations: [committed, pooled] us {times:?}");
'''+s[a:]
p.write_bytes(s.encode())
