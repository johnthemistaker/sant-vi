//! Disposable offline D3D12 PSO warming bench for Sant-VI Frente 02 R2.
//! Exercises the exact real `larp-gpu` route (`shader_cache`, `shader_replace`,
//! `pipeline::use_pipeline_cache`, `device::create` -> `CreateComputePipelineState` trigger ->
//! `resident::dispatch`, `wait_until_all_made`, `save_pipeline_cache`) against a
//! disposable cache directory on S: — NO stubs, NO game, NO writes to C:.

use std::ffi::c_void;
use std::path::PathBuf;
use std::time::Instant;

#[repr(C)]
struct Bytecode {
    code: *const u8,
    size: usize,
}

#[repr(C)]
struct ComputeHead {
    root: *mut c_void,
    stage: Bytecode,
}

type CreateComputeFn = unsafe extern "system" fn(
    *mut c_void,
    *const ComputeHead,
    *const [u8; 16],
    *mut *mut c_void,
) -> i32;

fn main() {
    let filter = std::env::var("RUST_LOG").unwrap_or_else(|_| "info".to_owned());
    tracing_subscriber::fmt()
        .with_env_filter(filter)
        .with_ansi(false)
        .init();

    let args: Vec<String> = std::env::args().collect();
    if args.len() < 3 {
        eprintln!("usage: bench-34 <mode: warm|sign-delta> <arg1> [arg2]");
        std::process::exit(2);
    }

    match args[1].as_str() {
        "sign-delta" => {
            let body = std::fs::read_to_string(&args[2]).expect("read raw delta");
            let sig = blake3::hash(body.as_bytes()).to_hex();
            let out = format!("SANT3 {sig}\n{body}");
            std::fs::write(&args[3], out).expect("write signed SANT3");
            println!("SIGNED {} bytes sig={sig}", body.len());
        }
        "warm" => {
            let cache_root = PathBuf::from(&args[2]);
            let t0 = Instant::now();
            larp_gpu::shader_cache::use_shader_cache(cache_root.join("shaders"));
            larp_gpu::shader_replace::open().expect("shader_replace::open");
            larp_gpu::pipeline::use_pipeline_cache(cache_root.join("pipelines"));

            // Create real headless D3D12.X device and trigger `make::created` -> `listed()`
            // -> `resident::dispatch(plan)` (with LARP_S3_COMPUTE=0 so trigger itself is not queued).
            let ver = larp_gpu::device::CHECKED_VERSION;
            let mut dev = std::ptr::null();
            let hr = larp_gpu::device::create(
                std::ptr::null(),
                &ver,
                &larp_gpu::device::IID,
                &mut dev,
            );
            assert_eq!(hr, 0, "device::create failed: {hr:#x}");
            assert!(!dev.is_null());

            let dummy = [0u8; 4];
            let desc = ComputeHead {
                root: std::ptr::null_mut(),
                stage: Bytecode {
                    code: dummy.as_ptr(),
                    size: dummy.len(),
                },
            };
            let mut pso: *mut c_void = std::ptr::null_mut();
            let zero_iid = [0u8; 16];
            unsafe {
                let vtable = *(dev as *const *const *const ());
                let create_compute: CreateComputeFn = std::mem::transmute(*vtable.add(11));
                let _ = create_compute(dev as *mut c_void, &desc, &zero_iid, &mut pso);
            }

            let t_wait = Instant::now();
            larp_gpu::pipeline::wait_until_all_made();
            let wait_ms = t_wait.elapsed().as_millis();
            let t_save = Instant::now();
            larp_gpu::pipeline::save_pipeline_cache();
            let save_ms = t_save.elapsed().as_millis();
            let total_ms = t0.elapsed().as_millis();
            println!(
                "BENCH34 DONE wait_ms={wait_ms} save_ms={save_ms} total_ms={total_ms} cache={}",
                cache_root.display()
            );
        }
        other => {
            eprintln!("unknown mode: {other}");
            std::process::exit(2);
        }
    }
}
