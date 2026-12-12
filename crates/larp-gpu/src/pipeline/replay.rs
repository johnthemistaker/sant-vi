//! Standalone, ignored tests only. No game, window, host initialization,
//! profile setup, title shader, swap chain or external pipeline cache.
use super::{
    Shader, blobs,
    host::{HostPipeline, RectMode},
    make::{self, Pending},
};
use std::{
    collections::HashSet,
    fs,
    path::PathBuf,
    sync::{
        Arc, OnceLock,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
    time::{Duration, Instant},
};
use windows::{
    Win32::Graphics::{
        Direct3D::{
            D3D_FEATURE_LEVEL_12_0, D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST, Fxc::D3DCompile, ID3DBlob,
        },
        Direct3D12::*,
        Dxgi::{Common::*, *},
    },
    core::{Interface, s},
};

pub(crate) static CATALOG: OnceLock<usize> = OnceLock::new();
pub(crate) fn isolated() -> bool {
    CATALOG.get().is_some() || standalone()
}

fn dir() -> PathBuf {
    std::env::var_os("SANT_FIXTURE").unwrap().into()
}
fn param(k: &str, d: usize) -> usize {
    std::env::var(k).map_or(d, |v| v.parse().unwrap())
}

#[test]
#[ignore = "only reads a private copy of creation metadata"]
fn catalog() {
    CATALOG.set(param("SANT_FORMAT_MASK", 7)).unwrap();
    let root = dir();
    use std::io::Write;
    let mut states = (param("SANT_STATES", 0) != 0)
        .then(|| std::io::BufWriter::new(fs::File::create(root.join("states.tsv")).unwrap()));
    blobs::use_pipeline_cache(root.clone());
    let began = Instant::now();
    let list = super::created::list();
    let mut out = String::new();
    let mut keys = HashSet::new();
    for r in &list {
        let k = r.key();
        if let Some(writer) = states.as_mut()
            && let Some(g) = r.graphics()
        {
            let programs = r
                .shaders
                .iter()
                .map(|(s, h)| format!("{s}:{h}"))
                .collect::<Vec<_>>()
                .join(",");
            writeln!(writer, "{k}\t{programs}\t{}", g.describe()).unwrap();
        }
        if keys.insert(k.clone()) {
            let ty = if matches!(&r.shaders[..], [("compute", _)]) {
                "C"
            } else {
                "G"
            };
            out += &format!(
                "{k} {ty} {}\n",
                r.shaders
                    .iter()
                    .map(|(_, h)| h.as_str())
                    .collect::<Vec<_>>()
                    .join(",")
            );
        }
    }
    println!(
        "records={} distinct={} parse_ms={}",
        list.len(),
        keys.len(),
        began.elapsed().as_millis()
    );
    assert!(keys.len() > 50000);
    fs::write(root.join("catalog.tsv"), out).unwrap();
    // Portable demand votes only. Earlier snapshot is a prefix of the later
    // one, so they cannot be treated as independent validation folds.
    for prefix in ["capture", "later"] {
        let read = |kind| fs::read_to_string(root.join(format!("{prefix}-{kind}.txt"))).unwrap();
        let cs = read("dispatched");
        let gs = read("drawn");
        let mut a = cs.lines();
        let mut b = gs.lines();
        let mut ids = Vec::new();
        for _ in 0..cs.lines().count().max(gs.lines().count()) {
            for k in [a.next(), b.next()].into_iter().flatten() {
                if keys.contains(k) {
                    ids.push(k.to_owned());
                }
            }
        }
        assert!(ids.len() <= 4096);
        println!("{} intersection={}", prefix, ids.len());
        fs::write(root.join(format!("{prefix}-seed.txt")), seed(&ids)).unwrap();
    }
}

#[test]
#[ignore = "offline CPU only, compiles synthetic SM5 inputs, never creates a device"]
fn inputs() {
    let n = param("SANT_N", 48) + param("SANT_WASTE", 6);
    let salt = param("SANT_SALT", 12345) as u32;
    let rounds = param("SANT_ROUNDS", 96);
    let dest = dir();
    fs::create_dir_all(&dest).unwrap();
    // Bounded; no PSO requests or cache priming.
    std::thread::scope(|scope| {
        for worker in 0..4 {
            let root = &dest;
            scope.spawn(move || {
                for i in (worker..n).step_by(4) {
                    let compute = i % 2 == 0;
                    let src = source(i as u32, compute, salt, rounds);
                    let b = code(&src, if compute { "compute" } else { "graphics" });
                    fs::write(root.join(format!("{i}.bin")), b).unwrap();
                }
            });
        }
    });
}
static ADAPTER: OnceLock<IDXGIAdapter3> = OnceLock::new();
static BYTECODE: OnceLock<Vec<Vec<u8>>> = OnceLock::new();
static DRIVER: AtomicU64 = AtomicU64::new(0);
static FRONT: AtomicU64 = AtomicU64::new(0);
struct Fixture {
    device: ID3D12Device,
    root: ID3D12RootSignature,
    vs: Vec<u8>,
    salt: u32,
    rounds: usize,
    faults: AtomicU64,
    calls: AtomicU64,
    work: AtomicU64,
    started: AtomicU64,
}
static FIX: OnceLock<Fixture> = OnceLock::new();
static HEART: AtomicU64 = AtomicU64::new(0);

fn code(src: &str, kind: &str) -> Vec<u8> {
    let mut bytecode: Option<ID3DBlob> = None;
    let mut errors: Option<ID3DBlob> = None;
    let profile = match kind {
        "compute" => s!("cs_5_1"),
        "vertex" => s!("vs_5_1"),
        _ => s!("ps_5_1"),
    };
    // SAFETY: source and outputs live through compilation and the copy.
    unsafe {
        let result = D3DCompile(
            src.as_ptr().cast(),
            src.len(),
            s!("standalone"),
            None,
            None,
            s!("main"),
            profile,
            0,
            0,
            &mut bytecode,
            Some(&mut errors),
        );
        if let Some(e) = errors {
            let text =
                std::slice::from_raw_parts(e.GetBufferPointer().cast::<u8>(), e.GetBufferSize());
            eprintln!("{}", String::from_utf8_lossy(text));
        }
        result.unwrap();
        let b = bytecode.unwrap();
        std::slice::from_raw_parts(b.GetBufferPointer().cast(), b.GetBufferSize()).to_vec()
    }
}
fn bytes(b: &[u8]) -> D3D12_SHADER_BYTECODE {
    D3D12_SHADER_BYTECODE {
        pShaderBytecode: b.as_ptr().cast(),
        BytecodeLength: b.len(),
    }
}
fn reference(i: u32, x: u32, salt: u32, rounds: usize) -> u32 {
    let mut v = x ^ salt.wrapping_add(i * 1237);
    for k in 0..rounds as u32 {
        v = (v ^ (v >> 13))
            .wrapping_mul(1664525)
            .wrapping_add(k + 1013904223);
    }
    v
}
fn source(i: u32, compute: bool, salt: u32, rounds: usize) -> String {
    let entry = if compute {
        "[numthreads(1,1,1)] void main()"
    } else {
        "void main(float4 p:SV_Position)"
    };
    format!(
        "cbuffer Input:register(b0){{uint x;}};RWByteAddressBuffer dst:register(u0);{entry}{{uint v=x^{}u;[unroll] for(uint k=0;k<{}u;k++){{v=(v^(v>>13))*1664525u+k+1013904223u;}}dst.Store(x*4,v);}}",
        salt.wrapping_add(i * 1237),
        rounds
    )
}
fn fixture(salt: u32, rounds: usize) -> Fixture {
    // SAFETY: all pointers describe the local parameter array and the live serialized blob.
    unsafe {
        let mut d: Option<ID3D12Device> = None;
        D3D12CreateDevice(None, D3D_FEATURE_LEVEL_12_0, &mut d).unwrap();
        let device = d.unwrap();
        let params = [
            D3D12_ROOT_PARAMETER {
                ParameterType: D3D12_ROOT_PARAMETER_TYPE_32BIT_CONSTANTS,
                Anonymous: D3D12_ROOT_PARAMETER_0 {
                    Constants: D3D12_ROOT_CONSTANTS {
                        Num32BitValues: 1,
                        ..Default::default()
                    },
                },
                ..Default::default()
            },
            D3D12_ROOT_PARAMETER {
                ParameterType: D3D12_ROOT_PARAMETER_TYPE_UAV,
                Anonymous: D3D12_ROOT_PARAMETER_0 {
                    Descriptor: D3D12_ROOT_DESCRIPTOR::default(),
                },
                ..Default::default()
            },
        ];
        let desc = D3D12_ROOT_SIGNATURE_DESC {
            NumParameters: 2,
            pParameters: params.as_ptr(),
            ..Default::default()
        };
        let mut b = None;
        D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &mut b, None).unwrap();
        let b = b.unwrap();
        let root = device
            .CreateRootSignature(
                0,
                std::slice::from_raw_parts(b.GetBufferPointer().cast(), b.GetBufferSize()),
            )
            .unwrap();
        let vs = code(
            "float4 main(uint i:SV_VertexID):SV_Position{return float4(i==1?3:-1,i==2?3:-1,0,1);}",
            "vertex",
        );
        Fixture {
            device,
            root,
            vs,
            salt,
            rounds,
            faults: AtomicU64::new(0),
            calls: AtomicU64::new(0),
            work: AtomicU64::new(0),
            started: AtomicU64::new(0),
        }
    }
}
static AFTER_FILL: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
pub(super) fn memory_for_probe() -> Option<crate::cardmem::Figures> {
    let stage = AFTER_FILL.load(Relaxed);
    if stage == 3 {
        return None;
    }
    if stage != 0 {
        let used = match stage {
            2 => 7 << 30,
            4 => (7 << 30) - (128 << 20),
            _ => 8 << 30,
        };
        return Some(crate::cardmem::Figures { used, budget: 7 << 30, system: 8 << 30 });
    }
    if param("SANT_PRESSURE", 0) > 0 {
        return None;
    }
    // Test device only. The title host and its driver profile are never initialized.
    let [used, _, budget] = memory(ADAPTER.get()?);
    Some(crate::cardmem::Figures {
        used,
        budget,
        system: budget,
    })
}

pub(super) fn standalone() -> bool {
    FIX.get().is_some()
}
pub(super) fn build(s: &Shader) -> Option<HostPipeline> {
    let f = FIX.get().unwrap();
    let i = u32::from_le_bytes(s.container[..4].try_into().unwrap());
    let compute = s.stage == "compute";
    let kind = if compute { "compute" } else { "graphics" };
    let src = source(i, compute, f.salt, f.rounds);
    let name = blobs::name(kind, b"standalone-v1", &[src.as_bytes()], "");
    let began = Instant::now();
    // Synthetic FXC source replaces the title's shader front end. The real
    // PSO blob and driver path runs on a dedicated device.
    let pso = blobs::pipeline(&name, kind, |cached| {
        f.started.fetch_add(1, Relaxed);
        if cached.is_some() && i == 0 && param("SANT_REJECT", 0) > 0 {
            return Err(windows::core::Error::from(
                windows::Win32::Foundation::E_INVALIDARG,
            ));
        }
        if i == 0 && param("SANT_FAULT", 0) != 0 && f.faults.fetch_add(1, Relaxed) == 0 {
            std::thread::sleep(Duration::from_millis(65));
            return Err(windows::core::Error::from(
                windows::Win32::Foundation::E_FAIL,
            ));
        }
        let prep = Instant::now();
        let compiled;
        let b = if let Some(inputs) = BYTECODE.get() {
            &inputs[i as usize]
        } else {
            compiled = code(&src, kind);
            &compiled
        };
        FRONT.fetch_add(prep.elapsed().as_micros() as u64, Relaxed);
        struct Measure(Instant);
        impl Drop for Measure {
            fn drop(&mut self) {
                DRIVER.fetch_add(self.0.elapsed().as_micros() as u64, Relaxed);
            }
        }
        let _measure = Measure(Instant::now());
        let blob = cached.map_or_else(D3D12_CACHED_PIPELINE_STATE::default, |c| {
            D3D12_CACHED_PIPELINE_STATE {
                pCachedBlob: c.as_ptr().cast(),
                CachedBlobSizeInBytes: c.len(),
            }
        });
        // SAFETY: only borrow the root in ManuallyDrop fields. All pointers
        // remain valid through the synchronous calls.
        unsafe {
            if compute {
                let d = D3D12_COMPUTE_PIPELINE_STATE_DESC {
                    pRootSignature: std::mem::transmute_copy(&f.root),
                    CS: bytes(&b),
                    CachedPSO: blob,
                    ..Default::default()
                };
                f.device.CreateComputePipelineState(&d)
            } else {
                let d = D3D12_GRAPHICS_PIPELINE_STATE_DESC {
                    pRootSignature: std::mem::transmute_copy(&f.root),
                    VS: bytes(&f.vs),
                    PS: bytes(&b),
                    CachedPSO: blob,
                    RasterizerState: D3D12_RASTERIZER_DESC {
                        FillMode: D3D12_FILL_MODE_SOLID,
                        CullMode: D3D12_CULL_MODE_NONE,
                        DepthClipEnable: true.into(),
                        ..Default::default()
                    },
                    PrimitiveTopologyType: D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE,
                    SampleMask: u32::MAX,
                    SampleDesc: DXGI_SAMPLE_DESC {
                        Count: 1,
                        Quality: 0,
                    },
                    ..Default::default()
                };
                f.device.CreateGraphicsPipelineState(&d)
            }
        }
    })
    .ok()?;
    f.calls.fetch_add(1, Relaxed);
    f.work
        .fetch_add(began.elapsed().as_micros() as u64, Relaxed);
    Some(HostPipeline {
        compute,
        mesh: false,
        pso,
        root: f.root.clone(),
        pso_unk: None,
        root_unk: None,
        stages: vec![],
        slots: 0,
        inputs: Arc::from([]),
        input_ranges: [(0, 0); 32],
        rects: RectMode::None,
        name: s.hash.clone().into(),
        state: String::new(),
        samples: 1,
        sample_mask: u32::MAX,
        quad_stage: false,
        card_name: OnceLock::new(),
        group_base: None,
    })
}
fn pending(i: usize) -> Pending {
    let bytecode = (i as u32).to_le_bytes().to_vec();
    let hash = blake3::hash(&bytecode).to_hex()[..16].to_owned();
    Pending::new(
        vec![Arc::new(Shader {
            stage: if i % 2 == 0 { "compute" } else { "pixel" },
            hash,
            cull: false,
            container: bytecode,
            builder_spilled: OnceLock::new(),
            translation_gate: std::sync::Mutex::new(()),
            quad_gate: std::sync::Mutex::new(()),
            translated: OnceLock::new(),
            unreplaced: OnceLock::new(),
            quad: OnceLock::new(),
        })],
        None,
    )
}
fn buffer(d: &ID3D12Device, n: u64, read: bool) -> ID3D12Resource {
    let heap = D3D12_HEAP_PROPERTIES {
        Type: if read {
            D3D12_HEAP_TYPE_READBACK
        } else {
            D3D12_HEAP_TYPE_DEFAULT
        },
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
        Flags: if read {
            D3D12_RESOURCE_FLAG_NONE
        } else {
            D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS
        },
        ..Default::default()
    };
    let state = if read {
        D3D12_RESOURCE_STATE_COPY_DEST
    } else {
        D3D12_RESOURCE_STATE_UNORDERED_ACCESS
    };
    let mut b = None;
    unsafe {
        d.CreateCommittedResource(&heap, D3D12_HEAP_FLAG_NONE, &desc, state, None, &mut b)
            .unwrap()
    };
    b.unwrap()
}
fn memory(adapter: &IDXGIAdapter3) -> [u64; 3] {
    let mut m = [0; 3];
    for (i, segment) in [
        DXGI_MEMORY_SEGMENT_GROUP_LOCAL,
        DXGI_MEMORY_SEGMENT_GROUP_NON_LOCAL,
    ]
    .into_iter()
    .enumerate()
    {
        let mut v = DXGI_QUERY_VIDEO_MEMORY_INFO::default();
        unsafe { adapter.QueryVideoMemoryInfo(0, segment, &mut v).unwrap() };
        m[i] = v.CurrentUsage;
        if i == 0 {
            m[2] = v.Budget;
        }
    }
    m
}

fn seed(keys: &[String]) -> String {
    let body = keys.join("\n") + "\n";
    format!(
        "VIAHEAD1 {}\n{body}",
        blake3::hash(body.as_bytes()).to_hex()
    )
}
#[test]
#[ignore = "standalone real D3D12 test, fresh process per arm"]
fn replay() {
    let folder = dir();
    let n = param("SANT_N", 48);
    let lead = param("SANT_LEAD", 500);
    let hits = param("SANT_HITS", n * 3 / 4);
    let waste = param("SANT_WASTE", n / 8);
    let threads = param("SANT_RACE", 0);
    let rounds = param("SANT_ROUNDS", 96);
    let salt = param("SANT_SALT", 12345) as u32;
    assert!(n >= 2 && n <= 2048 && hits <= n && waste <= 2048);
    assert_eq!(std::env::var("LARP_LAZY_PIPELINES").unwrap(), "1");
    assert_eq!(std::env::var("LARP_WAIT_PIPELINES").unwrap(), "1");
    let cache = folder.join("cache");
    fs::create_dir_all(&cache).unwrap();
    let keys: Vec<_> = (0..hits)
        .chain(n..n + waste)
        .map(|i| pending(i).key().to_owned())
        .collect();
    fs::write(folder.join("seed.txt"), seed(&keys)).unwrap();
    let late = param("SANT_LATE", 0) > 0;
    if late {
        let mut d = b"VICPSOS1".to_vec();
        let mut shaders = b"VICPSHD1".to_vec();
        let mut rows = String::new();
        for i in (0..hits).chain(n..n + waste) {
            let bytecode = (i as u32).to_le_bytes();
            let h = blake3::hash(&bytecode);
            let mut body = vec![1, if i % 2 == 0 { 5 } else { 1 }];
            body.extend_from_slice(
                &u64::from_be_bytes(h.as_bytes()[..8].try_into().unwrap()).to_le_bytes(),
            );
            body.push(0);
            rows += &format!(
                "{} {} {} 0 {} {} {}\n",
                i.min(3),
                10000 - i,
                pending(i).key(),
                d.len(),
                blake3::hash(&body).to_hex(),
                shaders.len()
            );
            d.extend((body.len() as u32).to_le_bytes());
            d.extend(body);
            shaders.extend(4u32.to_le_bytes());
            shaders.extend(bytecode);
        }
        fs::write(cache.join("created-pipelines.bin"), d).unwrap();
        fs::write(cache.join("created-shaders.bin"), shaders).unwrap();
        fs::write(
            folder.join("index.f2"),
            format!(
                "SANTCAT1 {}\n{rows}",
                blake3::hash(rows.as_bytes()).to_hex()
            ),
        )
        .unwrap();
    }
    blobs::use_pipeline_cache(cache.clone());
    make::feed_watchdog_at(HEART.as_ptr() as usize);
    if let Some(src) = std::env::var_os("SANT_BYTECODE") {
        let src = PathBuf::from(src);
        let bytes: Vec<_> = (0..n + waste)
            .map(|i| fs::read(src.join(format!("{i}.bin"))).unwrap())
            .collect();
        BYTECODE.set(bytes).unwrap();
    }
    let init = Instant::now();
    let f = FIX.get_or_init(|| fixture(salt, rounds));
    // SAFETY: dedicated device, one direct queue. All objects survive the
    // fence. Distinct commands write disjoint DWORDs, transition before copy.
    unsafe {
        let d = &f.device;
        let factory: IDXGIFactory4 = CreateDXGIFactory2(DXGI_CREATE_FACTORY_FLAGS(0)).unwrap();
        let adapter: IDXGIAdapter3 = factory.EnumAdapterByLuid(d.GetAdapterLuid()).unwrap();
        ADAPTER.set(adapter.clone()).unwrap();
        let desc = adapter.GetDesc1().unwrap();
        println!(
            "adapter={}",
            String::from_utf16_lossy(&desc.Description).trim_end_matches('\0')
        );
        let q: ID3D12CommandQueue = d
            .CreateCommandQueue(&D3D12_COMMAND_QUEUE_DESC::default())
            .unwrap();
        let alloc: ID3D12CommandAllocator = d
            .CreateCommandAllocator(D3D12_COMMAND_LIST_TYPE_DIRECT)
            .unwrap();
        let list: ID3D12GraphicsCommandList = d
            .CreateCommandList(0, D3D12_COMMAND_LIST_TYPE_DIRECT, &alloc, None)
            .unwrap();
        let fence: ID3D12Fence = d.CreateFence(0, D3D12_FENCE_FLAG_NONE).unwrap();
        let bytes = (n * 2 * 4) as u64;
        let gpu = buffer(d, bytes, false);
        let read = buffer(d, bytes, true);
        list.IASetPrimitiveTopology(D3D_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
        list.RSSetViewports(&[D3D12_VIEWPORT {
            Width: 1.,
            Height: 1.,
            MaxDepth: 1.,
            ..Default::default()
        }]);
        list.RSSetScissorRects(&[windows::Win32::Foundation::RECT {
            right: 1,
            bottom: 1,
            ..Default::default()
        }]);
        list.SetGraphicsRootSignature(&f.root);
        list.SetComputeRootSignature(&f.root);
        list.SetGraphicsRootUnorderedAccessView(1, gpu.GetGPUVirtualAddress());
        list.SetComputeRootUnorderedAccessView(1, gpu.GetGPUVirtualAddress());
        let init_us = init.elapsed().as_micros();
        let mem0 = memory(&adapter);
        let start = Instant::now();
        if late {
            // First creation is unrelated. All selected live objects arrive
            // only *after* the dense-world transition and lead interval.
            let _trigger = make::created(pending(100000));
            if param("SANT_LOADING",0)==0 {super::end_pipeline_lookahead();}
            std::thread::sleep(Duration::from_millis(lead as u64));
        }
        if late && param("SANT_LOADING",0)>0 {super::end_pipeline_lookahead();}
        let psos: Vec<_> = (0..n + waste).map(|i| make::created(pending(i))).collect();
        let create_us = start.elapsed().as_micros();
        if param("SANT_DUP", 0) > 0 {
            for (i, p) in psos.iter().enumerate() {
                assert!(Arc::ptr_eq(&make::created(pending(i)), p));
            }
        }
        assert!(psos.iter().all(|p| make::peek(p).is_none()));
        let barrier = Instant::now();
        make::wait_until_all_made();
        let barrier_us = barrier.elapsed().as_micros();
        if param("SANT_FAULT", 0) > 0 {
            let t = Instant::now();
            while f.started.load(Relaxed) == 0 {
                assert!(t.elapsed() < Duration::from_secs(3));
                std::thread::yield_now();
            }
        }
        if !late {
            std::thread::sleep(Duration::from_millis(lead as u64));
        }
        if param("SANT_EXPIRE", 0) > 0 {
            super::save_pipeline_cache();
        }
        if let Some(ms) = std::env::var("SANT_HINT_MS").ok().and_then(|v| v.parse::<u64>().ok()) {
            if make::ahead::hints_enabled() {
                for p in psos.iter().skip(hits).take(8) {
                    make::ahead::bind_hint(p);
                    make::ahead::bind_hint(p);
                }
            }
            std::thread::sleep(Duration::from_millis(ms));
        }
        if param("SANT_ROTATE_HINTS", 0) > 0 {
            assert_eq!(hits, 4);
            assert!(n >= hits + 8);
            assert_eq!(f.calls.load(Relaxed), (hits + waste + 4) as u64);
            assert_eq!(blobs::sweep_and_wait(), 0);
            std::thread::sleep(Duration::from_millis(2100));
            assert_eq!(blobs::sweep_and_wait(), 4);
            assert_eq!(blobs::sweep_and_wait(), 0);
            // The original four cannot trigger repeated speculative Creates.
            // The next four were refused by the full shelf and can retry.
            for p in psos.iter().skip(hits).take(8) {
                make::ahead::bind_hint(p);
                make::ahead::bind_hint(p);
            }
            let start = Instant::now();
            while f.calls.load(Relaxed) < (hits + waste + 8) as u64 {
                assert!(start.elapsed() < Duration::from_secs(5));
                std::thread::yield_now();
            }
            println!("HINT_ROTATION expired=4 retried=4");
        }
        if param("SANT_AFTER_FILL", 0) > 0 {
            assert!(make::ahead::resident());
            make::ahead::save();
            assert!(!make::ahead::dirty());
            let stages: &[u64] = if param("SANT_AFTER_FILL", 0) == 2 {
                &[4, 2, 1, 3]
            } else {
                &[1]
            };
            let mut left = hits + waste;
            assert_eq!(f.calls.load(Relaxed), left as u64);
            for &stage in stages {
                AFTER_FILL.store(stage, Relaxed);
                let n = blobs::sweep_and_wait();
                assert!(n <= 16 || stage == 3);
                let mut total = n;
                for _ in 0..32 { total += blobs::sweep_and_wait(); }
                assert_eq!(blobs::sweep_and_wait(), 0);
                left -= total;
                let bound = match stage { 4 => 64, 2 => 32, 1 => 8, _ => 0 };
                // The generated shaders fit the byte tier before the count tier.
                assert_eq!(left, (hits + waste).min(bound));
                assert_eq!(make::ahead::resident(), left != 0);
                println!("AFTER_FILL first={n} total={total} left={left} stage={stage}");
            }
            AFTER_FILL.store(0, Relaxed);
        }
        let mem1 = memory(&adapter);
        assert!(psos.iter().all(|p| make::peek(p).is_none()));
        let before = f.calls.load(Relaxed);
        let issued = f.started.load(Relaxed);
        let demanded = Instant::now();
        let mut wait = vec![];
        let mut repeated = 0;
        let mut expected = vec![];
        for x in 0..(2 * n) {
            let i = if x < n { x } else { 2 * n - 1 - x };
            let p = &psos[i];
            let t = Instant::now();
            if threads > 0 && x < n {
                let gate = std::sync::Barrier::new(threads);
                std::thread::scope(|s| {
                    let gate = &gate;
                    let handles: Vec<_> = (0..threads)
                        .map(|_| {
                            s.spawn(move || {
                                gate.wait();
                                let h = make::ready(p).expect("concurrent first use");
                                h as *const _ as usize
                            })
                        })
                        .collect();
                    let ids: HashSet<_> = handles.into_iter().map(|h| h.join().unwrap()).collect();
                    assert_eq!(ids.len(), 1);
                });
            }
            let h = make::ready(p).expect("no lost request");
            if x < n {
                wait.push(t.elapsed().as_micros() as u64);
            } else {
                repeated += t.elapsed().as_nanos() as u64;
            }
            assert_eq!(h.compute, i % 2 == 0);
            list.SetPipelineState(&h.pso);
            if h.compute {
                list.SetComputeRoot32BitConstant(0, x as u32, 0);
                list.Dispatch(1, 1, 1);
            } else {
                list.SetGraphicsRoot32BitConstant(0, x as u32, 0);
                list.DrawInstanced(3, 1, 0, 0);
            }
            expected.push(reference(i as u32, x as u32, salt, rounds));
        }
        let demand_us = demanded.elapsed().as_micros();
        let transition = D3D12_RESOURCE_BARRIER {
            Type: D3D12_RESOURCE_BARRIER_TYPE_TRANSITION,
            Anonymous: D3D12_RESOURCE_BARRIER_0 {
                Transition: std::mem::ManuallyDrop::new(D3D12_RESOURCE_TRANSITION_BARRIER {
                    pResource: std::mem::transmute_copy(&gpu),
                    StateBefore: D3D12_RESOURCE_STATE_UNORDERED_ACCESS,
                    StateAfter: D3D12_RESOURCE_STATE_COPY_SOURCE,
                    Subresource: D3D12_RESOURCE_BARRIER_ALL_SUBRESOURCES,
                }),
            },
            ..Default::default()
        };
        list.ResourceBarrier(&[transition]);
        list.CopyResource(&read, &gpu);
        list.Close().unwrap();
        let submit_us = start.elapsed().as_micros();
        q.ExecuteCommandLists(&[Some(list.cast().unwrap())]);
        q.Signal(&fence, 1).unwrap();
        while fence.GetCompletedValue() == 0 {
            assert!(start.elapsed() < Duration::from_secs(120));
            std::thread::yield_now();
        }
        assert_eq!(fence.GetCompletedValue(), 1);
        let fence_us = start.elapsed().as_micros();
        let mut ptr = std::ptr::null_mut();
        read.Map(0, None, Some(&mut ptr)).unwrap();
        let got = std::slice::from_raw_parts(ptr.cast::<u32>(), 2 * n);
        assert_eq!(got, expected);
        let hash =
            blake3::hash(std::slice::from_raw_parts(ptr.cast::<u8>(), bytes as usize)).to_hex();
        read.Unmap(0, Some(&D3D12_RANGE::default()));
        let mem2 = memory(&adapter);
        super::save_pipeline_cache();
        let end_us = start.elapsed().as_micros();
        let mem3 = memory(&adapter);
        println!("ORDER {wait:?}");
        wait.sort_unstable();
        let qtile = |p: usize| wait[(wait.len() * p).div_ceil(100) - 1];
        let driver_us = DRIVER.load(Relaxed);
        let front_us = FRONT.load(Relaxed);
        let calls = f.calls.load(Relaxed);
        assert!(calls >= n as u64);
        assert!(
            blobs::MADE.load(Relaxed) <= (n + waste) as u64,
            "duplicate cold builds"
        );
        if !late && hits + waste <= 64 && param("SANT_EXPIRE", 0) == 0 {
            assert!(calls <= (n + waste) as u64, "duplicate host builds {calls}");
        }
        assert_eq!(make::waiting(), 0);
        if param("SANT_FAULT", 0) > 0 {
            assert_eq!(f.faults.load(Relaxed), 2);
        }
        println!(
            "RESULT n={n} lead={lead} hits={hits} waste={waste} salt={salt} init_us={init_us} create_us={create_us} barrier_us={barrier_us} before={before} issued={issued} demand_us={demand_us} wait_us={} p50={} p95={} p99={} max={} repeated_ns={repeated} submit_us={submit_us} fence_us={fence_us} end_us={end_us} driver_us={driver_us} front_us={front_us} work_us={} calls={calls} made={} loaded={} passed={} local0={} local1={} local2={} local3={} shared0={} shared1={} shared2={} shared3={} budget={} hash={hash}",
            wait.iter().sum::<u64>(),
            qtile(50),
            qtile(95),
            qtile(99),
            wait.last().unwrap(),
            f.work.load(Relaxed),
            blobs::MADE.load(Relaxed),
            blobs::LOADED.load(Relaxed),
            blobs::PASSED_OVER.load(Relaxed),
            mem0[0],
            mem1[0],
            mem2[0],
            mem3[0],
            mem0[1],
            mem1[1],
            mem2[1],
            mem3[1],
            mem0[2]
        );
    }
}
