//! CPU table reservations plus an indexed or expanded position pass on the
//! same list. The input models the measured table count, not a capture replay.
use super::*;
use crate::heaps::{self, Kind};
use crate::host::table_page::{Page, grant};
use crate::hostmem::Pool::RayTracing;
const WORDS: usize = 16_194;
const ROOM: u64 = 4 << 20;
const MB: u64 = 1 << 20;
const FETCH: &str = r"
ByteAddressBuffer pages:register(t0);
ByteAddressBuffer ranges:register(t1);
RWByteAddressBuffer output:register(u0);
cbuffer C:register(b0){uint n;};
[numthreads(64,1,1)]
void main(uint i:SV_DispatchThreadID){
    if(i>=n)return;
    uint2 item=ranges.Load2(i*8);
    for(uint j=0;j<item.y;++j)output.Store(i*64u+j*4u,pages.Load(item.x+j*4u));
}
";

struct Tables {
    data: ID3D12Resource,
    ranges: ID3D12Resource,
    result: ID3D12Resource,
    read: ID3D12Resource,
    data_ptr: usize,
    ranges_ptr: usize,
    p: Pass,
    words: Vec<(u32, [u32; 16])>,
}

impl Tables {
    fn new(dev: &Device) -> Self {
        let bytes = WORDS as u64 * 4;
        let mut options = D3D12_FEATURE_DATA_D3D12_OPTIONS16::default();
        let supported = unsafe {
            dev.d.CheckFeatureSupport(
                D3D12_FEATURE_D3D12_OPTIONS16,
                (&raw mut options).cast(),
                size_of_val(&options) as u32,
            )
        }
        .is_ok()
            && options.GPUUploadHeapSupported.as_bool();
        let rebar = supported && std::env::var_os("SANT_FORCE_UPLOAD").is_none();
        println!("TABLEHOST rebar={rebar} supported={supported}");
        let data = if rebar {
            resource(
                &dev.d,
                ROOM,
                D3D12_HEAP_TYPE_GPU_UPLOAD,
                D3D12_RESOURCE_STATE_COMMON,
            )
        } else {
            resource(
                &dev.d,
                ROOM,
                D3D12_HEAP_TYPE_UPLOAD,
                D3D12_RESOURCE_STATE_GENERIC_READ,
            )
        };
        let ranges = resource(
            &dev.d,
            bytes * 2,
            D3D12_HEAP_TYPE_UPLOAD,
            D3D12_RESOURCE_STATE_GENERIC_READ,
        );
        let result = resource(
            &dev.d,
            bytes * 16,
            D3D12_HEAP_TYPE_DEFAULT,
            D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
        );
        let read = resource(
            &dev.d,
            bytes * 16,
            D3D12_HEAP_TYPE_READBACK,
            D3D12_RESOURCE_STATE_COPY_DEST,
        );
        let map = |b: &ID3D12Resource| unsafe {
            let mut ptr = std::ptr::null_mut();
            b.Map(0, Some(&D3D12_RANGE::default()), Some(&mut ptr))
                .unwrap();
            ptr as usize
        };
        let data_ptr = map(&data);
        let ranges_ptr = map(&ranges);
        let p = pass(
            &dev.d,
            "read descriptor table pages",
            FETCH,
            &RootShape {
                constants: 1,
                srvs: 2,
                uavs: 1,
            },
        )
        .unwrap();
        let mut words = Vec::new();

        for i in 0..WORDS {
            let len = [1, 4, 5, 12, 8, 6, 7, 16][i % 8];
            let w: [u32; 16] =
                std::array::from_fn(|j| ((i * 11 + j + 121) as u32).wrapping_mul(0x9e3779b9));

            words.push((len as u32, w));
        }
        Self {
            data,
            ranges,
            result,
            read,
            data_ptr,
            ranges_ptr,
            p,
            words,
        }
    }
    fn record(&self, dev: &Device, mode: u64, epoch: u64, busy: bool) -> (usize, u64) {
        // Stand-in for HostList::scratch_at's critical section with the real
        // page algorithm. Real mapped bytes, no title descriptor dereferences.
        let cursor = Mutex::new(0u64);
        let paged = mode != 0;
        let staged = mode == 2;
        let noise = AtomicU64::new(0);
        let mut mirror = crate::host::table_page::Writes::default();
        // Keep CPU metadata on WB memory, never interleave it with WC stores.
        let mut ranges = Vec::<[u32; 2]>::with_capacity(WORDS);
        let mut page = Page::default();
        let mut locked = 0;
        for (i, (n, w)) in self.words.iter().enumerate() {
            if staged && i % 176 == 0 {
                unsafe { mirror.flush() };
            }
            if busy && i % 2 == 0 {
                std::hint::black_box(&noise).fetch_add(1, Ordering::Relaxed);
            }
            let id = epoch * 1024 + (i / 176) as u64 + 1;
            let hit = if paged {
                page.take(id, 1, *n as usize)
            } else {
                None
            };
            let (_, offset, ptr) = hit.unwrap_or_else(|| {
                let mut current = cursor.lock().unwrap();
                let len = (*n as u64 * 4).next_multiple_of(16);
                let at = *current;
                let size = grant(len, ROOM - at, paged);
                *current += size;
                assert!(*current <= ROOM);
                locked += 1;
                let mut addr = self.data_ptr + at as usize;
                if staged {
                    addr = unsafe { mirror.reserve(addr, size) };
                }
                if paged {
                    page.remember(id, 1, 1, at, addr, *n as usize, size);
                }
                (1, at, addr as *mut u32)
            });
            unsafe {
                // Every arm and iteration changes the words, detecting stale copies.
                let fresh = w.map(|v| v ^ (epoch as u32).wrapping_mul(0x85ebca6b));
                std::ptr::copy_nonoverlapping(fresh.as_ptr(), ptr, *n as usize);
            }
            ranges.push([offset as u32, *n]);
        }
        if staged {
            unsafe { mirror.flush() };
        }
        unsafe {
            std::ptr::copy_nonoverlapping(ranges.as_ptr(), self.ranges_ptr as *mut [u32; 2], WORDS);
        }
        dev.bind(&self.p);
        unsafe {
            dev.list.SetComputeRoot32BitConstant(0, WORDS as u32, 0);
            dev.list
                .SetComputeRootShaderResourceView(1, self.data.GetGPUVirtualAddress());
            dev.list
                .SetComputeRootShaderResourceView(2, self.ranges.GetGPUVirtualAddress());
            dev.list
                .SetComputeRootUnorderedAccessView(3, self.result.GetGPUVirtualAddress());
            dev.list.Dispatch((WORDS as u32).div_ceil(64), 1, 1);
            dev.list.ResourceBarrier(&[transition(
                &self.result,
                D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
            )]);
            dev.list.CopyResource(&self.read, &self.result);
            dev.list.ResourceBarrier(&[transition(
                &self.result,
                D3D12_RESOURCE_STATE_COPY_SOURCE,
                D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
            )]);
        }
        (locked, cursor.into_inner().unwrap())
    }
    fn check(&self, epoch: u64) {
        unsafe {
            let mut ptr = std::ptr::null_mut();
            self.read.Map(0, None, Some(&mut ptr)).unwrap();
            let data = std::slice::from_raw_parts(ptr.cast::<u32>(), WORDS * 16);
            for (row, (n, w)) in data.chunks_exact(16).zip(&self.words) {
                let fresh = w.map(|v| v ^ (epoch as u32).wrapping_mul(0x85ebca6b));
                assert_eq!(&row[..*n as usize], &fresh[..*n as usize]);
            }
            self.read.Unmap(0, Some(&D3D12_RANGE::default()));
        }
    }
}

#[test]
#[ignore = "independent D3D12 composition"]
fn d3d_composed() {
    let mut dev = Device::new();
    let t = Tables::new(&dev);
    let n = 4096u32;
    let v = 2500u32;
    let geos = 128u32;
    let mut raw = Vec::new();
    let mut descs = Vec::new();
    for j in 0..geos {
        let vb = raw.len() as u64 * 4;
        for i in 0..v {
            raw.extend([i + j * 3 + 1, i * 7 + 100, i * 123 + 3, 0].map(|x| (x as f32).to_bits()));
        }
        let ib = raw.len() as u64 * 4;
        raw.extend((0..n * 3).map(|x| (x * 47) % v));
        descs.push(desc(v, n, 6, ib, vb, 0, true));
    }
    let input = dev.upload(&raw);
    drop(raw);
    let gpu = unsafe { input.GetGPUVirtualAddress() };
    for g in &mut descs {
        unsafe {
            g.Anonymous.Triangles.VertexBuffer.StartAddress += gpu;
            g.Anonymous.Triangles.IndexBuffer += gpu;
        }
    }
    let writers = [TRIANGLES, INDEXED].map(|s| pass(&dev.d, "writer", s, &TRIANGLES_ROOT).unwrap());
    let readers = [false, true].map(|on| reader(&dev.d, on));
    // Keep long-lived tile leases across scratch retirements. Mapping and
    // unmapping data integrity are exercised by heaps::replay separately.
    let mut pins = Vec::new();
    let mut tmp = Vec::new();
    let placed = |d: &ID3D12Device, bytes| {
        heaps::buffer(
            d,
            Kind::Card,
            RayTracing,
            bytes,
            D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
            D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS,
        )
        .unwrap()
    };
    for _ in 0..24 {
        tmp.push(placed(&dev.d, 15 * MB));
        pins.push(heaps::tiles(&dev.d, Kind::Card, RayTracing, MB).unwrap());
    }
    drop(tmp);
    let req = geos * n / 32;
    let bytes = u64::from(req) * 36;
    let back = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let mut oracle = None;
    println!("COMBMODE {:?}", std::env::var("LARP_CARD_HEAPS"));
    let busy = std::env::var_os("SANT_INTERLEAVE").is_some();
    println!("WORK busy={busy}");
    for k in 0..=18 {
        // Rotate arms and reverse each repeat. Each begins after the prior fence.
        for i in 0..6 {
            let arm = (k / 2 + if k % 2 == 0 { i } else { 5 - i }) % 6;
            let indexed = arm & 1 != 0;
            let mode = arm / 2;
            let tic = Instant::now();
            let (len, _, used) = production_plan(&descs, indexed);
            assert_eq!(indexed, used);
            let pool = placed(&dev.d, len.next_multiple_of(16));
            let result = placed(&dev.d, bytes);
            let created = tic.elapsed().as_secs_f64() * 1e6;
            let (locked, used) = t.record(&dev, mode, k * 6 + i, busy);
            let table_us = tic.elapsed().as_secs_f64() * 1e6 - created;
            dev.stamp(0);
            dev.bind(&writers[indexed as usize]);
            let out = unsafe { pool.GetGPUVirtualAddress() };
            record_positions(&dev.list, out, 0, len, &descs, indexed, &mut None);
            unsafe {
                dev.list.ResourceBarrier(&[uav_barrier()]);
            }
            dev.bind(&readers[indexed as usize]);
            unsafe {
                let c = [0u32, geos, n, req];
                dev.list
                    .SetComputeRoot32BitConstants(0, 4, c.as_ptr().cast(), 0);
                dev.list.SetComputeRootUnorderedAccessView(1, out);
                dev.list
                    .SetComputeRootUnorderedAccessView(2, result.GetGPUVirtualAddress());
                dev.list.Dispatch(req.div_ceil(64), 1, 1);
                dev.list.ResourceBarrier(&[transition(
                    &result,
                    D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                    D3D12_RESOURCE_STATE_COPY_SOURCE,
                )]);
                dev.stamp(1);
                dev.list.CopyResource(&back, &result);
            }
            let cpu = tic.elapsed().as_secs_f64() * 1e6;
            let times = dev.run(2);
            let wall = tic.elapsed().as_secs_f64() * 1e6;
            let [local, shared] = dev.mem();
            t.check(k * 6 + i);
            unsafe {
                let mut ptr = std::ptr::null_mut();
                back.Map(0, None, Some(&mut ptr)).unwrap();
                let hash = blake3::hash(std::slice::from_raw_parts(ptr.cast(), bytes as usize));
                back.Unmap(0, Some(&D3D12_RANGE::default()));
                assert_eq!(*oracle.get_or_insert(hash), hash);
                if k > 0 {
                    println!(
                        "COMBROW {k} {arm} {created:.3} {table_us:.3} {locked} {used} {cpu:.3} {:.3} {wall:.3} {local} {shared} {hash}",
                        times[0]
                    );
                }
            }
        }
    }
    assert_eq!(heaps::counts()[2], 0);
}
