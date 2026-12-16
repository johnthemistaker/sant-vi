//! Intel XeSS frame generation (`LARP_XESS_FG=<2..4>`, the multiplier: 2x to 4x, within what the card offers) from
//! Intel's `libxess_fg.dll` and `libxell.dll` in `LARP_XESS_PATH`. Unlike [`crate::dlssfg`], whose own pacer shows
//! the frames it generates, XeSS FG is a swap chain: Intel's proxy is made in place of ours ([`swap_chain`]) and
//! generates and paces the frames itself at each present. It needs Intel's latency library (XeLL) beside it, whose
//! markers carry each frame's present id.
//!
//! Each frame's inputs are the ones the upscaler's dispatch gives frame generation ([`crate::dlssfg::dispatched`]:
//! our copies of its depth and motion vectors, its jitter and motion-vector scale, the camera), tagged on the list
//! that copies the frame into the back buffer ([`tag`]), with the picture before the title's interface planes as the
//! HUD-less picture: the interface is kept out of the generated frames. Works with any upscaler of the layer's (FSR,
//! XeSS, DLSS), not with the title's own (no dispatch of ours gives the inputs).
//!
//! Ported from MrEikka/jaxe (GPL-3.0, as larp), `crates/jaxe-gpu/src/xefg.rs`. While its swap chain presents,
//! FSR/DLSS frame generation ([`crate::dlssfg`]) and AMD's swap chain ([`crate::fsrfg`]) stay off: one generator.

use std::ffi::{CStr, c_char, c_void};
use std::ptr::{null, null_mut};
use std::sync::atomic::{AtomicBool, AtomicU32, AtomicU64, Ordering::{Acquire, Relaxed, Release}};
use std::sync::{Mutex, OnceLock};

use windows::Win32::Foundation::HWND;
use windows::Win32::Graphics::Direct3D12::{D3D12_RESOURCE_STATES, ID3D12CommandQueue, ID3D12Device, ID3D12GraphicsCommandList, ID3D12Resource};
use windows::Win32::Graphics::Dxgi::{DXGI_SWAP_CHAIN_DESC1, IDXGIFactory2, IDXGISwapChain3, IDXGISwapChain4};
use windows::core::{GUID, Interface};

type Handle = *mut c_void;
type LogFn = unsafe extern "C" fn(*const c_char, u32, *mut c_void);

const SUCCESS: i32 = 0;
const OLD_DRIVER: i32 = 2;
const DEVICE_OUT_OF_MEMORY: i32 = -5;
const E_OUTOFMEMORY: i32 = 0x8007000e_u32 as i32;
const UI_COMPOSITION_ENABLED: u32 = 1;
// xefg_swapchain.h, xefg_swapchain_d3d12.h, xell.h (XeSS SDK 3.0).
const INIT_INVERTED_DEPTH: u32 = 1 << 0;
const INIT_HIGH_RES_MV: u32 = 1 << 2;
const INIT_JITTERED_MV: u32 = 1 << 4;
const RES_HUDLESS_COLOR: u32 = 0;
const RES_DEPTH: u32 = 1;
const RES_MOTION_VECTOR: u32 = 2;
const RV_ONLY_NOW: u32 = 1;
const UI_MODE_BACKBUFFER_HUDLESS: u32 = 4;
const LOG_WARNING: u32 = 2;
const XELL_SIMULATION_START: u32 = 0;
const XELL_SIMULATION_END: u32 = 1;
const XELL_RENDERSUBMIT_START: u32 = 2;
const XELL_RENDERSUBMIT_END: u32 = 3;
const XELL_PRESENT_START: u32 = 4;
const XELL_PRESENT_END: u32 = 5;

#[repr(C)]
struct InitParams {
    application_swap_chain: *mut c_void,
    init_flags: u32,
    max_interpolated_frames: u32,
    creation_node_mask: u32,
    visible_node_mask: u32,
    temp_buffer_heap: *mut c_void,
    buffer_heap_offset: u64,
    temp_texture_heap: *mut c_void,
    texture_heap_offset: u64,
    pipeline_library: *mut c_void,
    ui_mode: u32,
}

#[repr(C)]
struct ResourceData {
    kind: u32,
    validity: u32,
    base: [u32; 2],
    size: [u32; 2],
    resource: *mut c_void,
    incoming_state: i32,
}

#[repr(C)]
struct FrameConstants {
    view: [f32; 16],
    projection: [f32; 16],
    jitter: [f32; 2],
    motion_scale: [f32; 2],
    reset_history: u32,
    frame_render_time: f32,
}

#[repr(C)]
#[derive(Default)]
struct PresentStatus {
    frames_presented: u32,
    frame_gen_result: i32,
    is_frame_gen_enabled: u32,
}

#[repr(C)]
#[derive(Default)]
struct Properties {
    required_descriptor_count: u32,
    temp_buffer_heap_size: u64,
    temp_texture_heap_size: u64,
    constant_buffer_size: u64,
    max_supported_interpolations: u32,
}

#[repr(C)]
#[derive(Default)]
struct Version {
    major: u16,
    minor: u16,
    patch: u16,
    reserved: u16,
}

#[repr(C)]
struct SleepParams {
    minimum_interval_us: u32,
    bits: u32,
}

const _: () = {
    assert!(size_of::<InitParams>() == 72);
    assert!(size_of::<ResourceData>() == 40);
    assert!(size_of::<FrameConstants>() == 152);
    assert!(size_of::<Properties>() == 40);
    assert!(size_of::<PresentStatus>() == 12);
    assert!(size_of::<Version>() == 8);
    assert!(size_of::<SleepParams>() == 8);
    assert!(std::mem::offset_of!(SleepParams, bits) == 4);
    assert!(std::mem::offset_of!(InitParams, ui_mode) == 64);
    assert!(std::mem::offset_of!(Properties, max_supported_interpolations) == 32);
    assert!(std::mem::offset_of!(ResourceData, incoming_state) == 32);
    assert!(std::mem::offset_of!(FrameConstants, reset_history) == 144);
};

struct Api {
    destroy: unsafe extern "C" fn(Handle) -> i32,
    xell_destroy: unsafe extern "C" fn(Handle) -> i32,
    set_ui: unsafe extern "C" fn(Handle, u32) -> i32,
    create: unsafe extern "C" fn(*mut c_void, *mut Handle) -> i32,
    set_logging: unsafe extern "C" fn(Handle, u32, LogFn, *mut c_void) -> i32,
    set_latency: unsafe extern "C" fn(Handle, Handle) -> i32,
    init_from_desc: unsafe extern "C" fn(Handle, HWND, *const DXGI_SWAP_CHAIN_DESC1, *const c_void, *mut c_void, *mut c_void, *const InitParams) -> i32,
    swap_chain_ptr: unsafe extern "C" fn(Handle, *const GUID, *mut *mut c_void) -> i32,
    properties: unsafe extern "C" fn(Handle, *mut Properties) -> i32,
    set_enabled: unsafe extern "C" fn(Handle, u32) -> i32,
    tag_resource: unsafe extern "C" fn(Handle, *mut c_void, u32, *const ResourceData) -> i32,
    tag_constants: unsafe extern "C" fn(Handle, u32, *const FrameConstants) -> i32,
    set_present_id: unsafe extern "C" fn(Handle, u32) -> i32,
    last_status: unsafe extern "C" fn(Handle, *mut PresentStatus) -> i32,
    xell_create: unsafe extern "C" fn(*mut c_void, *mut Handle) -> i32,
    xell_sleep_mode: unsafe extern "C" fn(Handle, *const SleepParams) -> i32,
    xell_sleep: unsafe extern "C" fn(Handle, u32) -> i32,
    xell_marker: unsafe extern "C" fn(Handle, u32, u32) -> i32,
}

static API: OnceLock<Result<Api, String>> = OnceLock::new();
static VERSION: OnceLock<String> = OnceLock::new();

/// The multiplier asked for (`LARP_XESS_FG` or `settings.ini` `frame_generator = xess`:
/// 2 to 4; anything else: off).
fn asked() -> u32 {
    static ASKED: OnceLock<u32> = OnceLock::new();
    *ASKED.get_or_init(|| match std::env::var("LARP_XESS_FG") {
        Ok(v) if !v.trim().is_empty() => v
            .trim()
            .trim_end_matches(['x', 'X'])
            .parse()
            .ok()
            .filter(|n| (2..=4).contains(n))
            .unwrap_or(0),
        _ => crate::dlssfg::asked_xess_multiplier(),
    })
}

/// XeSS frame generation is asked for in this run (the upscaler dispatch then gathers its inputs).
pub(crate) fn on() -> bool {
    asked() > 0
}

/// Intel's swap chain presents in this run (made at the swap chain's creation). Read without [`RUNNING`]'s lock: the
/// presenting thread holds it through XeLL's wait ([`sleep`]), and other threads ask this each frame.
pub(crate) fn presents() -> bool {
    PRESENTS.load(Acquire)
}

static PRESENTS: AtomicBool = AtomicBool::new(false);
static PAUSED: AtomicBool = AtomicBool::new(false);
static INPUT_OOM: AtomicBool = AtomicBool::new(false);

pub(crate) fn input_allocation_failed(hr: i32) {
    if hr == E_OUTOFMEMORY {
        INPUT_OOM.store(true, Release);
    }
}

pub(crate) fn paused() -> bool {
    PAUSED.load(Acquire)
}

/// Sample every 30 presents. A transient budget change is common at startup.
/// An actual allocation failure skips the debounce. Never retry on unknown budget.
#[derive(Default)]
struct Pressure {
    paused: bool,
    streak: u8,
}

impl Pressure {
    fn sample(&mut self, memory: Option<[u64; 4]>, oom: bool) {
        if oom {
            self.paused = true;
            self.streak = 0;
            return;
        }
        let change = memory.is_some_and(|[budget, used, _, _]| {
            budget != 0 && if self.paused {
                budget.saturating_sub(used) >= (256 << 20)
            } else {
                used >= budget
            }
        });
        self.streak = if change { self.streak + 1 } else { 0 };
        if self.streak >= if self.paused { 4 } else { 3 } {
            self.paused = !self.paused;
            self.streak = 0;
        }
    }
}

fn interpolations(multiplier: u32, supported: u32) -> Option<u32> {
    ((2..=4).contains(&multiplier) && supported != 0).then(|| (multiplier - 1).min(supported))
}

fn next_id(id: u32) -> u32 {
    id.wrapping_add(1).max(1)
}

/// The frames shown to each of the title's while XeSS FG generates now (0: not generating).
static SHOWN_EACH: AtomicU32 = AtomicU32::new(0);
/// If the user asked for a higher multiplier than Intel's SDK allows on this GPU
/// (e.g. 3x/4x on NVIDIA/AMD, where Intel caps `libxess_fg` to 2x), stores the
/// capped multiplier (`> 0`) so the overlay and logs can explain why.
static CAPPED_TO: AtomicU32 = AtomicU32::new(0);
static GENERATED: AtomicU64 = AtomicU64::new(0);

/// For the overlay: XeSS FG's version and the multiplier while it generates.
pub(crate) fn status() -> Option<(String, u32)> {
    let each = SHOWN_EACH.load(Relaxed);
    (each > 1).then(|| (VERSION.get().cloned().unwrap_or_default(), each))
}

/// If XeSS FG was clamped below the requested multiplier (Intel caps non-Intel
/// GPUs at 2x), returns `(requested, active)`.
pub(crate) fn capped() -> Option<(u32, u32)> {
    let cap = CAPPED_TO.load(Relaxed);
    (cap > 0 && asked() > cap).then(|| (asked(), cap))
}

fn resolve_xess_dir() -> Result<std::path::PathBuf, String> {
    if let Ok(p) = std::env::var("LARP_XESS_PATH") {
        let trimmed = p.trim();
        if !trimmed.is_empty() {
            return Ok(std::path::PathBuf::from(trimmed));
        }
    }
    if let Ok(exe) = std::env::current_exe()
        && let Some(parent) = exe.parent()
    {
        for candidate in [parent.join("xess"), parent.to_path_buf()] {
            if candidate.join("libxess_fg.dll").is_file() && candidate.join("libxell.dll").is_file() {
                return Ok(candidate);
            }
        }
    }
    Err("LARP_XESS_PATH unset (and libxess_fg.dll/libxell.dll not found beside exe or in xess\\)".to_owned())
}

fn load() -> Result<Api, String> {
    use windows_sys::Win32::System::LibraryLoader::{GetProcAddress, LOAD_WITH_ALTERED_SEARCH_PATH, LoadLibraryExW};
    let dir = resolve_xess_dir()?;
    let dir = dir.to_string_lossy();
    let open = |name: &str| -> Result<_, String> {
        let path = format!(r"{}\{name}", dir.trim_end_matches(['\\', '/']));
        let wide: Vec<u16> = path.encode_utf16().chain([0]).collect();
        // SAFETY: a terminated path.
        let module = unsafe { LoadLibraryExW(wide.as_ptr(), null_mut(), LOAD_WITH_ALTERED_SEARCH_PATH) };
        if module.is_null() { Err(format!("no {path}")) } else { Ok(module) }
    };
    let xell = open("libxell.dll")?;
    let fg = open("libxess_fg.dll")?;
    let find = |m, name: &CStr| -> Result<usize, String> {
        // SAFETY: a loaded module and a terminated name.
        unsafe { GetProcAddress(m, name.as_ptr().cast()) }.map(|f| f as usize).ok_or_else(|| format!("no {}", name.to_string_lossy()))
    };
    macro_rules! f {
        ($m:expr, $n:literal) => {
            // SAFETY: the SDK's export of the field's signature.
            unsafe { std::mem::transmute::<usize, _>(find($m, $n)?) }
        };
    }
    let mut v = Version::default();
    let get_version: unsafe extern "C" fn(*mut Version) -> i32 = f!(fg, c"xefgSwapChainGetVersion");
    // SAFETY: room for the answer.
    if unsafe { get_version(&mut v) } != SUCCESS {
        return Err(format!("could not query XeFG version in {dir}"));
    }
    let _ = VERSION.set(format!("{}.{}.{}", v.major, v.minor, v.patch));
    let mut ll = Version::default();
    let ll_version: unsafe extern "C" fn(*mut Version) -> i32 = f!(xell, c"xellGetVersion");
    // SAFETY: writable SDK version structure.
    if unsafe { ll_version(&mut ll) } != SUCCESS || ll.major != 1 || v.major != 1 || v.minor < 3 {
        return Err(format!("unsupported XeFG {}.{} / XeLL {}.{} in {dir}", v.major, v.minor, ll.major, ll.minor));
    }
    tracing::info!(%dir, xell = format_args!("{}.{}.{}", ll.major, ll.minor, ll.patch), "Intel XeFG and XeLL loaded");
    Ok(Api {
        destroy: f!(fg, c"xefgSwapChainDestroy"),
        xell_destroy: f!(xell, c"xellDestroyContext"),
        set_ui: f!(fg, c"xefgSwapChainSetUiCompositionState"),
        create: f!(fg, c"xefgSwapChainD3D12CreateContext"),
        set_logging: f!(fg, c"xefgSwapChainSetLoggingCallback"),
        set_latency: f!(fg, c"xefgSwapChainSetLatencyReduction"),
        init_from_desc: f!(fg, c"xefgSwapChainD3D12InitFromSwapChainDesc"),
        swap_chain_ptr: f!(fg, c"xefgSwapChainD3D12GetSwapChainPtr"),
        properties: f!(fg, c"xefgSwapChainGetProperties"),
        set_enabled: f!(fg, c"xefgSwapChainSetEnabled"),
        tag_resource: f!(fg, c"xefgSwapChainD3D12TagFrameResource"),
        tag_constants: f!(fg, c"xefgSwapChainTagFrameConstants"),
        set_present_id: f!(fg, c"xefgSwapChainSetPresentId"),
        last_status: f!(fg, c"xefgSwapChainGetLastPresentStatus"),
        xell_create: f!(xell, c"xellD3D12CreateContext"),
        xell_sleep_mode: f!(xell, c"xellSetSleepMode"),
        xell_sleep: f!(xell, c"xellSleep"),
        xell_marker: f!(xell, c"xellAddMarkerData"),
    })
}

fn api() -> Option<&'static Api> {
    match API.get_or_init(load) {
        Ok(api) => Some(api),
        Err(why) => {
            static SAID: AtomicBool = AtomicBool::new(false);
            if !SAID.swap(true, Relaxed) {
                tracing::warn!(why, "XeSS frame generation: not loaded; frames are presented as they are");
            }
            None
        }
    }
}

unsafe extern "C" fn log(message: *const c_char, level: u32, _: *mut c_void) {
    if message.is_null() {
        return;
    }
    // SAFETY: the SDK passes a terminated message for the call.
    let text = unsafe { CStr::from_ptr(message) }.to_string_lossy();
    if level >= 3 {
        tracing::warn!(%text, "XeSS frame generation");
    } else {
        tracing::info!(%text, "XeSS frame generation");
    }
}

/// The running context: XeSS FG's and XeLL's, the present id both carry, the flags it was made with.
struct Running {
    fg: Handle,
    xell: Handle,
    id: u32,
    flags: u32,
    enabled: bool,
    warped_tag: bool,
    latency_ok: bool,
    pressure: Pressure,
    /// The frame id last given to `xellSleep`.
    slept: Option<u32>,
    meter: Meter,
}

/// What a log line every 5 s says of the presents through Intel's swap chain: the times between them, the pictures
/// shown, XeLL's waits, and the frames generation paused for (no inputs, or switched off and on again).
struct Meter {
    start: std::time::Instant,
    last: Option<std::time::Instant>,
    presents: u32,
    shown: u64,
    longest_ms: f32,
    over_50: u32,
    over_100: u32,
    untagged: u32,
    pauses: u32,
    sleep_ms: f64,
    sleep_longest_ms: f32,
}

impl Meter {
    fn new() -> Meter {
        Meter {
            start: std::time::Instant::now(),
            last: None,
            presents: 0,
            shown: 0,
            longest_ms: 0.0,
            over_50: 0,
            over_100: 0,
            untagged: 0,
            pauses: 0,
            sleep_ms: 0.0,
            sleep_longest_ms: 0.0,
        }
    }

    fn presented(&mut self, shown: u32) {
        let now = std::time::Instant::now();
        if let Some(last) = self.last {
            let ms = now.duration_since(last).as_secs_f32() * 1000.0;
            self.longest_ms = self.longest_ms.max(ms);
            self.over_50 += u32::from(ms > 50.0);
            self.over_100 += u32::from(ms > 100.0);
        }
        self.last = Some(now);
        self.presents += 1;
        self.shown += u64::from(shown.max(1));
        let secs = now.duration_since(self.start).as_secs_f64();
        if secs >= 5.0 {
            tracing::info!(
                "XeSS frame generation: {:.1} presents a second, {:.1} pictures shown; between presents longest {:.1} ms, {} over 50 ms, {} over 100 ms; {} without inputs, {} paused; XeLL waited {:.1} ms a present, longest {:.1}",
                f64::from(self.presents) / secs,
                self.shown as f64 / secs,
                self.longest_ms,
                self.over_50,
                self.over_100,
                self.untagged,
                self.pauses,
                self.sleep_ms / f64::from(self.presents.max(1)),
                self.sleep_longest_ms,
            );
            let last = self.last;
            *self = Meter::new();
            self.last = last;
        }
    }
}

// SAFETY: used under the presenter's lock, one thread at a time.
unsafe impl Send for Running {}

static RUNNING: Mutex<Option<Running>> = Mutex::new(None);

fn held() -> std::sync::MutexGuard<'static, Option<Running>> {
    RUNNING.lock().unwrap_or_else(|e| e.into_inner())
}

/// Own only unpublished contexts. No present or command list has used them.
/// A published proxy stays alive with the presenter, including during pressure.
struct Startup {
    destroy: unsafe extern "C" fn(Handle) -> i32,
    xell_destroy: unsafe extern "C" fn(Handle) -> i32,
    fg: Handle,
    xell: Handle,
}

impl Drop for Startup {
    fn drop(&mut self) {
        // SAFETY: release the proxy before its XeLL dependency. A local COM
        // reference, if any, was declared after this guard and drops first.
        unsafe {
            if !self.fg.is_null() {
                let code = (self.destroy)(self.fg);
                if code != SUCCESS {
                    tracing::warn!(code, "XeFG cleanup failed, retaining its XeLL dependency");
                    return;
                }
            }
            if !self.xell.is_null() {
                (self.xell_destroy)(self.xell);
            }
        }
    }
}

fn startup_result(stage: &'static str, code: i32) -> Option<()> {
    match code {
        SUCCESS => Some(()),
        OLD_DRIVER => {
            tracing::warn!(stage, code, "XeFG driver warning");
            Some(())
        }
        _ => {
            tracing::warn!(stage, code, "Intel frame generation unavailable, using native swap chain");
            None
        }
    }
}

/// Intel's proxy swap chain for `hwnd` in place of a plain one, when XeSS FG is asked for; `None` (asked for or
/// not) leaves the plain one to the caller. Depth inverted, motion vectors at render size without jitter: the
/// title's; a frame of another kind is presented without generation.
pub(crate) fn swap_chain(
    factory: &IDXGIFactory2,
    device: &ID3D12Device,
    queue: &ID3D12CommandQueue,
    hwnd: HWND,
    desc: &DXGI_SWAP_CHAIN_DESC1,
) -> Option<IDXGISwapChain3> {
    if !on() {
        return None;
    }
    let api = api()?;
    let mut startup = Startup {
        destroy: api.destroy,
        xell_destroy: api.xell_destroy,
        fg: null_mut(),
        xell: null_mut(),
    };
    let mut props = Properties::default();
    // SAFETY: live device, handles and writable outputs. Only the interpolation
    // limit is valid before initialization (SDK 3.0.2).
    unsafe {
        startup_result("create XeFG", (api.create)(device.as_raw(), &mut startup.fg))?;
        if startup.fg.is_null() {
            return None;
        }
        (api.set_logging)(startup.fg, LOG_WARNING, log, null_mut());
        startup_result("properties", (api.properties)(startup.fg, &mut props))?;
    }
    let Some(interpolated) = interpolations(asked(), props.max_supported_interpolations) else {
        tracing::warn!("XeFG: no supported interpolation count, using native swap chain");
        return None;
    };
    let fg = startup.fg;
    // SAFETY: Windows D3D12 device and SDK handles live through startup.
    unsafe {
        startup_result("create XeLL", (api.xell_create)(device.as_raw(), &mut startup.xell))?;
        if startup.xell.is_null() {
            return None;
        }
        startup_result("XeLL low latency", (api.xell_sleep_mode)(startup.xell, &SleepParams { minimum_interval_us: 0, bits: 1 }))?;
        startup_result("attach XeLL", (api.set_latency)(fg, startup.xell))?;
    }
    let xell = startup.xell;
    let flags = INIT_INVERTED_DEPTH;
    let params = InitParams {
        application_swap_chain: null_mut(),
        init_flags: flags,
        // Bound internal allocations to the requested and supported count.
        max_interpolated_frames: interpolated,
        creation_node_mask: 0,
        visible_node_mask: 0,
        temp_buffer_heap: null_mut(),
        buffer_heap_offset: 0,
        temp_texture_heap: null_mut(),
        texture_heap_offset: 0,
        pipeline_library: null_mut(),
        ui_mode: UI_MODE_BACKBUFFER_HUDLESS,
    };
    let mut chain = null_mut();
    // SAFETY: the description, factory and queue outlive the calls.
    unsafe {
        startup_result("init", (api.init_from_desc)(fg, hwnd, desc, null(), queue.as_raw(), factory.as_raw(), &params))?;
        // The SDK defaults to the configured maximum. Setting it again can
        // trigger model changes and pipeline compilation on the present thread.
        // uiMode selects the method only. Composition defaults to disabled.
        startup_result("HUD composition", (api.set_ui)(fg, UI_COMPOSITION_ENABLED))?;
        startup_result("proxy", (api.swap_chain_ptr)(fg, &IDXGISwapChain4::IID, &mut chain))?;
    }
    if chain.is_null() {
        return None;
    }
    let most = props.max_supported_interpolations.saturating_add(1);
    let actual = interpolated.saturating_add(1);
    if asked() > most {
        CAPPED_TO.store(actual, Relaxed);
        tracing::warn!(
            asked = asked(),
            most,
            "XeSS frame generation: requested {}x, but Intel libxess_fg caps non-Intel GPUs at {}x (3x/4x require Intel Arc); running at {}x",
            asked(),
            most,
            actual,
        );
    } else {
        CAPPED_TO.store(0, Relaxed);
    }
    // SAFETY: the SDK hands out an IDXGISwapChain4 with a reference for us.
    let swap_chain: IDXGISwapChain3 = match unsafe { IDXGISwapChain4::from_raw(chain) }.cast() {
        Ok(sc) => sc,
        Err(e) => {
            tracing::warn!(error = %e, "XeSS frame generation: swap chain did not cast to IDXGISwapChain3; presenting without it");
            return None;
        }
    };
    tracing::info!(
        version = VERSION.get().map_or("?", String::as_str),
        asked = asked(),
        most = props.max_supported_interpolations.saturating_add(1),
        multiplier = interpolated.saturating_add(1),
        "XeSS frame generation: its swap chain presents"
    );
    *held() = Some(Running {
        fg, xell, id: 1, flags, enabled: false, warped_tag: false, latency_ok: false,
        pressure: Pressure::default(), slept: None, meter: Meter::new(),
    });
    // RUNNING now owns both handles.
    startup.fg = null_mut();
    startup.xell = null_mut();
    PAUSED.store(false, Release);
    SHOWN_EACH.store(0, Relaxed);
    PRESENTS.store(true, Release);
    Some(swap_chain)
}

fn flat(m: [[f32; 4]; 4]) -> [f32; 16] {
    let mut out = [0.0; 16];
    for (i, row) in m.iter().enumerate() {
        out[i * 4..i * 4 + 4].copy_from_slice(row);
    }
    out
}

/// Tags the frame about to be presented, on `list` (the one that copies it into the back buffer): its depth and
/// motion vectors, `hudless` (the picture before the interface planes, in `hudless_state`, `size`) and constants.
/// Without inputs (no dispatch of the layer's upscaler this frame) generation pauses.
///
/// Returns the depth and motion vector copies tagged: the caller holds them on the list until it has run. Intel's
/// swap chain records its reads of them into `list` (valid only now), and the copies' other holders (the layer's
/// slot, the title's list that wrote them) may let go of them before this list runs: a new pair is made when the
/// title's textures change size, and the title's list is reset once it has landed, while this one may still wait
/// on the card. Without this hold the card could read freed memory.
#[must_use]
pub(crate) fn tag(
    list: &ID3D12GraphicsCommandList,
    hudless: &ID3D12Resource,
    hudless_state: D3D12_RESOURCE_STATES,
    size: [u32; 2],
    input: Option<crate::dlssfg::XefgInputs>,
    warped: bool,
) -> Option<[ID3D12Resource; 2]> {
    let mut running = held();
    let r = running.as_mut()?;
    let api = api()?;
    r.warped_tag = false;
    let id = r.id;
    sleep(api, r);
    marker(api, r, XELL_SIMULATION_END);
    marker(api, r, XELL_RENDERSUBMIT_START);
    let oom = INPUT_OOM.swap(false, Acquire);
    if oom || (id.is_multiple_of(30) && (r.pressure.paused || SHOWN_EACH.load(Relaxed) < 2)) {
        update_pressure(r, oom);
    }
    if r.pressure.paused || !r.latency_ok {
        set_enabled(api, r, false);
        return None;
    }
    let Some(input) = input else {
        r.meter.untagged += 1;
        set_enabled(api, r, false);
        return None;
    };
    let want = (if input.depth_inverted { INIT_INVERTED_DEPTH } else { 0 })
        | (if input.vectors_jittered { INIT_JITTERED_MV } else { 0 })
        | (if input.vectors_at_output { INIT_HIGH_RES_MV } else { 0 });
    if want != r.flags {
        static SAID: AtomicBool = AtomicBool::new(false);
        if !SAID.swap(true, Relaxed) {
            tracing::warn!(made = r.flags, frame = want, "XeSS frame generation: the frame's motion vectors or depth are of another kind; presented as they are (said once)");
        }
        set_enabled(api, r, false);
        return None;
    }
    let tag = |kind: u32, res: &ID3D12Resource, size: [u32; 2], state: D3D12_RESOURCE_STATES| ResourceData {
        kind,
        validity: RV_ONLY_NOW,
        base: [0, 0],
        size,
        resource: res.as_raw(),
        incoming_state: state.0,
    };
    let rest = crate::dlssfg::XEFG_INPUT_STATE;
    let Some((view, projection)) = input.camera else {
        // Identity projection is not a camera. Skip menus and bad viewport
        // samples rather than giving Intel a fabricated reprojection.
        static SAID: AtomicBool = AtomicBool::new(false);
        if !SAID.swap(true, Relaxed) {
            tracing::warn!("XeFG: no validated camera, waiting for a valid viewport");
        }
        r.meter.untagged += 1;
        set_enabled(api, r, false);
        return None;
    };
    let constants = FrameConstants {
        view: flat(view),
        projection: flat(projection),
        jitter: input.jitter,
        motion_scale: input.vectors_scale,
        reset_history: u32::from(input.reset || !r.enabled),
        frame_render_time: 0.0,
    };
    // The proxy must accept enable before we record the frame's tags.
    if !set_enabled(api, r, true) {
        return None;
    }
    let raw = list.as_raw();
    // SAFETY: a live context and an open list; the resources live until the list has run (the frame's copies are
    // kept by the next frame's dispatch only after this present).
    let code = unsafe {
        let mut code = (api.tag_resource)(r.fg, raw, id, &tag(RES_DEPTH, &input.depth, input.vectors_size, rest));
        if code == SUCCESS {
            code = (api.tag_resource)(r.fg, raw, id, &tag(RES_MOTION_VECTOR, &input.vectors, input.vectors_size, rest));
        }
        if code == SUCCESS {
            code = (api.tag_resource)(r.fg, raw, id, &tag(RES_HUDLESS_COLOR, hudless, size, hudless_state));
        }
        if code == SUCCESS {
            code = (api.tag_constants)(r.fg, id, &constants);
        }
        code
    };
    if code != SUCCESS {
        static SAID: AtomicBool = AtomicBool::new(false);
        if !SAID.swap(true, Relaxed) {
            tracing::warn!(code, "XeSS frame generation: a frame could not be tagged; presented as it is (said once)");
        }
        set_enabled(api, r, false);
        if code == DEVICE_OUT_OF_MEMORY {
            update_pressure(r, true);
        }
        // Some may have been tagged (recorded into the list) before the failure.
        return Some([input.depth, input.vectors]);
    }
    r.warped_tag = warped;
    Some([input.depth, input.vectors])
}

/// Keep the proxy alive. Reclaim only idle application copies, never SDK
/// resources or objects held by submitted lists. Query DXGI at low frequency.
fn update_pressure(r: &mut Running, oom: bool) {
    let memory = crate::host::host().and_then(|host| host.video_memory());
    let was = r.pressure.paused;
    r.pressure.sample(memory, oom);
    if was || r.pressure.paused {
        if !was {
            PAUSED.store(true, Release);
        }
        crate::dlssfg::discard_for_xefg();
        if !r.pressure.paused {
            PAUSED.store(false, Release);
        }
    }
    if was != r.pressure.paused {
        tracing::info!(paused = r.pressure.paused, oom, ?memory, "XeFG VRAM pressure transition");
        SHOWN_EACH.store(0, Relaxed);
    }
}

fn report_error(stage: &'static str, code: i32) {
    static COUNT: AtomicU32 = AtomicU32::new(0);
    if COUNT.fetch_add(1, Relaxed) < 20 {
        tracing::warn!(stage, code, "Intel frame generation call failed");
    }
}

fn marker(api: &Api, r: &mut Running, kind: u32) {
    // SAFETY: XeLL is alive and sleep has returned for this ID.
    let code = unsafe { (api.xell_marker)(r.xell, r.id, kind) };
    if code != SUCCESS {
        report_error("XeLL marker", code);
        r.latency_ok = false;
    }
}

/// One sleep per ID, immediately followed by the start of the next frame.
fn sleep(api: &Api, r: &mut Running) {
    if r.slept != Some(r.id) {
        let started = std::time::Instant::now();
        // SAFETY: a live XeLL context.
        let code = unsafe { (api.xell_sleep)(r.xell, r.id) };
        let ms = started.elapsed().as_secs_f32() * 1000.0;
        r.meter.sleep_ms += f64::from(ms);
        r.meter.sleep_longest_ms = r.meter.sleep_longest_ms.max(ms);
        r.slept = Some(r.id);
        r.latency_ok = code == SUCCESS;
        if !r.latency_ok {
            report_error("XeLL sleep", code);
        }
        marker(api, r, XELL_SIMULATION_START);
    }
}

fn set_enabled(api: &Api, r: &mut Running, on: bool) -> bool {
    if r.enabled != on {
        // SAFETY: a live context.
        let code = unsafe { (api.set_enabled)(r.fg, u32::from(on)) };
        if code != SUCCESS {
            report_error("set enabled", code);
            SHOWN_EACH.store(0, Relaxed);
            if code == DEVICE_OUT_OF_MEMORY {
                update_pressure(r, true);
            }
            return false;
        }
        r.enabled = on;
        if !on {
            r.meter.pauses += 1;
            SHOWN_EACH.store(0, Relaxed);
        }
    }
    true
}

/// Right before the present call: the same ID for both Intel libraries.
pub(crate) fn before_present() {
    let mut running = held();
    let Some(r) = running.as_mut() else { return };
    let Some(api) = api() else { return };
    marker(api, r, XELL_RENDERSUBMIT_END);
    marker(api, r, XELL_PRESENT_START);
    // SAFETY: a live proxy and the ID used to tag this frame.
    let code = unsafe { (api.set_present_id)(r.fg, r.id) };
    if code != SUCCESS || !r.latency_ok {
        if code != SUCCESS {
            report_error("present ID", code);
        }
        if code == DEVICE_OUT_OF_MEMORY {
            update_pressure(r, true);
        }
        set_enabled(api, r, false);
    }
}

/// Only a successful, enabled, multi-picture present proves generation.
fn pictures(hr: i32, code: i32, status: &PresentStatus) -> u32 {
    if hr == SUCCESS && code == SUCCESS && status.frame_gen_result == SUCCESS
        && status.is_frame_gen_enabled != 0 && status.frames_presented > 1
    {
        status.frames_presented
    } else {
        0
    }
}

pub(crate) fn after_present(hr: i32) {
    let mut running = held();
    let Some(r) = running.as_mut() else { return };
    let Some(api) = api() else { return };
    marker(api, r, XELL_PRESENT_END);
    let mut status = PresentStatus::default();
    // SAFETY: live context and room for the answer.
    let code = unsafe { (api.last_status)(r.fg, &mut status) };
    let shown = if r.enabled && r.latency_ok { pictures(hr, code, &status) } else { 0 };
    if std::mem::take(&mut r.warped_tag) && shown > 1 {
        static WARP_PRESENTS: AtomicU64 = AtomicU64::new(0);
        let combined = WARP_PRESENTS.fetch_add(1, Relaxed) + 1;
        if combined.is_power_of_two() {
            tracing::info!(combined, shown, id=r.id, "XeFG + Reflex 2: warped frame tagged and interpolation confirmed");
        }
    }
    r.meter.presented(shown);
    crate::overlay::perf::presented_more(u64::from(shown.saturating_sub(1)));
    SHOWN_EACH.store(shown, Relaxed);
    if shown > 1 && GENERATED.fetch_add(u64::from(shown - 1), Relaxed) == 0 {
        tracing::info!(shown, "XeSS frame generation: generating");
    }
    let result = if code == SUCCESS { status.frame_gen_result } else { code };
    if hr == E_OUTOFMEMORY || result == DEVICE_OUT_OF_MEMORY {
        update_pressure(r, true);
    }
    // A switch to exclusive fullscreen can disable the proxy internally.
    // Re-arm only on a subsequent valid dispatch, resetting its history.
    if hr == SUCCESS && code == SUCCESS && result == SUCCESS && status.is_frame_gen_enabled == 0 {
        r.enabled = false;
    }
    if r.enabled && (hr < 0 || result < 0 || !r.latency_ok || r.pressure.paused) {
        report_error("present", if hr < 0 { hr } else { result });
        set_enabled(api, r, false);
    }
    r.id = next_id(r.id);
    sleep(api, r);
}

#[cfg(test)]
mod tests {
    use super::*;

    const HOT: Option<[u64; 4]> = Some([8192 << 20, 8193 << 20, 0, 0]);
    const COOL: Option<[u64; 4]> = Some([8192 << 20, 7936 << 20, 0, 0]);

    #[test]
    fn init_allocates_only_requested_supported_frames() {
        assert_eq!(interpolations(2, 3), Some(1));
        assert_eq!(interpolations(4, 1), Some(1));
        assert_eq!(interpolations(4, 3), Some(3));
        assert_eq!(interpolations(3, 0), None);
        assert_eq!(interpolations(0, 3), None);
        assert_eq!(interpolations(5, 3), None);
    }

    #[test]
    fn ids_are_nonzero_including_wraparound() {
        assert_eq!(next_id(0), 1);
        assert_eq!(next_id(u32::MAX), 1);
        assert_eq!(next_id(1), 2);
    }

    #[test]
    fn budget_spikes_do_not_pause_generation() {
        let mut p = Pressure::default();
        for sample in [HOT, HOT, None, HOT, COOL, HOT, HOT] {
            p.sample(sample, false);
            assert!(!p.paused);
        }
        p.sample(HOT, false);
        assert!(p.paused);
    }

    #[test]
    fn oom_pauses_immediately_and_recovery_needs_sustained_headroom() {
        let mut p = Pressure::default();
        p.sample(None, true);
        assert!(p.paused);
        for sample in [COOL, COOL, COOL, Some([8192 << 20, 7937 << 20, 0, 0]), COOL, COOL, COOL] {
            p.sample(sample, false);
            assert!(p.paused);
        }
        p.sample(COOL, false);
        assert!(!p.paused);
    }

    #[test]
    fn repeated_oom_and_unknown_budget_break_recovery_streaks() {
        let mut p = Pressure::default();
        p.sample(HOT, true);
        for (memory, oom) in [(None, false), (Some([0; 4]), false), (COOL, true)] {
            for _ in 0..3 {
                p.sample(COOL, false);
            }
            p.sample(memory, oom);
            assert!(p.paused);
            assert_eq!(p.streak, 0);
        }
    }

    #[test]
    fn overlay_never_reports_stale_generation() {
        let mut status = PresentStatus { frames_presented: 2, is_frame_gen_enabled: 1, frame_gen_result: 0 };
        assert_eq!(pictures(0, 0, &status), 2);
        assert_eq!(pictures(E_OUTOFMEMORY, 0, &status), 0);
        assert_eq!(pictures(0, 5, &status), 0);
        status.frame_gen_result = DEVICE_OUT_OF_MEMORY;
        assert_eq!(pictures(0, 0, &status), 0);
        status.frame_gen_result = 0;
        status.is_frame_gen_enabled = 0;
        assert_eq!(pictures(0, 0, &status), 0);
        status.is_frame_gen_enabled = 1;
        status.frames_presented = 1;
        assert_eq!(pictures(0, 0, &status), 0);
    }

    #[test]
    fn failed_startup_releases_fg_before_xell_and_preserves_dependency_on_error() {
        static ORDER: AtomicU32 = AtomicU32::new(0);
        unsafe extern "C" fn destroy_fg(_: Handle) -> i32 {
            ORDER.store(1, Relaxed);
            SUCCESS
        }
        unsafe extern "C" fn busy_fg(_: Handle) -> i32 {
            ORDER.store(3, Relaxed);
            -19 // proxy reference still in use
        }
        unsafe extern "C" fn destroy_ll(_: Handle) -> i32 {
            let previous = ORDER.load(Relaxed);
            ORDER.store(previous * 10 + 2, Relaxed);
            SUCCESS
        }
        let guard = |destroy| Startup {
            destroy, xell_destroy: destroy_ll,
            fg: std::ptr::dangling_mut(), xell: std::ptr::dangling_mut(),
        };
        drop(guard(destroy_fg as unsafe extern "C" fn(Handle) -> i32));
        assert_eq!(ORDER.load(Relaxed), 12);
        drop(guard(busy_fg));
        assert_eq!(ORDER.load(Relaxed), 3);
    }

    #[test]
    fn startup_does_not_accept_failed_or_missing_prerequisites() {
        assert_eq!(startup_result("driver", OLD_DRIVER), Some(()));
        for code in [-1, -4, -5, -15, -16, -21, 5] {
            assert_eq!(startup_result("test", code), None);
        }
    }
}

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
