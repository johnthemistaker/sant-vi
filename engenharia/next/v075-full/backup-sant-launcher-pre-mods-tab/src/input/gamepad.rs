//! Driver nativo de DualShock 4 / DualSense (HID USB e Bluetooth) + XInput (DS4Windows / Xbox)
//! em Rust puro sobre DLLs do Windows, sem dependências externas no Cargo.lock.
//!
//! Layout de relatório Sony HID validado diretamente contra `larp-hle/src/modules/gameinput/playstation.rs`:
//! - DualShock 4 (`VID 0x054C`, PIDs `0x05C4`, `0x09CC`, `0x0BA0` dongle):
//!   - Report `0x01` (USB e BT curto): sticks=1, buttons=5, triggers=8
//!   - Report `0x11` (BT completo): sticks=3, buttons=7, triggers=10
//! - DualSense (`VID 0x054C`, PIDs `0x0CE6`, `0x0DF2`):
//!   - Report `0x01` (USB): sticks=1, triggers=5, buttons=8
//!   - Report `0x01` (BT curto): sticks=1, buttons=5, triggers=8
//!   - Report `0x31` (BT completo): sticks=2, triggers=6, buttons=9

use crate::input::NavAction;
use std::ffi::c_void;
use std::sync::{
    Arc, Mutex,
    atomic::{AtomicBool, Ordering},
};
use std::time::{Duration, Instant};

const SONY_VID: u16 = 0x054C;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum PadKind {
    #[default]
    None,
    DualShock4,
    DualSense,
    XInput,
}

impl PadKind {
    pub fn label(self) -> &'static str {
        match self {
            Self::None => "Nenhum controle detectado",
            Self::DualShock4 => "DualShock 4 (HID nativo)",
            Self::DualSense => "DualSense (HID nativo)",
            Self::XInput => "Controle XInput (DS4Windows / Xbox)",
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct PadButtons {
    pub up: bool,
    pub down: bool,
    pub left: bool,
    pub right: bool,
    pub cross: bool,    // ✕ / A
    pub circle: bool,   // ○ / B
    pub square: bool,   // □ / X
    pub triangle: bool, // △ / Y
    pub l1: bool,
    pub r1: bool,
    pub l2: bool,
    pub r2: bool,
    pub share: bool,
    pub options: bool,
    pub l3: bool,
    pub r3: bool,
    pub touchpad: bool,
}

#[allow(dead_code)]
#[derive(Clone, Debug, Default)]
pub struct LivePadSnapshot {
    pub connected: bool,
    pub kind: PadKind,
    pub transport: &'static str,
    pub buttons: PadButtons,
    pub lx: f32,
    pub ly: f32,
    pub rx: f32,
    pub ry: f32,
    pub l2_analog: f32,
    pub r2_analog: f32,
}

struct RepeatState {
    held: bool,
    next_fire: Instant,
}

impl RepeatState {
    fn new() -> Self {
        Self {
            held: false,
            next_fire: Instant::now(),
        }
    }

    fn update(&mut self, active: bool, now: Instant) -> bool {
        if !active {
            self.held = false;
            return false;
        }
        if !self.held {
            self.held = true;
            self.next_fire = now + Duration::from_millis(310);
            true
        } else if now >= self.next_fire {
            self.next_fire = now + Duration::from_millis(92);
            true
        } else {
            false
        }
    }
}

pub struct GamepadManager {
    shared: Arc<Mutex<LivePadSnapshot>>,
    stop: Arc<AtomicBool>,
    prev: PadButtons,
    rep_up: RepeatState,
    rep_down: RepeatState,
    rep_left: RepeatState,
    rep_right: RepeatState,
}

impl GamepadManager {
    pub fn start() -> Self {
        let shared = Arc::new(Mutex::new(LivePadSnapshot::default()));
        let stop = Arc::new(AtomicBool::new(false));
        if !cfg!(test) {
            let shared_bg = Arc::clone(&shared);
            let stop_bg = Arc::clone(&stop);

            std::thread::Builder::new()
                .name("lancador-gamepad".into())
                .spawn(move || poll_loop(shared_bg, stop_bg))
                .ok();
        }

        Self {
            shared,
            stop,
            prev: PadButtons::default(),
            rep_up: RepeatState::new(),
            rep_down: RepeatState::new(),
            rep_left: RepeatState::new(),
            rep_right: RepeatState::new(),
        }
    }

    pub fn snapshot(&self) -> LivePadSnapshot {
        self.shared
            .lock()
            .map(|g| g.clone())
            .unwrap_or_default()
    }

    pub fn poll_actions(&mut self, window_focused: bool) -> Vec<NavAction> {
        let snap = self.snapshot();
        if !snap.connected || !window_focused {
            self.prev = snap.buttons;
            self.rep_up.held = false;
            self.rep_down.held = false;
            self.rep_left.held = false;
            self.rep_right.held = false;
            return Vec::new();
        }

        let now = Instant::now();
        let b = snap.buttons;
        let deadzone = 0.42;
        let dir_up = b.up || snap.ly < -deadzone;
        let dir_down = b.down || snap.ly > deadzone;
        let dir_left = b.left || snap.lx < -deadzone;
        let dir_right = b.right || snap.lx > deadzone;

        let mut out = Vec::new();
        if self.rep_up.update(dir_up, now) {
            out.push(NavAction::Up);
        }
        if self.rep_down.update(dir_down, now) {
            out.push(NavAction::Down);
        }
        if self.rep_left.update(dir_left, now) {
            out.push(NavAction::Left);
        }
        if self.rep_right.update(dir_right, now) {
            out.push(NavAction::Right);
        }

        let rising = |now_b: bool, prev_b: bool| now_b && !prev_b;
        if rising(b.cross, self.prev.cross) {
            out.push(NavAction::Confirm);
        }
        if rising(b.circle, self.prev.circle) {
            out.push(NavAction::Back);
        }
        if rising(b.square, self.prev.square) {
            out.push(NavAction::SquareAction);
        }
        if rising(b.triangle, self.prev.triangle) {
            out.push(NavAction::TriangleAction);
        }
        if rising(b.l1, self.prev.l1) {
            out.push(NavAction::PrevTab);
        }
        if rising(b.r1, self.prev.r1) {
            out.push(NavAction::NextTab);
        }
        if rising(b.l2, self.prev.l2) {
            out.push(NavAction::PrevGroup);
        }
        if rising(b.r2, self.prev.r2) {
            out.push(NavAction::NextGroup);
        }
        if rising(b.options, self.prev.options) {
            out.push(NavAction::Options);
        }

        if snap.ry.abs() > 0.25 {
            out.push(NavAction::Scroll(-snap.ry * 18.0));
        }

        self.prev = b;
        out
    }
}

impl Drop for GamepadManager {
    fn drop(&mut self) {
        self.stop.store(true, Ordering::Relaxed);
    }
}

// ---------- Decodificador puro dos relatórios HID Sony ----------

pub fn decode_sony_report(kind: PadKind, report: &[u8], bluetooth: bool) -> Option<LivePadSnapshot> {
    let report_id = *report.first()?;
    let (sticks, triggers, buttons) = match (kind, report_id, bluetooth) {
        (PadKind::DualShock4, 0x01, _) => (1usize, 8usize, 5usize),
        (PadKind::DualShock4, 0x11, _) => (3usize, 10usize, 7usize),
        (PadKind::DualSense, 0x01, false) => (1usize, 5usize, 8usize),
        (PadKind::DualSense, 0x01, true) => (1usize, 8usize, 5usize),
        (PadKind::DualSense, 0x31, true) => (2usize, 6usize, 9usize),
        _ => return None,
    };

    if report.len() < sticks + 4 || report.len() < triggers + 2 || report.len() < buttons + 3 {
        return None;
    }

    let norm_axis = |v: u8| ((f32::from(v) - 127.5) / 127.5).clamp(-1.0, 1.0);
    let lx = norm_axis(report[sticks]);
    let ly = norm_axis(report[sticks + 1]);
    let rx = norm_axis(report[sticks + 2]);
    let ry = norm_axis(report[sticks + 3]);

    let l2_analog = f32::from(report[triggers]) / 255.0;
    let r2_analog = f32::from(report[triggers + 1]) / 255.0;

    let b0 = report[buttons];
    let b1 = report[buttons + 1];
    let b2 = report[buttons + 2];

    let hat = b0 & 0x0F;
    let up = matches!(hat, 0 | 1 | 7);
    let right = matches!(hat, 1 | 2 | 3);
    let down = matches!(hat, 3 | 4 | 5);
    let left = matches!(hat, 5 | 6 | 7);

    Some(LivePadSnapshot {
        connected: true,
        kind,
        transport: if bluetooth || report_id == 0x11 || report_id == 0x31 {
            "Bluetooth"
        } else {
            "USB"
        },
        buttons: PadButtons {
            up,
            down,
            left,
            right,
            square: (b0 & 0x10) != 0,
            cross: (b0 & 0x20) != 0,
            circle: (b0 & 0x40) != 0,
            triangle: (b0 & 0x80) != 0,
            l1: (b1 & 0x01) != 0,
            r1: (b1 & 0x02) != 0,
            l2: (b1 & 0x04) != 0 || l2_analog > 0.45,
            r2: (b1 & 0x08) != 0 || r2_analog > 0.45,
            share: (b1 & 0x10) != 0,
            options: (b1 & 0x20) != 0,
            l3: (b1 & 0x40) != 0,
            r3: (b1 & 0x80) != 0,
            touchpad: (b2 & 0x02) != 0,
        },
        lx,
        ly,
        rx,
        ry,
        l2_analog,
        r2_analog,
    })
}

// ---------- FFI dinâmico (Windows kernel32 / xinput / hid / setupapi) ----------

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct Guid {
    data1: u32,
    data2: u16,
    data3: u16,
    data4: [u8; 8],
}

#[repr(C)]
#[derive(Clone, Copy)]
struct SpDeviceInterfaceData {
    cb_size: u32,
    interface_class_guid: Guid,
    flags: u32,
    reserved: usize,
}

#[repr(C)]
#[derive(Clone, Copy)]
struct HiddAttributes {
    size: u32,
    vendor_id: u16,
    product_id: u16,
    version_number: u16,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct HidpCaps {
    usage: u16,
    usage_page: u16,
    input_report_byte_length: u16,
    output_report_byte_length: u16,
    feature_report_byte_length: u16,
    reserved: [u16; 17],
    number_link_collection_nodes: u16,
    number_input_button_caps: u16,
    number_input_value_caps: u16,
    number_input_data_indices: u16,
    number_output_button_caps: u16,
    number_output_value_caps: u16,
    number_output_data_indices: u16,
    number_feature_button_caps: u16,
    number_feature_value_caps: u16,
    number_feature_data_indices: u16,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct XInputGamepad {
    buttons: u16,
    left_trigger: u8,
    right_trigger: u8,
    thumb_lx: i16,
    thumb_ly: i16,
    thumb_rx: i16,
    thumb_ry: i16,
}

#[repr(C)]
#[derive(Clone, Copy, Default)]
struct XInputState {
    packet_number: u32,
    gamepad: XInputGamepad,
}

#[repr(C)]
struct Overlapped {
    internal: usize,
    internal_high: usize,
    offset: u32,
    offset_high: u32,
    h_event: *mut c_void,
}

#[link(name = "kernel32")]
unsafe extern "system" {
    fn LoadLibraryA(name: *const u8) -> *mut c_void;
    fn GetProcAddress(module: *mut c_void, name: *const u8) -> *mut c_void;
    fn CreateFileW(
        name: *const u16,
        access: u32,
        share: u32,
        sec: *mut c_void,
        disp: u32,
        flags: u32,
        tmpl: *mut c_void,
    ) -> *mut c_void;
    fn ReadFile(
        handle: *mut c_void,
        buf: *mut u8,
        len: u32,
        read: *mut u32,
        overlapped: *mut Overlapped,
    ) -> i32;
    fn CreateEventW(sec: *mut c_void, manual: i32, initial: i32, name: *const u16) -> *mut c_void;
    fn WaitForSingleObject(handle: *mut c_void, ms: u32) -> u32;
    fn GetOverlappedResult(
        file: *mut c_void,
        overlapped: *mut Overlapped,
        transferred: *mut u32,
        wait: i32,
    ) -> i32;
    fn CancelIo(handle: *mut c_void) -> i32;
    fn CloseHandle(handle: *mut c_void) -> i32;
    fn GetLastError() -> u32;
}

type FnXInputGetState = unsafe extern "system" fn(u32, *mut XInputState) -> u32;
type FnHidDGetHidGuid = unsafe extern "system" fn(*mut Guid);
type FnHidDGetAttributes = unsafe extern "system" fn(*mut c_void, *mut HiddAttributes) -> u8;
type FnHidDGetPreparsedData = unsafe extern "system" fn(*mut c_void, *mut *mut c_void) -> u8;
type FnHidDFreePreparsedData = unsafe extern "system" fn(*mut c_void) -> u8;
type FnHidPGetCaps = unsafe extern "system" fn(*mut c_void, *mut HidpCaps) -> i32;
type FnSetupDiGetClassDevsW =
    unsafe extern "system" fn(*const Guid, *const u16, *mut c_void, u32) -> *mut c_void;
type FnSetupDiEnumDeviceInterfaces = unsafe extern "system" fn(
    *mut c_void,
    *mut c_void,
    *const Guid,
    u32,
    *mut SpDeviceInterfaceData,
) -> i32;
type FnSetupDiGetDeviceInterfaceDetailW = unsafe extern "system" fn(
    *mut c_void,
    *mut SpDeviceInterfaceData,
    *mut u8,
    u32,
    *mut u32,
    *mut c_void,
) -> i32;
type FnSetupDiDestroyDeviceInfoList = unsafe extern "system" fn(*mut c_void) -> i32;

struct DynApis {
    xinput_get_state: Option<FnXInputGetState>,
    hid_get_guid: Option<FnHidDGetHidGuid>,
    hid_get_attrs: Option<FnHidDGetAttributes>,
    hid_get_preparsed: Option<FnHidDGetPreparsedData>,
    hid_free_preparsed: Option<FnHidDFreePreparsedData>,
    hid_get_caps: Option<FnHidPGetCaps>,
    setup_get_devs: Option<FnSetupDiGetClassDevsW>,
    setup_enum_iface: Option<FnSetupDiEnumDeviceInterfaces>,
    setup_get_detail: Option<FnSetupDiGetDeviceInterfaceDetailW>,
    setup_destroy: Option<FnSetupDiDestroyDeviceInfoList>,
}

unsafe fn load_sym<T: Copy>(dll: *mut c_void, name: &[u8]) -> Option<T> {
    if dll.is_null() {
        return None;
    }
    let ptr = unsafe { GetProcAddress(dll, name.as_ptr()) };
    if ptr.is_null() {
        None
    } else {
        Some(unsafe { std::mem::transmute_copy(&ptr) })
    }
}

impl DynApis {
    fn load() -> Self {
        unsafe {
            let mut xinput = LoadLibraryA(b"xinput1_4.dll\0".as_ptr());
            if xinput.is_null() {
                xinput = LoadLibraryA(b"xinput9_1_0.dll\0".as_ptr());
            }
            let hid = LoadLibraryA(b"hid.dll\0".as_ptr());
            let setup = LoadLibraryA(b"setupapi.dll\0".as_ptr());
            Self {
                xinput_get_state: load_sym(xinput, b"XInputGetState\0"),
                hid_get_guid: load_sym(hid, b"HidD_GetHidGuid\0"),
                hid_get_attrs: load_sym(hid, b"HidD_GetAttributes\0"),
                hid_get_preparsed: load_sym(hid, b"HidD_GetPreparsedData\0"),
                hid_free_preparsed: load_sym(hid, b"HidD_FreePreparsedData\0"),
                hid_get_caps: load_sym(hid, b"HidP_GetCaps\0"),
                setup_get_devs: load_sym(setup, b"SetupDiGetClassDevsW\0"),
                setup_enum_iface: load_sym(setup, b"SetupDiEnumDeviceInterfaces\0"),
                setup_get_detail: load_sym(setup, b"SetupDiGetDeviceInterfaceDetailW\0"),
                setup_destroy: load_sym(setup, b"SetupDiDestroyDeviceInfoList\0"),
            }
        }
    }
}

struct OpenSonyHid {
    handle: *mut c_void,
    event: *mut c_void,
    kind: PadKind,
    report_len: usize,
    bluetooth: bool,
}

impl Drop for OpenSonyHid {
    fn drop(&mut self) {
        unsafe {
            if !self.handle.is_null() && self.handle as isize != -1 {
                CancelIo(self.handle);
                CloseHandle(self.handle);
            }
            if !self.event.is_null() {
                CloseHandle(self.event);
            }
        }
    }
}

fn try_open_sony_hid(apis: &DynApis) -> Option<OpenSonyHid> {
    let get_guid = apis.hid_get_guid?;
    let get_attrs = apis.hid_get_attrs?;
    let get_pre = apis.hid_get_preparsed?;
    let free_pre = apis.hid_free_preparsed?;
    let get_caps = apis.hid_get_caps?;
    let get_devs = apis.setup_get_devs?;
    let enum_iface = apis.setup_enum_iface?;
    let get_detail = apis.setup_get_detail?;
    let destroy = apis.setup_destroy?;

    const DIGCF_PRESENT: u32 = 0x02;
    const DIGCF_DEVICEINTERFACE: u32 = 0x10;
    const GENERIC_READ: u32 = 0x8000_0000;
    const FILE_SHARE_READ_WRITE: u32 = 0x01 | 0x02;
    const OPEN_EXISTING: u32 = 3;
    const FILE_FLAG_OVERLAPPED: u32 = 0x4000_0000;

    unsafe {
        let mut guid = Guid::default();
        get_guid(&mut guid);
        let devs = get_devs(&guid, std::ptr::null(), std::ptr::null_mut(), DIGCF_PRESENT | DIGCF_DEVICEINTERFACE);
        if devs.is_null() || devs as isize == -1 {
            return None;
        }

        let mut index = 0u32;
        let mut found = None;
        loop {
            let mut iface = SpDeviceInterfaceData {
                cb_size: std::mem::size_of::<SpDeviceInterfaceData>() as u32,
                interface_class_guid: Guid::default(),
                flags: 0,
                reserved: 0,
            };
            if enum_iface(devs, std::ptr::null_mut(), &guid, index, &mut iface) == 0 {
                break;
            }
            index += 1;

            let mut needed = 0u32;
            get_detail(devs, &mut iface, std::ptr::null_mut(), 0, &mut needed, std::ptr::null_mut());
            if needed < 8 || needed > 8192 {
                continue;
            }
            let mut buf = vec![0u8; needed as usize];
            // cbSize de SP_DEVICE_INTERFACE_DETAIL_DATA_W em x64 é 8 bytes
            buf[0..4].copy_from_slice(&8u32.to_le_bytes());
            if get_detail(devs, &mut iface, buf.as_mut_ptr(), needed, &mut needed, std::ptr::null_mut()) == 0 {
                continue;
            }
            let path_ptr = buf.as_ptr().add(4) as *const u16;
            let handle = CreateFileW(
                path_ptr,
                GENERIC_READ,
                FILE_SHARE_READ_WRITE,
                std::ptr::null_mut(),
                OPEN_EXISTING,
                FILE_FLAG_OVERLAPPED,
                std::ptr::null_mut(),
            );
            if handle.is_null() || handle as isize == -1 {
                continue;
            }

            let mut attrs = HiddAttributes {
                size: std::mem::size_of::<HiddAttributes>() as u32,
                vendor_id: 0,
                product_id: 0,
                version_number: 0,
            };
            let kind = if get_attrs(handle, &mut attrs) != 0 && attrs.vendor_id == SONY_VID {
                match attrs.product_id {
                    0x05C4 | 0x09CC | 0x0BA0 => Some(PadKind::DualShock4),
                    0x0CE6 | 0x0DF2 => Some(PadKind::DualSense),
                    _ => None,
                }
            } else {
                None
            };

            let Some(kind) = kind else {
                CloseHandle(handle);
                continue;
            };

            let mut preparsed = std::ptr::null_mut();
            let mut report_len = 64usize;
            if get_pre(handle, &mut preparsed) != 0 && !preparsed.is_null() {
                let mut caps = HidpCaps::default();
                if get_caps(preparsed, &mut caps) >= 0 && caps.input_report_byte_length > 0 {
                    report_len = caps.input_report_byte_length as usize;
                }
                free_pre(preparsed);
            }

            let bluetooth = report_len > 64;
            let event = CreateEventW(std::ptr::null_mut(), 1, 0, std::ptr::null());
            found = Some(OpenSonyHid {
                handle,
                event,
                kind,
                report_len: report_len.clamp(16, 128),
                bluetooth,
            });
            break;
        }

        destroy(devs);
        found
    }
}

fn read_xinput(apis: &DynApis) -> Option<LivePadSnapshot> {
    let f = apis.xinput_get_state?;
    for slot in 0..4u32 {
        let mut st = XInputState::default();
        if unsafe { f(slot, &mut st) } == 0 {
            let g = st.gamepad;
            let norm = |v: i16| (f32::from(v) / 32767.0).clamp(-1.0, 1.0);
            let l2_a = f32::from(g.left_trigger) / 255.0;
            let r2_a = f32::from(g.right_trigger) / 255.0;
            return Some(LivePadSnapshot {
                connected: true,
                kind: PadKind::XInput,
                transport: "XInput",
                buttons: PadButtons {
                    up: (g.buttons & 0x0001) != 0,
                    down: (g.buttons & 0x0002) != 0,
                    left: (g.buttons & 0x0004) != 0,
                    right: (g.buttons & 0x0008) != 0,
                    options: (g.buttons & 0x0010) != 0,
                    share: (g.buttons & 0x0020) != 0,
                    l3: (g.buttons & 0x0040) != 0,
                    r3: (g.buttons & 0x0080) != 0,
                    l1: (g.buttons & 0x0100) != 0,
                    r1: (g.buttons & 0x0200) != 0,
                    cross: (g.buttons & 0x1000) != 0,
                    circle: (g.buttons & 0x2000) != 0,
                    square: (g.buttons & 0x4000) != 0,
                    triangle: (g.buttons & 0x8000) != 0,
                    l2: l2_a > 0.45,
                    r2: r2_a > 0.45,
                    touchpad: false,
                },
                lx: norm(g.thumb_lx),
                ly: -norm(g.thumb_ly), // XInput Y é positivo para cima; normalizamos para +baixo como HID
                rx: norm(g.thumb_rx),
                ry: -norm(g.thumb_ry),
                l2_analog: l2_a,
                r2_analog: r2_a,
            });
        }
    }
    None
}

fn poll_loop(shared: Arc<Mutex<LivePadSnapshot>>, stop: Arc<AtomicBool>) {
    let apis = DynApis::load();
    let mut sony: Option<OpenSonyHid> = None;
    let mut last_scan = Instant::now() - Duration::from_secs(5);
    let mut buf = vec![0u8; 128];

    while !stop.load(Ordering::Relaxed) {
        // 1. Preferir DualShock 4 / DualSense HID nativo quando presente (se XInput não estiver remapeando)
        if sony.is_none() && last_scan.elapsed() >= Duration::from_millis(1200) {
            sony = try_open_sony_hid(&apis);
            last_scan = Instant::now();
        }

        if let Some(dev) = &sony {
            buf.resize(dev.report_len, 0);
            let mut ov = Overlapped {
                internal: 0,
                internal_high: 0,
                offset: 0,
                offset_high: 0,
                h_event: dev.event,
            };
            let mut read = 0u32;
            let ok = unsafe {
                ReadFile(
                    dev.handle,
                    buf.as_mut_ptr(),
                    dev.report_len as u32,
                    &mut read,
                    &mut ov,
                )
            };
            let got_bytes = if ok != 0 {
                Some(read as usize)
            } else {
                let err = unsafe { GetLastError() };
                if err == 997 {
                    // ERROR_IO_PENDING
                    let w = unsafe { WaitForSingleObject(dev.event, 16) };
                    if w == 0 {
                        let mut xfer = 0u32;
                        if unsafe { GetOverlappedResult(dev.handle, &mut ov, &mut xfer, 0) } != 0 {
                            Some(xfer as usize)
                        } else {
                            None
                        }
                    } else {
                        unsafe {
                            CancelIo(dev.handle);
                        }
                        Some(0)
                    }
                } else {
                    // Dispositivo desconectado
                    None
                }
            };

            match got_bytes {
                Some(n) if n > 0 => {
                    if let Some(snap) = decode_sony_report(dev.kind, &buf[..n], dev.bluetooth) {
                        if let Ok(mut g) = shared.lock() {
                            *g = snap;
                        }
                    }
                    continue;
                }
                Some(_) => {
                    // Timeout sem novo pacote; verificar XInput também se quiser ou aguardar próximo frame
                    continue;
                }
                None => {
                    sony = None;
                    if let Ok(mut g) = shared.lock() {
                        *g = LivePadSnapshot::default();
                    }
                }
            }
        }

        // 2. Fallback XInput (DS4Windows, Steam Input ou controle Xbox)
        if let Some(snap) = read_xinput(&apis) {
            if let Ok(mut g) = shared.lock() {
                *g = snap;
            }
            std::thread::sleep(Duration::from_millis(10));
        } else {
            if let Ok(mut g) = shared.lock() {
                if g.connected {
                    *g = LivePadSnapshot::default();
                }
            }
            std::thread::sleep(Duration::from_millis(60));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn ds4_triggers_fire_once_without_switching_save_tabs() {
        let mut pad = GamepadManager::start();
        let mut report = [0u8; 64];
        report[0] = 1;
        report[1..5].fill(128);
        report[5] = 8;
        for (index, action) in [(9, NavAction::NextGroup), (8, NavAction::PrevGroup)] {
            report[8..10].fill(0);
            report[index] = 255;
            *pad.shared.lock().unwrap() = decode_sony_report(PadKind::DualShock4, &report, false).unwrap();
            assert_eq!(pad.poll_actions(true), vec![action]);
            assert!(pad.poll_actions(true).is_empty());
        }
    }

    #[test]
    fn decodes_ds4_usb_and_bluetooth_reports() {
        // USB 0x01: sticks at 1..5, buttons at 5..8, triggers at 8..10
        let mut usb = [0u8; 64];
        usb[0] = 0x01;
        usb[1] = 128;
        usb[2] = 128;
        usb[3] = 128;
        usb[4] = 128;
        usb[5] = 0x20 | 0x02; // Cross + D-pad Right
        usb[6] = 0x02; // R1
        usb[8] = 200; // L2 analog
        let snap = decode_sony_report(PadKind::DualShock4, &usb, false).unwrap();
        assert!(snap.buttons.cross);
        assert!(snap.buttons.right);
        assert!(snap.buttons.r1);
        assert!(snap.buttons.l2);
        assert!(!snap.buttons.circle);

        // BT 0x11: sticks at 3..7, buttons at 7..10, triggers at 10..12
        let mut bt = [0u8; 78];
        bt[0] = 0x11;
        bt[3] = 128;
        bt[4] = 0; // Left stick full UP
        bt[5] = 128;
        bt[6] = 128;
        bt[7] = 0x40 | 0x08; // Circle + neutral hat
        bt[8] = 0x20; // Options
        let snap_bt = decode_sony_report(PadKind::DualShock4, &bt, true).unwrap();
        assert_eq!(snap_bt.transport, "Bluetooth");
        assert!(snap_bt.buttons.circle);
        assert!(snap_bt.buttons.options);
        assert!(snap_bt.ly < -0.9);
    }
}
