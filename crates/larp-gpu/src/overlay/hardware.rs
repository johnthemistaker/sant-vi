//! Optional F9 sensors. All driver and OS calls run on the panel worker.
//! A missing query produces an absent value, never a fabricated zero.
use std::{
    cell::RefCell,
    time::{Duration, Instant},
};

#[derive(Clone, Default)]
pub(super) struct Reading {
    pub cpu_name: Option<String>,
    pub gpu_name: Option<String>,
    pub gpu_percent: Option<f32>,
    pub gpu_mhz: Option<f32>,
    pub memory_mhz: Option<f32>,
    pub temperature_c: Option<f32>,
    pub rpm: Option<f32>,
    pub watts: Option<f32>,
    pub power_percent: Option<f32>,
    pub cpu_mhz: Option<f32>,
    pub core_percent: Option<f32>,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Times {
    idle: i64,
    kernel: i64,
    user: i64,
    dpc: i64,
    interrupt: i64,
    count: u32,
    pad: u32,
}
#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Frequency {
    number: u32,
    max_mhz: u32,
    current: u32,
    limit: u32,
    max_idle: u32,
    idle: u32,
}

fn busiest(prev: &[Times], now: &[Times]) -> Option<f32> {
    if prev.len() != now.len() {
        return None;
    }
    prev.iter()
        .zip(now)
        .filter_map(|(a, b)| {
            let total = (b.kernel - a.kernel) + (b.user - a.user);
            let idle = b.idle - a.idle;
            (total > 0 && (0..=total).contains(&idle))
                .then(|| 100.0 * (total - idle) as f32 / total as f32)
        })
        .reduce(f32::max)
}

#[cfg(windows)]
fn cpu(previous: &mut Vec<Times>, out: &mut Reading) {
    #[link(name = "ntdll")]
    unsafe extern "system" {
        fn NtQuerySystemInformation(
            class: u32,
            data: *mut std::ffi::c_void,
            size: u32,
            written: *mut u32,
        ) -> i32;
    }
    #[link(name = "powrprof")]
    unsafe extern "system" {
        fn CallNtPowerInformation(
            level: u32,
            input: *const u8,
            insize: u32,
            out: *mut Frequency,
            size: u32,
        ) -> i32;
    }
    let mut times = vec![Times::default(); 256];
    let mut n = 0;
    // SAFETY: class 8 is SYSTEM_PROCESSOR_PERFORMANCE_INFORMATION, 48 bytes per processor on x64.
    if unsafe {
        NtQuerySystemInformation(
            8,
            times.as_mut_ptr().cast(),
            std::mem::size_of_val(times.as_slice()) as u32,
            &mut n,
        )
    } < 0
    {
        return;
    }
    let count = n as usize / size_of::<Times>();
    if count == 0 || count > times.len() {
        return;
    }
    times.truncate(count);
    out.core_percent = busiest(previous, &times);
    *previous = times;
    let mut clocks = vec![Frequency::default(); count];
    // SAFETY: ProcessorInformation has no input and writes a bounded array.
    if unsafe {
        CallNtPowerInformation(
            11,
            std::ptr::null(),
            0,
            clocks.as_mut_ptr(),
            std::mem::size_of_val(clocks.as_slice()) as u32,
        )
    } == 0
    {
        out.cpu_mhz = clocks
            .iter()
            .map(|v| v.current)
            .filter(|v| *v > 0)
            .max()
            .map(|v| v as f32);
    }
}
#[cfg(target_arch = "x86_64")]
fn brand() -> Option<String> {
    use std::arch::x86_64::__cpuid;
    if __cpuid(0x80000000).eax < 0x80000004 {
        return None;
    }
    let mut bytes = Vec::new();
    for i in 2..=4 {
        let v = __cpuid(0x80000000 + i);
        for n in [v.eax, v.ebx, v.ecx, v.edx] {
            bytes.extend_from_slice(&n.to_le_bytes());
        }
    }
    let text = String::from_utf8(bytes).ok()?;
    let short = text
        .trim_matches('\0')
        .trim()
        .replace("AMD ", "")
        .replace("Intel(R) ", "")
        .replace("(TM)", "");
    Some(
        short
            .split(" Processor")
            .next()?
            .split(" 6-Core")
            .next()?
            .split(" 8-Core")
            .next()?
            .trim()
            .to_owned(),
    )
}
#[cfg(windows)]
mod nv {
    use super::Reading;
    use std::ffi::{CStr, c_void};
    use windows_sys::Win32::System::LibraryLoader::{
        GetProcAddress, LOAD_LIBRARY_SEARCH_SYSTEM32, LoadLibraryExW,
    };
    type Device = *mut c_void;
    type Query = unsafe extern "C" fn(Device, *mut u32) -> i32;
    #[repr(C)]
    struct Fan {
        version: u32,
        index: u32,
        rpm: u32,
    }
    #[repr(C)]
    struct Util {
        gpu: u32,
        memory: u32,
    }
    pub(super) struct Nv {
        module: *mut c_void,
        dev: Device,
        name: Option<String>,
    }
    impl Nv {
        fn proc<T: Copy>(&self, name: &CStr) -> Option<T> {
            // SAFETY: every caller specifies the exact NVML signature for a function export.
            let f = unsafe { GetProcAddress(self.module, name.as_ptr().cast()) }?;
            Some(unsafe { std::mem::transmute_copy(&f) })
        }
        pub(super) fn open() -> Option<Self> {
            let path: Vec<u16> = "nvml.dll\0".encode_utf16().collect();
            // SAFETY: load only from Windows System32. The handle lives for the HUD worker lifetime.
            let module = unsafe {
                LoadLibraryExW(
                    path.as_ptr(),
                    std::ptr::null_mut(),
                    LOAD_LIBRARY_SEARCH_SYSTEM32,
                )
            };
            if module.is_null() {
                return None;
            }
            let mut s = Self {
                module,
                dev: std::ptr::null_mut(),
                name: None,
            };
            let init = s.proc::<unsafe extern "C" fn() -> i32>(c"nvmlInit_v2")?;
            let get = s.proc::<unsafe extern "C" fn(u32, *mut Device) -> i32>(
                c"nvmlDeviceGetHandleByIndex_v2",
            )?;
            // SAFETY: NVML returns an opaque device handle on success.
            if unsafe { init() } != 0 || unsafe { get(0, &mut s.dev) } != 0 || s.dev.is_null() {
                return None;
            }
            if let Some(name) =
                s.proc::<unsafe extern "C" fn(Device, *mut u8, u32) -> i32>(c"nvmlDeviceGetName")
            {
                let mut bytes = [0u8; 128];
                if unsafe { name(s.dev, bytes.as_mut_ptr(), bytes.len() as u32) } == 0 {
                    s.name = CStr::from_bytes_until_nul(&bytes)
                        .ok()
                        .map(|x| x.to_string_lossy().replace("NVIDIA GeForce ", ""));
                }
            }
            Some(s)
        }
        fn query(&self, key: &CStr) -> Option<f32> {
            let f = self.proc::<Query>(key)?;
            let mut v = 0;
            (unsafe { f(self.dev, &mut v) } == 0).then_some(v as f32)
        }
        fn indexed(&self, key: &CStr, index: u32) -> Option<f32> {
            let f = self.proc::<unsafe extern "C" fn(Device, u32, *mut u32) -> i32>(key)?;
            let mut v = 0;
            (unsafe { f(self.dev, index, &mut v) } == 0).then_some(v as f32)
        }
        pub(super) fn read(&self, out: &mut Reading) {
            out.gpu_name = self.name.clone();
            out.gpu_mhz = self.indexed(c"nvmlDeviceGetClockInfo", 0);
            out.memory_mhz = self.indexed(c"nvmlDeviceGetClockInfo", 2);
            out.temperature_c = self.indexed(c"nvmlDeviceGetTemperature", 0);
            let power = self.query(c"nvmlDeviceGetPowerUsage");
            out.watts = power.map(|v| v / 1000.);
            out.power_percent = power
                .zip(self.query(c"nvmlDeviceGetEnforcedPowerLimit"))
                .filter(|v| v.1 > 0.)
                .map(|(v, l)| v * 100. / l);
            if let Some(f) = self.proc::<unsafe extern "C" fn(Device, *mut Util) -> i32>(
                c"nvmlDeviceGetUtilizationRates",
            ) {
                let mut v = Util { gpu: 0, memory: 0 };
                if unsafe { f(self.dev, &mut v) } == 0 {
                    out.gpu_percent = Some(v.gpu as f32);
                }
            }
            if let Some(f) = self
                .proc::<unsafe extern "C" fn(Device, *mut Fan) -> i32>(c"nvmlDeviceGetFanSpeedRPM")
            {
                let mut v = Fan {
                    version: (1 << 24) | size_of::<Fan>() as u32,
                    index: 0,
                    rpm: 0,
                };
                if unsafe { f(self.dev, &mut v) } == 0 {
                    out.rpm = Some(v.rpm as f32);
                }
            }
        }
    }
}
#[derive(Default)]
struct State {
    at: Option<Instant>,
    prev: Vec<Times>,
    data: Reading,
    #[cfg(windows)]
    gpu: Option<nv::Nv>,
}
thread_local! { static STATE:RefCell<State>=RefCell::new(State::default()); }

pub(super) fn sample() -> Reading {
    STATE.with_borrow_mut(|s| {
        if s.at.is_some_and(|at| at.elapsed() < Duration::from_secs(1)) {
            return s.data.clone();
        }
        let mut data = Reading::default();
        #[cfg(target_arch = "x86_64")]
        {
            data.cpu_name = brand();
        }
        #[cfg(windows)]
        {
            if s.at.is_none() {
                s.gpu = nv::Nv::open();
            }
            if let Some(gpu) = s.gpu.as_ref() {
                gpu.read(&mut data);
            }
            cpu(&mut s.prev, &mut data);
        }
        s.data = data;
        s.at = Some(Instant::now());
        s.data.clone()
    })
}
#[test]
fn busiest_uses_processor_deltas() {
    let a = Times::default();
    let b = Times {
        idle: 25,
        kernel: 50,
        user: 50,
        ..a
    };
    assert_eq!(busiest(&[a], &[b]), Some(75.));
    assert_eq!(busiest(&[], &[b]), None);
    assert_eq!(busiest(&[a], &[a]), None);
}
#[test]
#[ignore = "hardware readout, run explicitly on Windows"]
fn read_physical_sensors() {
    let first = sample();
    std::thread::sleep(Duration::from_millis(1100));
    let x = sample();
    println!(
        "CPU {:?} {:?} MHz core {:?}% GPU {:?} {:?} MHz VRAM {:?} MHz temp {:?} fan {:?} W {:?} power {:?}%",
        first.cpu_name,
        x.cpu_mhz,
        x.core_percent,
        x.gpu_name,
        x.gpu_mhz,
        x.memory_mhz,
        x.temperature_c,
        x.rpm,
        x.watts,
        x.power_percent
    );
    assert!(x.core_percent.is_some_and(|v| (0.0..=100.).contains(&v)));
}
