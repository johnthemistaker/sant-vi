//! No host(), title loaders, NVAPI or window. Standalone D3D12 device and private resources.
use super::*;
use std::time::{Duration, Instant};
use windows::Win32::Graphics::{Direct3D::D3D_FEATURE_LEVEL_12_0, Dxgi::*};

pub(crate) struct Device {
    pub d: ID3D12Device,
    pub q: ID3D12CommandQueue,
    pub list: ID3D12GraphicsCommandList,
    alloc: ID3D12CommandAllocator,
    pub fence: ID3D12Fence,
    value: u64,
    query: ID3D12QueryHeap,
    ticks: ID3D12Resource,
    adapter: IDXGIAdapter3,
    frequency: u64,
}

pub(crate) fn resource(
    d: &ID3D12Device,
    n: u64,
    kind: D3D12_HEAP_TYPE,
    state: D3D12_RESOURCE_STATES,
) -> ID3D12Resource {
    let heap = D3D12_HEAP_PROPERTIES {
        Type: kind,
        ..Default::default()
    };
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: n,
        Height: 1,
        DepthOrArraySize: 1,
        MipLevels: 1,
        SampleDesc: DXGI_SAMPLE_DESC {
            Count: 1,
            Quality: 0,
        },
        Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
        Flags: if kind == D3D12_HEAP_TYPE_DEFAULT {
            D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS
        } else {
            D3D12_RESOURCE_FLAG_NONE
        },
        ..Default::default()
    };
    let mut out = None;
    unsafe {
        d.CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, state, None, &mut out)
            .unwrap();
    }
    out.unwrap()
}

impl Device {
    pub fn new() -> Self {
        unsafe {
            let mut d: Option<ID3D12Device> = None;
            D3D12CreateDevice(None, D3D_FEATURE_LEVEL_12_0, &mut d).unwrap();
            let d = d.unwrap();
            let factory: IDXGIFactory4 = CreateDXGIFactory2(DXGI_CREATE_FACTORY_FLAGS(0)).unwrap();
            let adapter: IDXGIAdapter3 = factory.EnumAdapterByLuid(d.GetAdapterLuid()).unwrap();
            let name = String::from_utf16_lossy(&adapter.GetDesc1().unwrap().Description);
            println!("ADAPTER {}", name.trim_end_matches('\0'));
            assert!(name.contains("5060 Ti"));
            let q: ID3D12CommandQueue = d
                .CreateCommandQueue(&D3D12_COMMAND_QUEUE_DESC::default())
                .unwrap();
            let alloc = d
                .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
                .unwrap();
            let list = d
                .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &alloc, None)
                .unwrap();
            let fence = d.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
            let mut query = None;
            d.CreateQueryHeap(
                &D3D12_QUERY_HEAP_DESC {
                    Type: D3D12_QUERY_HEAP_TYPE_TIMESTAMP,
                    Count: 32,
                    NodeMask: 0,
                },
                &mut query,
            )
            .unwrap();
            let ticks = resource(
                &d,
                256,
                D3D12_HEAP_TYPE_READBACK,
                D3D12_RESOURCE_STATE_COPY_DEST,
            );
            let frequency = q.GetTimestampFrequency().unwrap();
            assert!(frequency > 0);
            Self {
                d,
                q,
                list,
                alloc,
                fence,
                value: 0,
                query: query.unwrap(),
                ticks,
                adapter,
                frequency,
            }
        }
    }
    pub fn mem(&self) -> [u64; 2] {
        [
            DXGI_MEMORY_SEGMENT_GROUP_LOCAL,
            DXGI_MEMORY_SEGMENT_GROUP_NON_LOCAL,
        ]
        .map(|seg| {
            let mut info = DXGI_QUERY_VIDEO_MEMORY_INFO::default();
            unsafe {
                self.adapter
                    .QueryVideoMemoryInfo(0, seg, &mut info)
                    .unwrap();
            }
            info.CurrentUsage
        })
    }
    pub fn stamp(&self, i: u32) {
        unsafe {
            self.list
                .EndQuery(&self.query, D3D12_QUERY_TYPE_TIMESTAMP, i)
        }
    }
    fn bind(&self, p: &Pass) {
        unsafe {
            self.list.SetComputeRootSignature(&p.root);
            self.list.SetPipelineState(&p.pso);
        }
    }
    pub fn run(&mut self, n: u32) -> Vec<f64> {
        let now = Instant::now();
        unsafe {
            if n > 0 {
                self.list.ResolveQueryData(
                    &self.query,
                    D3D12_QUERY_TYPE_TIMESTAMP,
                    0,
                    n,
                    &self.ticks,
                    0,
                );
            }
            self.list.Close().unwrap();
            self.q
                .ExecuteCommandLists(&[Some(self.list.cast().unwrap())]);
            self.value += 1;
            self.q.Signal(&self.fence, self.value).unwrap();
            while self.fence.GetCompletedValue() < self.value {
                assert!(now.elapsed() < Duration::from_secs(40));
                std::thread::yield_now();
            }
            assert_eq!(self.fence.GetCompletedValue(), self.value);
            self.alloc.Reset().unwrap();
            self.list.Reset(&self.alloc, None).unwrap();
            if n == 0 {
                return vec![];
            }
            let mut ptr = std::ptr::null_mut();
            self.ticks.Map(0, None, Some(&mut ptr)).unwrap();
            let data = std::slice::from_raw_parts(ptr.cast::<u64>(), n as usize);
            let times = data
                .windows(2)
                .map(|v| v[1].checked_sub(v[0]).unwrap() as f64 * 1e6 / self.frequency as f64)
                .collect();
            self.ticks.Unmap(0, Some(&D3D12_RANGE::default()));
            times
        }
    }
    fn upload(&mut self, data: &[u32]) -> ID3D12Resource {
        let n = std::mem::size_of_val(data) as u64;
        let up = resource(
            &self.d,
            n,
            D3D12_HEAP_TYPE_UPLOAD,
            D3D12_RESOURCE_STATE_GENERIC_READ,
        );
        let out = resource(
            &self.d,
            n,
            D3D12_HEAP_TYPE_DEFAULT,
            D3D12_RESOURCE_STATE_COPY_DEST,
        );
        unsafe {
            let mut ptr = std::ptr::null_mut();
            up.Map(0, Some(&D3D12_RANGE::default()), Some(&mut ptr))
                .unwrap();
            std::ptr::copy_nonoverlapping(data.as_ptr(), ptr.cast(), data.len());
            up.Unmap(0, None);
            self.list.CopyResource(&out, &up);
            self.list.ResourceBarrier(&[transition(
                &out,
                D3D12_RESOURCE_STATE_COPY_DEST,
                D3D12_RESOURCE_STATE_NON_PIXEL_SHADER_RESOURCE,
            )]);
        }
        self.run(0);
        out
    }
}

fn desc(
    v: u32,
    n: u32,
    fmt: u32,
    ib: u64,
    vb: u64,
    tf: u64,
    wide: bool,
) -> D3D12_RAYTRACING_GEOMETRY_DESC {
    D3D12_RAYTRACING_GEOMETRY_DESC {
        Type: D3D12_RAYTRACING_GEOMETRY_TYPE_TRIANGLES,
        Anonymous: D3D12_RAYTRACING_GEOMETRY_DESC_0 {
            Triangles: D3D12_RAYTRACING_GEOMETRY_TRIANGLES_DESC {
                VertexCount: v,
                IndexCount: n * 3,
                IndexFormat: if wide {
                    DXGI_FORMAT_R32_UINT
                } else {
                    DXGI_FORMAT_R16_UINT
                },
                VertexFormat: DXGI_FORMAT(fmt as i32),
                IndexBuffer: ib,
                VertexBuffer: D3D12_GPU_VIRTUAL_ADDRESS_AND_STRIDE {
                    StartAddress: vb,
                    StrideInBytes: 16,
                },
                Transform3x4: tf,
            },
        },
        ..Default::default()
    }
}
#[test]
fn layout_limits() {
    let plan = |v, n| copy_plan(&[desc(v, n, 6, 16, 16, 0, false)], true);
    assert_eq!(
        production_plan(&[desc(80, 128, 6, 16, 16, 0, false)], true),
        (4620, 128, false)
    );
    assert!(production_plan(&[desc(320, 512, 6, 16, 16, 0, false)], true).2);
    assert_eq!(plan(0, 0), (12, 0, false));
    assert!(plan(65536, 65535).2);
    assert!(!plan(65537, 65535).2);
    assert!(!plan(300, 65536).2);
    assert!(!plan(300, 100).2);
    assert!(!copy_plan(&[desc(50, 100, 6, 0, 16, 0, true)], true).2);
    assert!(!copy_plan(&[desc(50, 100, 6, 16, 16, 0, true)], false).2);
    assert_eq!(plan(50, 100), (1412, 100, true));
    assert_eq!(position_groups(65535, 65536, true), 1024);
    assert_eq!(position_groups(0, 65536, true), 1);
    assert_eq!(position_groups(65, 300, false), 2);
}

const LEGACY: &str = r"
uint rt_triangle(uint copy,uint g,uint p){
    if(copy==RT_NONE)return RT_NONE;
    uint n=rt_pool.Load(copy);
    if(g>=n)return RT_NONE;
    uint2 f=rt_pool.Load2(copy+4+4*g);
    return p>=f.y-f.x?RT_NONE:copy+4*(n+2)+36*(f.x+p);
}
uint3 rt_vertices(uint at){return at+uint3(0,12,24);}
";
const READER: &str = include_str!("../../../../shaders/replace/rt_positions.hlsli");
fn reader(d: &ID3D12Device, dual: bool) -> Pass {
    let src=[r"
#define RT_NONE 0xffffffffu
RWByteAddressBuffer rt_pool:register(u0);
RWByteAddressBuffer result:register(u1);
cbuffer C:register(b0){uint start;uint geos;uint n;uint requests;};
",if dual{READER}else{LEGACY},r"
[numthreads(64,1,1)]
void main(uint i:SV_DispatchThreadID){
    if(i>=requests)return;
    uint g=i/n, p=i%n;
    uint a=rt_triangle(start,g,p);
    if(a==RT_NONE){result.Store3(i*36,uint3(13,17,19));result.Store3(i*36+12,uint3(23,29,31));result.Store3(i*36+24,uint3(37,41,43));return;}
    uint3 at=rt_vertices(a);
    result.Store3(i*36,rt_pool.Load3(at.x));
    result.Store3(i*36+12,rt_pool.Load3(at.y));
    result.Store3(i*36+24,rt_pool.Load3(at.z));
}
"].concat();
    pass(
        d,
        "reader",
        &src,
        &RootShape {
            constants: 4,
            srvs: 0,
            uavs: 2,
        },
    )
    .unwrap()
}

fn case(dev: &mut Device, label: &str, geos: u32, n: u32, v: u32, check: bool, rounds: usize) {
    let mut data = Vec::<u32>::new();
    let mut descs = vec![];
    let mut expected = vec![];
    for g in 0..geos {
        let wide = g % 2 == 1;
        let fmt = if check {
            [6, 10, 34, 13, 37, 11, 35, 24, 28, 31, 49, 51][(g / 2 % 12) as usize]
        } else {
            6
        };
        let xf = if check { (g / 24) % 2 == 1 } else { g % 3 != 0 };
        let tf = data.len() as u64 * 4;
        data.extend(
            [
                1.125f32, -0.137, 0.375, 4.7, 0.0, 0.875, 1.5, -10.25, 0.3125, 0.7, 0.0625, 3.142,
            ]
            .map(f32::to_bits),
        );
        data.push(0);
        let vb = data.len() as u64 * 4;
        for i in 0..v {
            let x = (i + g * 17) as f32;
            data.extend([x * 0.113 - 7.2, 2.1 - x * 0.79, x * 0.00117 + 5., 1.].map(f32::to_bits));
        }
        let ib = data.len() as u64 * 4;
        let mut idx = Vec::new();
        for j in 0..n * 3 {
            let i = if check && j % 83 == 0 {
                if wide { u32::MAX } else { 65535 }
            } else {
                (j.wrapping_mul(37) ^ (j >> 4)) % v
            };
            if g == 0 {
                let at = (vb / 4) as usize + 4 * (i.min(v - 1) as usize);
                expected.extend_from_slice(&data[at..at + 3]);
            }
            idx.push(i)
        }
        if wide {
            data.extend(idx);
        } else {
            idx.push(0);
            data.extend(idx.chunks_exact(2).map(|t| t[0] | (t[1] << 16)));
        }
        data.resize(data.len().next_multiple_of(4), 0);
        descs.push(desc(v, n, fmt, ib, vb, if xf { tf } else { 0 }, wide));
    }
    if check {
        descs.push(desc(0, 0, 6, 0, 0, 0, false));
    }
    let input = dev.upload(&data);
    drop(data);
    let base = unsafe { input.GetGPUVirtualAddress() };
    for g in &mut descs {
        unsafe {
            let t = &mut g.Anonymous.Triangles;
            if t.VertexCount != 0 {
                t.IndexBuffer += base;
                t.VertexBuffer.StartAddress += base;
                if t.Transform3x4 != 0 {
                    t.Transform3x4 += base;
                }
            }
        }
    }
    let total = geos * n;
    let requests = if label == "all" {
        total
    } else if check {
        total + 2 * n
    } else {
        (total / 64).max(1)
    };
    assert!(requests <= 65535 * 64);
    let bytes = u64::from(requests) * 36;
    let result = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_DEFAULT,
        D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
    );
    let back = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_READBACK,
        D3D12_RESOURCE_STATE_COPY_DEST,
    );
    let writers =
        [TRIANGLES, INDEXED].map(|s| pass(&dev.d, "positions test", s, &TRIANGLES_ROOT).unwrap());
    let readers = [false, true].map(|dual| reader(&dev.d, dual));
    let poison = resource(
        &dev.d,
        bytes,
        D3D12_HEAP_TYPE_DEFAULT,
        D3D12_RESOURCE_STATE_COPY_SOURCE,
    );
    let mut oracle = None;
    let mut pools = Vec::new();
    for indexed in [false, true] {
        let (len, tri, used) = copy_plan(&descs, indexed);
        assert_eq!(used, indexed);
        assert_eq!(tri, u64::from(total));
        let bytes = len.next_multiple_of(16);
        let pool = resource(
            &dev.d,
            bytes + 512,
            D3D12_HEAP_TYPE_DEFAULT,
            D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
        );
        pools.push((pool, bytes));
    }
    for k in 0..=rounds {
        let arms = if k % 2 == 0 { [0, 1, 2] } else { [2, 1, 0] };
        for arm in arms {
            let indexed = arm == 2;
            let (pool, len) = &pools[indexed as usize];
            let gpu = unsafe { pool.GetGPUVirtualAddress() };
            let offset = if k % 2 == 0 { 256 } else { 512 };
            // Never let a missing reader dispatch inherit the previous arm's result.
            unsafe {
                dev.list.ResourceBarrier(&[transition(
                    &result,
                    D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                    D3D12_RESOURCE_STATE_COPY_DEST,
                )]);
                dev.list.CopyResource(&result, &poison);
                dev.list.ResourceBarrier(&[transition(
                    &result,
                    D3D12_RESOURCE_STATE_COPY_DEST,
                    D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                )]);
            }
            let tick = Instant::now();
            dev.stamp(0);
            let plan = copy_plan(&descs, indexed);
            dev.bind(&writers[indexed as usize]);
            let count = record_positions(&dev.list, gpu, offset, *len, &descs, plan.2, &mut None);
            assert_eq!(count, total);
            unsafe {
                dev.list.ResourceBarrier(&[uav_barrier()]);
            }
            dev.stamp(1);
            dev.bind(&readers[usize::from(arm != 0)]);
            unsafe {
                let c = [offset as u32, geos, n, requests];
                dev.list
                    .SetComputeRoot32BitConstants(0, 4, c.as_ptr().cast(), 0);
                dev.list.SetComputeRootUnorderedAccessView(1, gpu);
                dev.list
                    .SetComputeRootUnorderedAccessView(2, result.GetGPUVirtualAddress());
                dev.list.Dispatch(requests.div_ceil(64), 1, 1);
                dev.list.ResourceBarrier(&[uav_barrier()]);
                dev.stamp(2);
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
            let cpu = tick.elapsed().as_secs_f64() * 1e6;
            let times = dev.run(3);
            let wall = tick.elapsed().as_secs_f64() * 1e6;
            let got = unsafe {
                let mut ptr = std::ptr::null_mut();
                back.Map(0, None, Some(&mut ptr)).unwrap();
                let slice = std::slice::from_raw_parts(ptr.cast::<u32>(), requests as usize * 9);
                if check {
                    assert_eq!(&slice[..expected.len()], &expected);
                    for p in slice[total as usize * 9..].chunks_exact(9) {
                        assert_eq!(p, &[13, 17, 19, 23, 29, 31, 37, 41, 43]);
                    }
                }
                let hash = blake3::hash(std::slice::from_raw_parts(ptr.cast(), bytes as usize));
                back.Unmap(0, Some(&D3D12_RANGE::default()));
                hash
            };
            assert_eq!(got, *oracle.get_or_insert(got), "case {label}, arm {arm}");
            if k != 0 {
                println!(
                    "RTROW {label} {k} {arm} {total} {requests} {len} {cpu:.3} {:.3} {:.3} {wall:.3} {got}",
                    times[0], times[1]
                );
            }
        }
    }
}

#[test]
#[ignore = "standalone D3D12, synthetic inputs, requires the dedicated GPU"]
fn d3d_positions() {
    let mut dev = Device::new();
    println!("MEM {:?}", dev.mem());
    case(&mut dev, "formats", 48, 131, 81, true, 2);
    case(&mut dev, "limit", 2, 65535, 65536, true, 2);
    case(&mut dev, "small", 1024, 128, 80, false, 24);
    for n in [256, 512, 1024, 2048] {
        case(&mut dev, &format!("geo{n}"), 512, n, n * 5 / 8, false, 16);
    }
    case(&mut dev, "dense", 128, 8192, 4750, false, 24);
    case(&mut dev, "all", 64, 4096, 2500, false, 12);
    case(&mut dev, "large", 32, 32768, 17000, false, 24);
    println!("MEM {:?}", dev.mem());
}
