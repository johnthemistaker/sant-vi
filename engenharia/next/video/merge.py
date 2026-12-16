from pathlib import Path
import re
g=Path('crates/larp-gpu/src')
patch=Path('C:/Users/joaop/.t3/worktrees/src-2026.11.27.5-custom/t3-5d588e4f-5a624a04f9af64c2/port-xefg/intel-xefg.patch').read_text('utf8')
f=g/'dlssfg.rs';s=f.read_text('utf8')
for h in re.split(r'^@@.*?@@.*?\n',patch.split('diff --git a/crates/larp-gpu/src/host.rs')[0],flags=re.M)[1:]:
 lines=h.splitlines(True)
 old=''.join(x[1:] for x in lines if x.startswith((' ','-')))
 new=''.join(x[1:] for x in lines if x.startswith((' ','+')))
 if 'input_allocation_failed' in new:
  old='            const E_OUTOFMEMORY: i32 = 0x8007_000e_u32 as i32;'
  new='            if crate::xefg::presents() { crate::xefg::input_allocation_failed(e.code().0); }\n'+old
 assert s.count(old)==1,old
 s=s.replace(old,new)
f.write_bytes(s.encode())
p=g/'dlss.rs';s=p.read_text('utf8')
s=s.replace('    let (module, core) = load_core()?;','''    prepare_device(&host.device)
}

fn prepare_device(device: &windows::Win32::Graphics::Direct3D12::ID3D12Device) -> Result<String, String> {
    let (module, core) = load_core()?;''',1).replace('            host.device.as_raw(),\n            NGX_VERSION_API,','            device.as_raw(),\n            NGX_VERSION_API,')
s=s.replace('    crate::framewarp::inspect_caps(&map);','''    crate::framewarp::inspect_caps(&map);
    #[cfg(test)]
    println!("NGX caps: SR={available:?} RR={:?} Latewarp={:?} init={:?} needs_update={:?}",
        map.get_i32(c"SuperSamplingDenoising.Available"), map.get_i32(c"Latewarp.Available"),
        map.get_i32(c"Latewarp.FeatureInitResult").map(|x| format!("{x:#x}")),
        map.get_i32(c"Latewarp.NeedsUpdatedDriver"));''')
s+='''
#[test]
#[ignore = "device capability query only; isolated process, no rendering or game"]
fn video_ngx_caps() {
    use windows::Win32::Graphics::{Direct3D::D3D_FEATURE_LEVEL_12_0, Direct3D12::*};
    let mut device: Option<ID3D12Device> = None;
    // SAFETY: a fresh device and no queue, swap chain or submitted lists.
    unsafe { D3D12CreateDevice(None, D3D_FEATURE_LEVEL_12_0, &mut device).unwrap() };
    let device = device.unwrap();
    crate::framewarp::set_mode(crate::framewarp::Mode::On);
    println!("{}", prepare_device(&device).unwrap());
    println!("Frame Warp: {}", crate::framewarp::status());
    assert!(rr_available());
}
'''
p.write_bytes(s.encode())
p=g/'xefg.rs';s=p.read_text('utf8')
s+='''
#[test]
#[ignore = "device capability query only; no window or swap chain"]
fn video_intel_caps() {
    use windows::Win32::Graphics::{Direct3D::D3D_FEATURE_LEVEL_12_0, Direct3D12::D3D12CreateDevice};
    let mut device: Option<ID3D12Device> = None;
    // SAFETY: the context handles are owned by Startup until it is dropped.
    unsafe {
        D3D12CreateDevice(None, D3D_FEATURE_LEVEL_12_0, &mut device).unwrap();
        let device = device.unwrap();
        let api = load().unwrap();
        let mut startup = Startup { destroy: api.destroy, xell_destroy: api.xell_destroy, fg: null_mut(), xell: null_mut() };
        let mut props = Properties::default();
        assert_eq!((api.create)(device.as_raw(), &mut startup.fg), SUCCESS);
        assert!(!startup.fg.is_null());
        assert_eq!((api.properties)(startup.fg, &mut props), SUCCESS);
        assert_eq!((api.xell_create)(device.as_raw(), &mut startup.xell), SUCCESS);
        assert!(!startup.xell.is_null());
        assert_eq!((api.xell_sleep_mode)(startup.xell, &SleepParams { minimum_interval_us: 0, bits: 1 }), SUCCESS);
        assert_eq!((api.set_latency)(startup.fg, startup.xell), SUCCESS);
        println!("XeLL attached, XeFG {:?}, max generated = {}", VERSION.get(), props.max_supported_interpolations);
        assert!(props.max_supported_interpolations > 0);
    }
}
'''
p.write_bytes(s.encode())
