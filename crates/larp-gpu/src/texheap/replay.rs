//! Standalone D3D12 allocator replay. No game device, swap chain, or shader work.

use super::*;
use std::collections::BTreeMap;
use std::ffi::c_void;
use windows::Win32::Foundation::{CloseHandle, HANDLE, WAIT_OBJECT_0};
use windows::Win32::Graphics::Direct3D::D3D_FEATURE_LEVEL_11_0;
use windows::Win32::Graphics::Direct3D12::*;
use windows::Win32::Graphics::Dxgi::Common::*;
use windows::Win32::Graphics::Dxgi::IDXGIAdapter1;
use windows::Win32::System::Threading::{CreateEventW, WaitForSingleObject};

unsafe extern "C" {
    fn larp_d3d12ma_destroy(heaps: *mut c_void);
}

struct ReplayAllocator(Allocator);

impl Drop for ReplayAllocator {
    fn drop(&mut self) {
        // Resources are declared after this allocator and dropped first.
        unsafe { larp_d3d12ma_destroy(self.0.raw) };
    }
}

impl ReplayAllocator {
    fn new(device: &ID3D12Device, adapter: &IDXGIAdapter, mode: i32) -> Self {
        let mut raw = std::ptr::null_mut();
        unsafe {
            larp_d3d12ma_create(
                device.as_raw(),
                adapter.as_raw(),
                BLOCK_COMPACT,
                mode,
                &mut raw,
            )
            .ok()
            .unwrap();
        }
        assert!(!raw.is_null());
        Self(Allocator {
            raw,
            block: BLOCK_COMPACT,
        })
    }

    fn texture(&self, device: &ID3D12Device, desc: &D3D12_RESOURCE_DESC) -> ID3D12Resource {
        let mut raw = std::ptr::null_mut();
        let (mut bytes, mut how, mut saved) = (0, 0, 0);
        unsafe {
            larp_d3d12ma_texture(
                self.0.raw,
                device.as_raw(),
                desc,
                D3D12_RESOURCE_STATE_COPY_DEST.0,
                1,
                &mut raw,
                &mut bytes,
                &mut how,
                &mut saved,
            )
            .ok()
            .unwrap();
            assert!(!raw.is_null());
            assert_eq!(how, 0, "fixture must use the pooled 64 KiB path");
            ID3D12Resource::from_raw(raw)
        }
    }

    fn blocks(&self) -> (u64, u64) {
        let (mut count, mut bytes) = (0, 0);
        unsafe { larp_d3d12ma_blocks(self.0.raw, &mut count, &mut bytes) };
        (count, bytes)
    }
}

struct Event(HANDLE);
impl Drop for Event {
    fn drop(&mut self) {
        let _ = unsafe { CloseHandle(self.0) };
    }
}

struct ReplayDevice {
    device: ID3D12Device,
    queue: ID3D12CommandQueue,
    fence: ID3D12Fence,
    event: Event,
    value: u64,
}

impl ReplayDevice {
    fn new() -> (Self, IDXGIAdapter) {
        unsafe {
            let mut device: Option<ID3D12Device> = None;
            D3D12CreateDevice(None, D3D_FEATURE_LEVEL_11_0, &mut device).unwrap();
            let device = device.unwrap();
            let factory: IDXGIFactory4 = CreateDXGIFactory2(DXGI_CREATE_FACTORY_FLAGS(0)).unwrap();
            let adapter: IDXGIAdapter1 =
                factory.EnumAdapterByLuid(device.GetAdapterLuid()).unwrap();
            let desc = adapter.GetDesc1().unwrap();
            let name = String::from_utf16_lossy(&desc.Description);
            println!("adapter {}", name.trim_end_matches('\0'));
            let queue = device
                .CreateCommandQueue(&D3D12_COMMAND_QUEUE_DESC::default())
                .unwrap();
            let fence = device.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
            let event = Event(CreateEventW(None, false, false, None).unwrap());
            (
                Self {
                    device,
                    queue,
                    fence,
                    event,
                    value: 0,
                },
                adapter.cast().unwrap(),
            )
        }
    }

    fn run(&mut self, record: impl FnOnce(&ID3D12GraphicsCommandList)) {
        unsafe {
            let allocator: ID3D12CommandAllocator = self
                .device
                .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
                .unwrap();
            let list: ID3D12GraphicsCommandList = self
                .device
                .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &allocator, None)
                .unwrap();
            record(&list);
            list.Close().unwrap();
            self.queue
                .ExecuteCommandLists(&[Some(list.cast().unwrap())]);
            self.value += 1;
            self.queue.Signal(&self.fence, self.value).unwrap();
            self.fence
                .SetEventOnCompletion(self.value, self.event.0)
                .unwrap();
            assert_eq!(WaitForSingleObject(self.event.0, 60000), WAIT_OBJECT_0);
            assert_ne!(self.fence.GetCompletedValue(), u64::MAX, "device removed");
            assert!(self.fence.GetCompletedValue() >= self.value);
        }
    }

    fn buffer(
        &self,
        bytes: u64,
        kind: D3D12_HEAP_TYPE,
        state: D3D12_RESOURCE_STATES,
    ) -> ID3D12Resource {
        let heap = D3D12_HEAP_PROPERTIES {
            Type: kind,
            CreationNodeMask: 1,
            VisibleNodeMask: 1,
            ..Default::default()
        };
        let desc = D3D12_RESOURCE_DESC {
            Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
            Width: bytes,
            Height: 1,
            DepthOrArraySize: 1,
            MipLevels: 1,
            SampleDesc: DXGI_SAMPLE_DESC {
                Count: 1,
                Quality: 0,
            },
            Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
            ..Default::default()
        };
        let mut buffer = None;
        unsafe {
            self.device
                .CreateCommittedResource(
                    &heap,
                    D3D12_HEAP_FLAG_NONE,
                    &desc,
                    state,
                    None,
                    &mut buffer,
                )
                .unwrap()
        };
        buffer.unwrap()
    }
}

struct Layout {
    footprints: Vec<D3D12_PLACED_SUBRESOURCE_FOOTPRINT>,
    rows: Vec<u32>,
    row_bytes: Vec<u64>,
    total: u64,
}

impl Layout {
    fn new(device: &ID3D12Device, desc: &D3D12_RESOURCE_DESC) -> Self {
        let slices = if desc.Dimension == D3D12_RESOURCE_DIMENSION_TEXTURE3D {
            1
        } else {
            u32::from(desc.DepthOrArraySize)
        };
        let count = u32::from(desc.MipLevels) * slices;
        let mut layout = Self {
            footprints: vec![D3D12_PLACED_SUBRESOURCE_FOOTPRINT::default(); count as usize],
            rows: vec![0; count as usize],
            row_bytes: vec![0; count as usize],
            total: 0,
        };
        unsafe {
            device.GetCopyableFootprints(
                desc,
                0,
                count,
                0,
                Some(layout.footprints.as_mut_ptr()),
                Some(layout.rows.as_mut_ptr()),
                Some(layout.row_bytes.as_mut_ptr()),
                Some(&mut layout.total),
            );
        }
        assert!(layout.total > 0 && layout.total != u64::MAX);
        layout
    }

    fn data_rows(&self) -> impl Iterator<Item = (usize, usize, usize, usize, usize)> + '_ {
        self.footprints
            .iter()
            .enumerate()
            .flat_map(|(sub, placed)| {
                let pitch = placed.Footprint.RowPitch as usize;
                let rows = self.rows[sub] as usize;
                let len = self.row_bytes[sub] as usize;
                (0..placed.Footprint.Depth as usize).flat_map(move |depth| {
                    (0..rows).map(move |row| {
                        (
                            sub,
                            depth,
                            row,
                            placed.Offset as usize + (depth * rows + row) * pitch,
                            len,
                        )
                    })
                })
            })
    }

    unsafe fn transfer(
        &self,
        list: &ID3D12GraphicsCommandList,
        texture: &ID3D12Resource,
        buffer: &ID3D12Resource,
        upload: bool,
    ) {
        for (sub, &footprint) in self.footprints.iter().enumerate() {
            let texture = D3D12_TEXTURE_COPY_LOCATION {
                pResource: unsafe { std::mem::transmute_copy(texture) },
                Type: D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX,
                Anonymous: D3D12_TEXTURE_COPY_LOCATION_0 {
                    SubresourceIndex: sub as u32,
                },
            };
            let buffer = D3D12_TEXTURE_COPY_LOCATION {
                pResource: unsafe { std::mem::transmute_copy(buffer) },
                Type: D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT,
                Anonymous: D3D12_TEXTURE_COPY_LOCATION_0 {
                    PlacedFootprint: footprint,
                },
            };
            let (to, from) = if upload {
                (&texture, &buffer)
            } else {
                (&buffer, &texture)
            };
            unsafe { list.CopyTextureRegion(to, 0, 0, 0, from, None) };
        }
    }
}

fn pattern(texture: usize, subresource: usize, depth: usize, row: usize, byte: usize) -> u8 {
    let seed = (texture * 151 + subresource * 103 + depth * 67 + row * 29 + byte) as u32;
    let mixed = seed.wrapping_mul(0x9e37_79b9) ^ (seed >> 7);
    (mixed >> 15) as u8
}

fn verify_rows(layout: &Layout, readbacks: &[ID3D12Resource]) -> usize {
    let mut checked = 0;
    for (index, readback) in readbacks.iter().enumerate() {
        let mut ptr = std::ptr::null_mut();
        unsafe {
            readback.Map(0, None, Some(&mut ptr)).unwrap();
            let data = std::slice::from_raw_parts(ptr.cast::<u8>(), layout.total as usize);
            for (sub, depth, row, offset, len) in layout.data_rows() {
                let row_data = &data[offset..offset + len];
                if let Some(byte) = row_data
                    .iter()
                    .enumerate()
                    .position(|(byte, &actual)| actual != pattern(index, sub, depth, row, byte))
                {
                    panic!(
                        "unexpected bits at texture {index}, subresource {sub}, z {depth}, row {row}, byte {byte}"
                    );
                }
                checked += len;
            }
            readback.Unmap(0, Some(&D3D12_RANGE::default()));
        }
    }
    checked
}

fn replay(
    gpu: &mut ReplayDevice,
    adapter: &IDXGIAdapter,
    desc: D3D12_RESOURCE_DESC,
    arm: i32,
    churn: bool,
) {
    // Arm zero tracks IDs for fixture construction but submits the original textures.
    let allocator = ReplayAllocator::new(&gpu.device, adapter, arm.max(1));
    let size = unsafe { gpu.device.GetResourceAllocationInfo(0, &[desc]).SizeInBytes };
    let pool = BLOCK_COMPACT / 2;
    assert!(
        (1 << 20) < size && size <= (4 << 20),
        "unexpected fixture allocation {size}"
    );
    let each = (pool / size) as usize;
    assert!(each >= 4);
    let mut heaps = BTreeMap::<u64, Vec<ID3D12Resource>>::new();
    for _ in 0..4 * each {
        let texture = allocator.texture(&gpu.device, &desc);
        let id = allocator.0.texture_heap_id(&texture).unwrap();
        heaps.entry(id).or_default().push(texture);
    }
    assert_eq!(allocator.blocks(), (4, 4 * pool));
    assert!(heaps.values().all(|textures| textures.len() == each));
    let mut heaps: Vec<_> = heaps.into_iter().collect();
    let mut sources = heaps.split_off(2);
    for (_, textures) in &mut sources {
        textures.truncate(1);
    }
    let (id, textures) = &sources[0];
    let source = &textures[0];
    assert!(compaction::copyable(&gpu.device, source, &desc));
    let before = allocator.blocks();
    assert!(
        allocator
            .0
            .relocate_texture(&gpu.device, source, *id, size)
            .is_none(),
        "full destinations should leave the original allocation alone"
    );
    assert_eq!(allocator.blocks(), before);
    for (_, textures) in &mut heaps {
        textures.pop();
    }
    let sparse = allocator.0.sparse_textures();
    assert_eq!(sparse.as_ref(), &[sources[0].0, sources[1].0]);
    if arm == 2 {
        let (page, _) = allocator.0.evacuation_page(0);
        let blocks: &[super::compaction::EvacuationBlock] = &page;
        if let Some(first) = page.first() {
            let (rotated, _) = allocator.0.evacuation_page(first.id);
            assert_eq!(rotated.last().unwrap().id, first.id);
        }
        assert_eq!(blocks.len(), sources.len());
        for (block, (id, textures)) in blocks.iter().zip(&sources) {
            assert_eq!(
                (block.id, block.allocations, block.used, block.capacity),
                (*id, 1, size, pool)
            );
            assert!(allocator.0.evacuation_unchanged(&textures[0], *block));
            let stale = compaction::EvacuationBlock {
                allocations: 2,
                ..*block
            };
            assert!(!allocator.0.evacuation_unchanged(&textures[0], stale));
        }
    }

    let layout = Layout::new(&gpu.device, &desc);
    let mut uploads = Vec::new();
    let mut readbacks = Vec::new();
    let mut destinations = Vec::new();
    let mut placement_us = 0;
    for (index, (id, textures)) in sources.iter().enumerate() {
        if arm != 0 {
            let old = &textures[0];
            assert!(
                allocator
                    .0
                    .relocate_texture(&gpu.device, old, *id, size - 1)
                    .is_none()
            );
            let start = std::time::Instant::now();
            let (new, moved) = allocator
                .0
                .relocate_texture(&gpu.device, old, *id, size)
                .expect("existing fuller heap");
            placement_us += start.elapsed().as_micros();
            assert_eq!(moved, size);
            let dest_id = allocator.0.texture_heap_id(&new).unwrap();
            assert!(heaps.iter().any(|(id, _)| *id == dest_id));
            destinations.push(new);
        } else {
            destinations.push(textures[0].clone());
        }
        let upload = gpu.buffer(
            layout.total,
            D3D12_HEAP_TYPE_UPLOAD,
            D3D12_RESOURCE_STATE_GENERIC_READ,
        );
        let empty = D3D12_RANGE::default();
        let mut ptr = std::ptr::null_mut();
        unsafe {
            upload.Map(0, Some(&empty), Some(&mut ptr)).unwrap();
            let data = std::slice::from_raw_parts_mut(ptr.cast::<u8>(), layout.total as usize);
            data.fill(0);
            for (sub, depth, row, offset, len) in layout.data_rows() {
                for (byte, value) in data[offset..offset + len].iter_mut().enumerate() {
                    *value = pattern(index, sub, depth, row, byte);
                }
            }
            upload.Unmap(0, None);
        }
        uploads.push(upload);
        readbacks.push(gpu.buffer(
            layout.total,
            D3D12_HEAP_TYPE_READBACK,
            D3D12_RESOURCE_STATE_COPY_DEST,
        ));
    }
    assert_eq!(
        allocator.blocks(),
        before,
        "relocation may not grow the physical pools"
    );

    let sample = || {
        use windows::Win32::Graphics::Dxgi::*;
        let a: IDXGIAdapter3 = adapter.cast().unwrap();
        [
            DXGI_MEMORY_SEGMENT_GROUP_LOCAL,
            DXGI_MEMORY_SEGMENT_GROUP_NON_LOCAL,
        ]
        .map(|segment| {
            let mut v = DXGI_QUERY_VIDEO_MEMORY_INFO::default();
            unsafe { a.QueryVideoMemoryInfo(0, segment, &mut v).unwrap() };
            v.CurrentUsage
        })
    };
    let rest = crate::texevents::shader_read();
    gpu.run(|list| unsafe {
        for ((_, textures), upload) in sources.iter().zip(&uploads) {
            let old = &textures[0];
            list.ResourceBarrier(&[compaction::aliasing_barrier(old)]);
            layout.transfer(list, old, upload, true);
            list.ResourceBarrier(&[crate::host::transition(
                old,
                D3D12_RESOURCE_STATE_COPY_DEST,
                rest,
            )]);
        }
    });
    let [local0, shared0] = sample();
    let begin = std::time::Instant::now();
    gpu.run(|list| unsafe {
        for (((_, textures), new), readback) in sources.iter().zip(&destinations).zip(&readbacks) {
            if arm != 0 {
                compaction::record_copy(list, &textures[0], new, rest);
            }
            list.ResourceBarrier(&[crate::host::transition(
                new,
                rest,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
            )]);
            layout.transfer(list, new, readback, false);
        }
    });
    // The sources occupied sparse blocks until the relocation fence landed.
    assert_eq!(allocator.blocks(), before);
    drop(sources);
    let elapsed = begin.elapsed().as_micros();
    let after = allocator.blocks();
    let [local1, shared1] = sample();
    println!(
        "TEX arm={arm} fmt={} local0={local0} local1={local1} shared0={shared0} shared1={shared1} placement_us={placement_us} copy_readback_us={elapsed} reserved0={} reserved1={}",
        desc.Format.0, before.1, after.1
    );
    if arm == 0 {
        assert_eq!(before, after);
    } else {
        assert!(
            after.0 < before.0 && before.1 - after.1 >= pool,
            "{before:?} -> {after:?}"
        );
    }

    let checked = verify_rows(&layout, &readbacks);
    println!(
        "{:?}: {} subresources per texture, {checked} bytes checked, pool {before:?} -> {after:?}",
        desc.Format,
        layout.footprints.len()
    );
    if churn {
        for cycle in 0..4 {
            let start = std::time::Instant::now();
            let streaming: Vec<_> = (0..each * 4)
                .map(|_| allocator.texture(&gpu.device, &desc))
                .collect();
            let placement = start.elapsed().as_micros();
            gpu.run(|list| unsafe {
                for (index, texture) in streaming.iter().enumerate() {
                    list.ResourceBarrier(&[compaction::aliasing_barrier(texture)]);
                    layout.transfer(list, texture, &uploads[index % uploads.len()], true);
                }
            });
            let [local, shared] = sample();
            let peak = allocator.blocks().1;
            drop(streaming);
            let retained = allocator.blocks().1;
            let elapsed = start.elapsed().as_micros();
            gpu.run(|list| unsafe {
                for (original, readback) in destinations.iter().zip(&readbacks) {
                    layout.transfer(list, original, readback, false);
                }
            });
            assert_eq!(verify_rows(&layout, &readbacks), checked);
            println!(
                "TEX_RETURN arm={arm} cycle={cycle} placement_us={placement} total_us={} local={local} shared={shared} reserved_peak={peak} reserved_tail={retained}",
                elapsed
            );
        }
    }
}

#[test]
#[ignore = "requires a D3D12 adapter and real placed allocations"]
fn texture_compaction_d3d12_replay() {
    let (mut gpu, adapter) = ReplayDevice::new();
    let bc_array = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE2D,
        Width: 1024,
        Height: 1024,
        DepthOrArraySize: 2,
        MipLevels: 5,
        Format: DXGI_FORMAT_BC7_UNORM,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        Layout: D3D12_TEXTURE_LAYOUT_UNKNOWN,
        ..Default::default()
    };
    replay(&mut gpu, &adapter, bc_array, 1, false);
    let volume = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE3D,
        Width: 256,
        Height: 128,
        DepthOrArraySize: 16,
        Format: DXGI_FORMAT_R8G8B8A8_UNORM,
        ..bc_array
    };
    replay(&mut gpu, &adapter, volume, 1, false);
}

#[test]
#[ignore = "standalone D3D12 A/B for fragmented textures, copy fences and stream return"]
fn texture_compaction_pressure_ab() {
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE2D,
        Width: 1024,
        Height: 1024,
        DepthOrArraySize: 2,
        MipLevels: 5,
        Format: DXGI_FORMAT_BC7_UNORM,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        Layout: D3D12_TEXTURE_LAYOUT_UNKNOWN,
        ..Default::default()
    };
    let volume = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_TEXTURE3D,
        Width: 256,
        Height: 128,
        DepthOrArraySize: 16,
        Format: DXGI_FORMAT_R8G8B8A8_UNORM,
        ..desc
    };
    let sequence = if std::env::var_os("SANT_MEM_BA").is_some() {
        [2, 0]
    } else {
        [0, 2]
    };
    for arm in sequence {
        let (mut gpu, adapter) = ReplayDevice::new();
        // Extra local allocations take part in every arm without requiring
        // oversubscription or a title-specific budget on the test adapter.
        let pressure = gpu.buffer(
            256 << 20,
            D3D12_HEAP_TYPE_DEFAULT,
            D3D12_RESOURCE_STATE_COPY_DEST,
        );
        let payload = gpu.buffer(
            1 << 20,
            D3D12_HEAP_TYPE_UPLOAD,
            D3D12_RESOURCE_STATE_GENERIC_READ,
        );
        let mut mapped = std::ptr::null_mut();
        unsafe {
            payload.Map(0, None, Some(&mut mapped)).unwrap();
            std::ptr::write_bytes(mapped.cast::<u8>(), 0x59, 1 << 20);
            payload.Unmap(0, None);
        }
        gpu.run(|list| unsafe {
            for offset in (0..(256u64 << 20)).step_by(1 << 20) {
                list.CopyBufferRegion(&pressure, offset, &payload, 0, 1 << 20);
            }
        });
        replay(&mut gpu, &adapter, desc, arm, true);
        replay(&mut gpu, &adapter, volume, arm, true);
        drop(pressure);
    }
}
