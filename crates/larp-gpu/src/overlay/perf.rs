//! The performance panel, in the output's top left corner
//! ([`super::show_in_corner`]): the title's frame rate and frame time over
//! the last second (with the rate frame generation presents at, while it
//! runs, in brackets after the title's) and a graph of the last frames'
//! times, the same pair
//! for the slowest hundredth and thousandth of the last minute's frames and
//! for its longest frame, how busy the card is and what a frame copies, how
//! busy the processors are (this process and the whole PC), the
//! process's and the card's memory (the card's as use / the limit of the
//! kept textures / budget), what of the card's memory each of the layer's
//! pools holds (`crate::hostmem`), and the host pipelines made and being
//! made. Toggled with F9 (`larp_hle`'s
//! gameinput), shown from the start with `LARP_PERF_OVERLAY=1`. The
//! settings menu, in the middle, shows beside it.
//!
//! Hidden, a present reads one atomic here. Shown, each of the title's
//! frames at the host's present notes its time ([`frame`]), and four times a
//! second a worker makes and draws the panel from the recorded times, the
//! frame line's figures ([`second`]), and the system's memory queries.

use std::sync::atomic::{AtomicU32, AtomicU64, Ordering};

/// The panel's size: off, compact telemetry strip, or full.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Size {
    Off = 0,
    Simple = 1,
    Full = 2,
}

impl Size {
    pub fn of(n: u32) -> Size {
        match n % 3 {
            1 => Size::Simple,
            2 => Size::Full,
            _ => Size::Off,
        }
    }
}

/// Presses of F9 so far (`Size::of(TOGGLES)` cycles Off -> Simple -> Full -> Off);
/// [`UNREAD`] until the environment was read.
static TOGGLES: AtomicU32 = AtomicU32::new(UNREAD);
const UNREAD: u32 = u32::MAX;

/// [`TOGGLES`], read from the environment the first time.
fn toggles() -> u32 {
    let t = TOGGLES.load(Ordering::Acquire);
    if t != UNREAD {
        return t;
    }
    let start = match std::env::var("LARP_PERF_OVERLAY")
        .unwrap_or_default()
        .trim()
        .to_ascii_lowercase()
        .as_str()
    {
        "" | "0" | "off" => Size::Off,
        "mini" | "small" | "simple" => Size::Simple,
        _ => Size::Full,
    };
    let _ = TOGGLES.compare_exchange(UNREAD, start as u32, Ordering::AcqRel, Ordering::Acquire);
    TOGGLES.load(Ordering::Acquire)
}

/// Current F9 mode, shared with the settings menu.
pub fn size() -> Size {
    Size::of(toggles())
}

/// Select a mode while invalidating stale worker results under the sampler lock.
pub fn set_size(size: Size) {
    toggles();
    let mut held = sampler::lock();
    let old = TOGGLES.load(Ordering::Acquire);
    if Size::of(old) == size {
        return;
    }
    let next = old.wrapping_add((size as u32 + 3 - old % 3) % 3);
    TOGGLES.store(next, Ordering::Release);
    if size == Size::Off {
        *held = None;
        sampler::clear();
        super::hide_corner();
    } else if let Some(s) = held.as_mut() {
        s.switch_session(next);
    }
}

/// Cycles the performance overlay: Off -> Simple -> Full -> Off.
pub fn toggle() {
    set_size(Size::of(size() as u32 + 1));
}

#[path = "hardware.rs"]
mod hardware;
#[path = "perf_sensors.rs"]
mod sensors;

/// Swap chain presents so far, on either path (the title's frames, and
/// frame generation's own with them).
static PRESENTS: AtomicU64 = AtomicU64::new(0);

/// A swap chain present was made.
pub(crate) fn presented() {
    PRESENTS.fetch_add(1, Ordering::Relaxed);
}

/// Frames shown by a present beyond the one it was given: those Streamline's
/// frame generation adds to it.
pub(crate) fn presented_more(n: u64) {
    PRESENTS.fetch_add(n, Ordering::Relaxed);
}

/// The frame line's figures of its last second, as f32 bits (NaN before
/// the first): the card's busy share in percent, and the megabytes of title
/// memory a frame copied.
static BUSY: AtomicU32 = AtomicU32::new(u32::MAX);
static COPIED: AtomicU32 = AtomicU32::new(u32::MAX);

/// The frame line's figures of the second just counted (`host`'s meter).
pub(crate) fn second(busy_percent: f64, copied_mb: f64) {
    BUSY.store((busy_percent as f32).to_bits(), Ordering::Relaxed);
    COPIED.store((copied_mb as f32).to_bits(), Ordering::Relaxed);
}

/// CPU use over the last second or more: this process's and the whole PC's,
/// in percent of all the PC's logical processors, and the busiest thread of
/// this process, in percent of one processor (near 100% that thread is what
/// holds the frame rate back). `None` until two readings a second apart.
fn cpu_percent() -> Option<(f32, f32, f32)> {
    use std::sync::Mutex;
    use std::time::Instant;

    /// One reading: when, this process's kernel + user time, and the PC's
    /// idle and kernel + user time (all in 100 ns units).
    #[derive(Clone, Copy)]
    struct Reading {
        at: Instant,
        process: u64,
        idle: u64,
        total: u64,
    }
    /// The last reading, the figures of the last full second, and each
    /// thread's kernel + user time at the last reading.
    static LAST: Mutex<(Option<Reading>, Option<(f32, f32, f32)>, Vec<(u32, u64)>)> =
        Mutex::new((None, None, Vec::new()));

    /// Each thread of this process: its id and kernel + user time (100 ns units).
    /// Uses `NtQuerySystemInformation(SystemProcessInformation)` directly instead
    /// of `CreateToolhelp32Snapshot(TH32CS_SNAPTHREAD)` so it avoids mapping and
    /// unmapping a kernel section (`ZwUnmapViewOfSection`) and ~100 OpenThread
    /// syscalls every second while the F9 overlay is open.
    #[cfg(all(windows, target_arch = "x86_64"))]
    fn threads() -> Vec<(u32, u64)> {
        use std::ffi::c_void;
        use windows_sys::Win32::System::Threading::GetCurrentProcessId;

        #[link(name = "ntdll", kind = "raw-dylib")]
        unsafe extern "system" {
            fn NtQuerySystemInformation(
                class: u32,
                info: *mut c_void,
                len: u32,
                ret_len: *mut u32,
            ) -> i32;
        }

        const SYSTEM_PROCESS_INFORMATION: u32 = 5;
        const STATUS_INFO_LENGTH_MISMATCH: i32 = -1073741820; // 0xC0000004
        static BUF: Mutex<Vec<u8>> = Mutex::new(Vec::new());
        let mut buf = BUF
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        if buf.len() < 256 * 1024 {
            buf.resize(256 * 1024, 0);
        }
        let mut ret_len = 0u32;
        let mut ok = false;
        for _ in 0..4 {
            // SAFETY: querying SystemProcessInformation into a reusable buffer.
            let st = unsafe {
                NtQuerySystemInformation(
                    SYSTEM_PROCESS_INFORMATION,
                    buf.as_mut_ptr().cast(),
                    buf.len() as u32,
                    &mut ret_len,
                )
            };
            if st >= 0 {
                ok = true;
                break;
            }
            if st == STATUS_INFO_LENGTH_MISMATCH {
                let next_len = (ret_len as usize).max(buf.len() * 2).min(32 * 1024 * 1024);
                buf.resize(next_len, 0);
            } else {
                break;
            }
        }
        let mut out = Vec::new();
        if !ok {
            return out;
        }
        // SAFETY: plain process ID query.
        let me = unsafe { GetCurrentProcessId() } as usize;
        let mut off = 0usize;
        while off + 0x100 <= buf.len() {
            let next_off = u32::from_ne_bytes(buf[off..off + 4].try_into().unwrap()) as usize;
            let num_threads =
                u32::from_ne_bytes(buf[off + 4..off + 8].try_into().unwrap()) as usize;
            let pid = usize::from_ne_bytes(buf[off + 0x68..off + 0x70].try_into().unwrap());
            if pid == me {
                out.reserve(num_threads);
                let threads_base = off + 0x100;
                for i in 0..num_threads {
                    let t_off = threads_base + i * 0x50;
                    if t_off + 0x50 > buf.len() {
                        break;
                    }
                    let kernel =
                        i64::from_ne_bytes(buf[t_off..t_off + 8].try_into().unwrap()).max(0) as u64;
                    let user = i64::from_ne_bytes(buf[t_off + 8..t_off + 16].try_into().unwrap())
                        .max(0) as u64;
                    let tid =
                        usize::from_ne_bytes(buf[t_off + 0x30..t_off + 0x38].try_into().unwrap())
                            as u32;
                    if tid != 0 {
                        out.push((tid, kernel.saturating_add(user)));
                    }
                }
                break;
            }
            if next_off == 0 {
                break;
            }
            off = off.saturating_add(next_off);
        }
        out
    }
    #[cfg(not(all(windows, target_arch = "x86_64")))]
    fn threads() -> Vec<(u32, u64)> {
        Vec::new()
    }

    #[cfg(windows)]
    fn read() -> Option<Reading> {
        use windows_sys::Win32::Foundation::FILETIME;
        use windows_sys::Win32::System::Threading::{
            GetCurrentProcess, GetProcessTimes, GetSystemTimes,
        };
        let ticks = |f: FILETIME| (u64::from(f.dwHighDateTime) << 32) | u64::from(f.dwLowDateTime);
        let zero = FILETIME {
            dwLowDateTime: 0,
            dwHighDateTime: 0,
        };
        let (mut created, mut exited, mut kernel, mut user) = (zero, zero, zero, zero);
        let (mut idle, mut sys_kernel, mut sys_user) = (zero, zero, zero);
        // SAFETY: plain queries filling the FILETIMEs given.
        let ok = unsafe {
            GetProcessTimes(
                GetCurrentProcess(),
                &mut created,
                &mut exited,
                &mut kernel,
                &mut user,
            ) != 0
                && GetSystemTimes(&mut idle, &mut sys_kernel, &mut sys_user) != 0
        };
        // The PC's kernel time includes its idle time.
        ok.then(|| Reading {
            at: Instant::now(),
            process: ticks(kernel) + ticks(user),
            idle: ticks(idle),
            total: ticks(sys_kernel) + ticks(sys_user),
        })
    }
    #[cfg(not(windows))]
    fn read() -> Option<Reading> {
        None
    }

    let mut last = LAST
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let now = read()?;
    match last.0 {
        Some(before) if now.at.duration_since(before.at).as_secs_f32() >= 1.0 => {
            let total = now.total.saturating_sub(before.total);
            let wall = now.at.duration_since(before.at).as_secs_f64() * 1e7;
            let threads = threads();
            if total > 0 {
                let busy = total.saturating_sub(now.idle.saturating_sub(before.idle));
                let process = now.process.saturating_sub(before.process);
                let pct = |part: u64| (part as f64 * 100.0 / total as f64).clamp(0.0, 100.0) as f32;
                let busiest = threads
                    .iter()
                    .filter_map(|&(id, t)| {
                        last.2
                            .iter()
                            .find(|p| p.0 == id)
                            .map(|p| t.saturating_sub(p.1))
                    })
                    .max()
                    .unwrap_or(0);
                let one_core = (busiest as f64 * 100.0 / wall).clamp(0.0, 100.0) as f32;
                last.1 = Some((pct(process), pct(busy), one_core));
            }
            last.0 = Some(now);
            last.2 = threads;
        }
        Some(_) => {}
        None => {
            last.0 = Some(now);
            last.2 = threads();
        }
    }
    last.1
}

pub(crate) use sampler::frame;
pub(super) use sampler::{drawn, off_present};

/// Frame times (ms) for the 1% low, 0.1% low, and longest frame. Uses
/// `select_nth_unstable_by` for the mean duration of the slowest fraction.
pub(super) fn frame_lows(times: impl ExactSizeIterator<Item = f32>) -> Option<[f32; 3]> {
    let count = times.len();
    if count < 100 {
        return None;
    }
    let mut samples: Vec<_> = times.collect();
    let one = count.div_ceil(100);
    let tenth = count.div_ceil(1000);
    let descending = |a: &f32, b: &f32| b.total_cmp(a);
    samples.select_nth_unstable_by(one - 1, descending);
    let tail = &mut samples[..one];
    tail.sort_unstable_by(descending);
    Some([
        tail.iter().sum::<f32>() / one as f32,
        tail[..tenth].iter().sum::<f32>() / tenth as f32,
        tail[0],
    ])
}

#[cfg(test)]
#[test]
fn frame_lows_match_the_sorted_tail_across_cutoffs_and_ties() {
    for n in [0usize, 99, 100, 101, 200, 999, 1000, 1001, 3600] {
        let mut times: Vec<_> = (0..n).map(|i| (i * 37 % 53 + 5) as f32).collect();
        let got = frame_lows(times.iter().copied());
        if n < 100 {
            assert_eq!(got, None);
            continue;
        }
        times.sort_by(|a, b| b.total_cmp(a));
        let mean = |k: usize| times[..k].iter().sum::<f32>() / k as f32;
        assert_eq!(
            got,
            Some([mean(n.div_ceil(100)), mean(n.div_ceil(1000)), times[0]])
        );
    }
}

mod sampler {
    use std::collections::VecDeque;
    use std::sync::{Condvar, Mutex, MutexGuard, OnceLock};
    use std::time::{Duration, Instant};

    use super::super::{
        Band, CornerOutput, Panel, Place as OverlayPlace, Prepared, Row, Span, Tone, mark_shown,
        prepare_corner,
    };
    use super::{BUSY, COPIED, Ordering, PRESENTS, Size, TOGGLES, toggles};
    use crate::hostmem::{Place, Pool};

    const COLUMNS: u16 = 40;
    const COMPACT_COLUMNS: u16 = 34;
    /// Recent frames retained for the frame-time graph.
    const GRAPH: usize = 120;
    /// How often the panel is made anew.
    const REFRESH: Duration = Duration::from_millis(250);
    /// The frames the rate and the time are of: the last second's.
    const RATE_OVER_MS: f32 = 1000.0;
    /// The frames the lows and the longest frame are of: the last minute's.
    const LOWS_OVER_MS: f32 = 60_000.0;
    /// The samples of the presents' count the presented rate is over (the
    /// last second's, at [`REFRESH`]).
    const PRESENT_SAMPLES: usize = 5;

    /// What the panel is made from, kept while it shows.
    pub(super) struct Sampler {
        /// The [`TOGGLES`] it was started at: shown again, it starts anew.
        toggles: u32,
        last: Instant,
        /// The last frames' times, milliseconds, oldest first.
        times: VecDeque<f32>,
        /// The times of the last [`LOWS_OVER_MS`] of frames, oldest first,
        /// and their sum.
        minute: VecDeque<f32>,
        minute_ms: f32,
        refreshed: Option<Instant>,
        /// The presents' count at the last refreshes, oldest first.
        presents: VecDeque<(Instant, u64)>,
    }

    impl Sampler {
        fn new(toggles: u32, now: Instant) -> Self {
            Self {
                toggles,
                last: now,
                times: VecDeque::with_capacity(GRAPH + 1),
                minute: VecDeque::new(),
                minute_ms: 0.0,
                refreshed: None,
                presents: VecDeque::with_capacity(PRESENT_SAMPLES + 1),
            }
        }

        pub(super) fn switch_session(&mut self, toggles: u32) {
            self.toggles = toggles;
            // Force refresh on the very next present without discarding samples.
            self.refreshed = Some(self.last.checked_sub(REFRESH).unwrap_or(self.last));
        }

        /// Copies into previously used buffers when the worker has returned them.
        fn copy_from(&mut self, from: &Self) {
            self.toggles = from.toggles;
            self.last = from.last;
            self.minute_ms = from.minute_ms;
            self.refreshed = from.refreshed;
            self.times.clone_from(&from.times);
            self.minute.clone_from(&from.minute);
            self.presents.clone_from(&from.presents);
        }
    }

    static SAMPLER: Mutex<Option<Sampler>> = Mutex::new(None);

    pub(super) fn lock() -> MutexGuard<'static, Option<Sampler>> {
        SAMPLER.lock().unwrap_or_else(|e| e.into_inner())
    }

    /// The latest work and last prepared upload for the current show of F9.
    /// Rasterization, memory queries, and D3D12 allocation all run outside
    /// this lock.
    #[derive(Default)]
    struct Work {
        session: u32,
        output: Option<CornerOutput>,
        pending: Option<Sampler>,
        spare: Option<Sampler>,
        drawn: Option<Prepared>,
        changed: bool,
    }

    static WORK: Mutex<Work> = Mutex::new(Work {
        session: 0,
        output: None,
        pending: None,
        spare: None,
        drawn: None,
        changed: false,
    });
    static WAKE: Condvar = Condvar::new();
    static WORKER: OnceLock<bool> = OnceLock::new();

    pub(in crate::overlay) fn off_present() -> bool {
        WORKER.get().copied().unwrap_or(false)
    }

    fn start_worker() -> bool {
        *WORKER.get_or_init(|| {
            match std::thread::Builder::new()
                .name("larp-perf-overlay".into())
                .spawn(draw_panels)
            {
                Ok(_) => true,
                Err(error) => {
                    tracing::warn!(%error, "performance overlay: worker unavailable");
                    false
                }
            }
        })
    }

    pub(in crate::overlay) fn drawn(output: CornerOutput) -> Option<Prepared> {
        let mut work = WORK.lock().unwrap_or_else(|e| e.into_inner());
        if Size::of(work.session) == Size::Off {
            return None;
        }
        if work.output == Some(output) {
            return work.drawn.clone();
        }
        work.output = Some(output);
        let previous = work.drawn.take();
        work.changed = true;
        WAKE.notify_one();
        drop(work);
        drop(previous);
        None
    }

    pub(super) fn clear() {
        let previous = {
            let mut work = WORK.lock().unwrap_or_else(|e| e.into_inner());
            std::mem::take(&mut *work)
        };
        drop(previous);
    }

    fn stage(sampler: &Sampler) {
        let mut work = WORK.lock().unwrap_or_else(|e| e.into_inner());
        let new_session = work.session != sampler.toggles;
        work.session = sampler.toggles;
        let mut figures = work
            .pending
            .take()
            .or_else(|| work.spare.take())
            .unwrap_or_else(|| Sampler::new(sampler.toggles, sampler.last));
        figures.copy_from(sampler);
        work.pending = Some(figures);
        work.changed = true;
        WAKE.notify_one();
        drop(work);
        if new_session {
            mark_shown(OverlayPlace::Corner);
        }
    }

    fn draw_panels() {
        let mut panel = None;
        loop {
            let (session, output, figures) = {
                let work = WORK.lock().unwrap_or_else(|e| e.into_inner());
                let mut work = WAKE
                    .wait_while(work, |work| !work.changed)
                    .unwrap_or_else(|e| e.into_inner());
                work.changed = false;
                (work.session, work.output, work.pending.take())
            };
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| {
                if let Some(figures) = &figures {
                    panel = Some((session, figures.panel(output)));
                }
                let (made_for, panel) = panel.as_ref()?;
                if *made_for != session {
                    return None;
                }
                prepare_corner(panel, output?)
            }));
            let ready = result.unwrap_or_else(|_| {
                tracing::warn!("performance overlay: drawing panicked");
                None
            });
            let previous = {
                let mut work = WORK.lock().unwrap_or_else(|e| e.into_inner());
                if let Some(figures) = figures
                    && work.spare.is_none()
                {
                    work.spare = Some(figures);
                }
                match ready {
                    Some(ready) if work.session == session && work.output == output => {
                        work.drawn.replace(ready)
                    }
                    other => other,
                }
            };
            drop(previous);
        }
    }

    /// One of the title's frames reached the host's present (on either
    /// path).
    pub(crate) fn frame() {
        if Size::of(toggles()) == Size::Off {
            return;
        }
        let mut held = lock();
        let t = TOGGLES.load(Ordering::Acquire);
        if Size::of(t) == Size::Off {
            return;
        }
        let now = Instant::now();
        if held.as_ref().is_none_or(|s| s.toggles != t) {
            *held = Some(Sampler::new(t, now));
        }
        let s = held.as_mut().expect("made above");
        if s.refreshed.is_some() {
            let ms = now.duration_since(s.last).as_secs_f32() * 1000.0;
            s.times.push_back(ms);
            if s.times.len() > GRAPH {
                s.times.pop_front();
            }
            s.minute.push_back(ms);
            s.minute_ms += ms;
            while s.minute.len() > 1 && s.minute_ms - s.minute[0] >= LOWS_OVER_MS {
                s.minute_ms -= s.minute.pop_front().unwrap_or(0.0);
            }
        }
        s.last = now;
        if s.refreshed
            .is_some_and(|at| now.duration_since(at) < REFRESH)
        {
            return;
        }
        s.refreshed = Some(now);
        s.presents
            .push_back((now, PRESENTS.load(Ordering::Relaxed)));
        if s.presents.len() > PRESENT_SAMPLES {
            s.presents.pop_front();
        }
        if start_worker() {
            stage(s);
        }
    }

    fn span(column: u16, text: impl Into<String>, tone: Tone) -> Span {
        Span {
            column,
            text: text.into(),
            tone,
        }
    }

    /// A span that ends at the panel's right edge.
    fn right(columns: u16, text: impl Into<String>, tone: Tone) -> Span {
        let text = text.into();
        span(
            columns.saturating_sub(text.chars().count() as u16),
            text,
            tone,
        )
    }

    fn pair(band: Band, label: &str, value: impl Into<String>, tone: Tone, columns: u16) -> Row {
        let value = right(columns, value, tone);
        Row {
            band,
            spans: vec![span(0, label, Tone::Dim), value],
        }
    }

    fn line(label: &str, value: impl Into<String>, tone: Tone) -> Row {
        pair(Band::Plain, label, value, tone, COLUMNS)
    }

    fn section(label: &str, value: impl Into<String>) -> Row {
        let mut row = pair(Band::Section, label, value, Tone::Dim, COLUMNS);
        row.spans[0].tone = Tone::Value;
        row
    }

    fn shortcut(hint: &str) -> Row {
        Row {
            band: Band::Plain,
            spans: vec![span(0, "F9", Tone::Key), span(4, hint, Tone::Dim)],
        }
    }

    /// A frame time as the rate it makes and itself, with a decimal
    /// under 100 ms.
    fn rate_and_time(ms: f32) -> String {
        let time = if ms < 99.95 {
            format!("{ms:.1}")
        } else {
            format!("{ms:.0}")
        };
        format!("{:.0} fps  ·  {time} ms", 1000.0 / ms.max(0.001))
    }

    fn gb(bytes: u64) -> f64 {
        bytes as f64 / f64::from(1u32 << 30)
    }

    /// A size as the pools' rows give it: GB with a decimal from 1 GB on,
    /// else MB.
    fn size(bytes: u64) -> String {
        if bytes >= 1 << 30 {
            format!("{:.1} GB", gb(bytes))
        } else {
            format!("{} MB", bytes >> 20)
        }
    }

    /// Display names and meter colours for the VRAM pools.
    fn pool_view(pool: Pool) -> (&'static str, [u8; 3]) {
        let name = match pool {
            Pool::Streamed => "Texturas streaming",
            Pool::Textures => "Objetos de textura",
            Pool::Geometry => "Geometria",
            Pool::RayTracing => "Ray Tracing",
            Pool::Copies => "Cópias",
            Pool::AliasPool => "Alias",
            Pool::Bind => "Bind / tabelas",
            Pool::FedHeap => "Heap gráfico",
            Pool::FrameGen => "FrameGen",
            Pool::Sharpen => "Nitidez",
            Pool::RayReconstruction => "Ray Reconstruction",
            Pool::Upload => "Upload",
            Pool::ReadBack => "Leitura",
            Pool::Diagnostics => "Diagnóstico",
        };
        (
            name,
            match pool {
                Pool::Streamed => [83, 160, 255],
                Pool::Textures => [255, 145, 70],
                Pool::Geometry => [186, 118, 240],
                Pool::RayTracing => [235, 83, 115],
                Pool::Copies => [77, 202, 130],
                Pool::AliasPool => [205, 220, 95],
                Pool::Bind => [67, 207, 208],
                Pool::FedHeap => [225, 193, 74],
                Pool::FrameGen => [140, 190, 245],
                Pool::Sharpen => [216, 155, 105],
                Pool::RayReconstruction => [228, 110, 182],
                Pool::Upload => [105, 185, 155],
                Pool::ReadBack => [125, 135, 180],
                Pool::Diagnostics => [170, 170, 170],
            },
        )
    }

    /// A pool with less than this on the card has no row of its own.
    const ROW_LEAST: u64 = 64 << 20;

    /// The meter shows process usage and the internal target on one
    /// scale. Accounted pools, spare space and the residual are disjoint.
    fn memory(rows: &mut Vec<Row>, budget: u64, used: u64, target: u64) {
        let palette = super::super::palette(true);
        let free = palette.border_strong;
        let other = palette.fg_subtle;
        let unnamed_c = super::super::blend(palette.fg_muted, palette.surface_hover, 0.4);
        let a = crate::hostmem::now();
        let mut parts: Vec<(&str, u64, [u8; 3])> = a
            .largest(Place::Card)
            .into_iter()
            .map(|(pool, bytes)| {
                let (name, colour) = pool_view(pool);
                (name, bytes, colour)
            })
            .collect();
        if a.free[Place::Card as usize] > 0 {
            parts.push(("Livre nos heaps", a.free[Place::Card as usize], free));
        }
        parts.sort_by_key(|&(_, bytes, _)| std::cmp::Reverse(bytes));
        let named = a.total(Place::Card);
        let unnamed = used.saturating_sub(named);
        let scale = budget.max(used).max(named).max(1);
        let share =
            |bytes: u64| (u128::from(bytes) * u128::from(u16::MAX) / u128::from(scale)) as u16;
        if unnamed > 0 {
            let at = parts
                .iter()
                .position(|p| p.1 < unnamed)
                .unwrap_or(parts.len());
            parts.insert(at, ("Não nomeada", unnamed, unnamed_c));
        }
        let minor = |p: &(&str, u64, [u8; 3])| {
            p.1 < ROW_LEAST
                && matches!(
                    p.0,
                    "Diagnóstico" | "Leitura" | "Nitidez" | "Upload" | "FrameGen"
                )
        };
        let small: u64 = parts.iter().copied().filter(minor).map(|p| p.1).sum();
        parts.retain(|p| !minor(p));
        if small > 0 {
            parts.push(("Pools menores", small, other));
        }
        parts.sort_by_key(|p| match p.0 {
            "Texturas streaming" => 0,
            "Objetos de textura" => 1,
            "Geometria" => 2,
            "Ray Tracing" => 3,
            "Cópias" => 4,
            "Alias" => 5,
            "Livre nos heaps" => 8,
            "Não nomeada" => 9,
            _ => 6,
        });
        // Build the bar after grouping, in exactly the order of the legend.
        let stacked = parts.iter().map(|p| (share(p.1), p.2)).collect();
        rows.push(Row {
            band: Band::Meter {
                parts: stacked,
                mark: Some(share(target.min(budget))),
                thick: 6,
            },
            spans: Vec::new(),
        });
        for (name, bytes, c) in parts {
            let value = right(COLUMNS, size(bytes), Tone::Text);
            rows.push(Row {
                band: Band::Pool {
                    share: share(bytes),
                    colour: c,
                },
                spans: vec![span(0, name, Tone::Text), value],
            });
        }
    }

    impl Sampler {
        fn panel(&self, output: Option<CornerOutput>) -> Panel {
            // The hardware module samples asynchronously and returns its latest snapshot.
            let h = super::hardware::sample();
            // The title's frames: the last second's rate, large, and its
            // frame time; alongside the rate, what the swap chain
            // was given while frame generation runs.
            let each = crate::dlssfg::generated_each();
            let xess = crate::xefg::status().map(|(_, shown_each)| shown_each);
            let shown = match (self.presents.front(), self.presents.back()) {
                (Some(&(t0, c0)), Some(&(t1, c1))) if (each > 0 || xess.is_some()) && t1 > t0 => {
                    let rate = (c1 - c0) as f64 / t1.duration_since(t0).as_secs_f64();
                    // Both SDKs now contribute measured extras to PRESENTS.
                    Some(rate)
                }
                _ => None,
            };
            let (mut n, mut sum) = (0u32, 0.0f32);
            for &ms in self.times.iter().rev() {
                if sum >= RATE_OVER_MS {
                    break;
                }
                (n, sum) = (n + 1, sum + ms);
            }
            let longest = self.times.iter().copied().fold(0.0f32, f32::max);
            let compact = Size::of(self.toggles) == Size::Simple;
            let columns = if compact { COMPACT_COLUMNS } else { COLUMNS };
            let mut rows = vec![Row {
                band: Band::Masthead { compact },
                spans: vec![
                    span(0, "SANT-VI", Tone::Value),
                    right(columns, "DESEMPENHO", Tone::Dim),
                ],
            }];
            let rate = if n > 0 {
                format!("{:.0}", n as f32 * 1000.0 / sum)
            } else {
                "—".to_owned()
            };
            let unit_at = rate.chars().count() as u16 * 2 + 1;
            let mut head = vec![
                span(0, rate, Tone::Heading),
                span(unit_at, "FPS reais", Tone::Dim),
            ];
            if n > 0 {
                head.push(right(
                    columns,
                    format!("{:.1} ms", sum / n as f32),
                    Tone::Value,
                ));
            }
            rows.push(Row {
                band: Band::Head,
                spans: head,
            });
            if let Some(shown) = shown {
                rows.push(pair(
                    Band::Plain,
                    "FPS apresentados",
                    format!("{shown:.0}"),
                    Tone::Now,
                    columns,
                ));
            }
            // The frames' times, a bar each, the top of the graph the
            // longest (at least 33.3 ms, a frame at 30 fps); one more than
            // half again as long as the median is a hitch.
            let mut sorted: Vec<f32> = self.times.iter().copied().collect();
            sorted.sort_by(f32::total_cmp);
            let median = sorted.get(sorted.len() / 2).copied().unwrap_or(0.0);
            let top = longest.max(1000.0 / 30.0);
            rows.push(section("Tempo de quadro", format!("0 – {top:.2} ms")));
            let bars = self
                .times
                .iter()
                .map(|&ms| {
                    let tone = if ms > 1.5 * median {
                        Tone::Fixed
                    } else {
                        Tone::Value
                    };
                    ((ms / top * 255.0).clamp(0.0, 255.0) as u8, tone)
                })
                .collect();
            rows.push(Row {
                band: Band::Bars(bars),
                spans: Vec::new(),
            });
            if compact {
                let low = super::frame_lows(self.minute.iter().copied());
                let (value, tone) = low.map_or_else(
                    || ("—".into(), Tone::Dim),
                    |[one, _, _]| (rate_and_time(one), Tone::Value),
                );
                rows.push(pair(Band::Plain, "1% mais lentos", value, tone, columns));
                if let Some(g) = crate::host::host().and_then(|h| h.video_memory_groups()) {
                    rows.push(line(
                        "VRAM",
                        format!("{:.1} / {:.1} GB", gb(g[0][1]), gb(g[0][0])),
                        Tone::Value,
                    ));
                }
                if let Some(busy) = h
                    .gpu_percent
                    .or(Some(f32::from_bits(BUSY.load(Ordering::Relaxed))))
                    .filter(|v| v.is_finite())
                {
                    rows.push(line("GPU", format!("{busy:.0}%"), Tone::Value));
                }
                rows.push(shortcut("Ver painel completo"));
                return Panel { columns, rows };
            }
            // The last minute's frames: the slowest hundredth and the
            // slowest thousandth of them, each as the mean of those
            // frames' times (at least one frame), and the longest.
            if let Some([one, tenth, longest]) = super::frame_lows(self.minute.iter().copied()) {
                rows.push(line("1% mais lentos", rate_and_time(one), Tone::Value));
                rows.push(line("0,1% mais lentos", rate_and_time(tenth), Tone::Value));
                rows.push(line("Quadro mais longo", rate_and_time(longest), Tone::Dim));
            } else {
                for label in ["1% mais lentos", "0,1% mais lentos", "Quadro mais longo"] {
                    rows.push(line(label, "-", Tone::Dim));
                }
            }
            rows.push(section("Recursos", ""));
            // Hardware values come from the optional asynchronous snapshot.
            if let Some(busy) = h
                .gpu_percent
                .or(Some(f32::from_bits(BUSY.load(Ordering::Relaxed))))
                .filter(|v| v.is_finite())
            {
                rows.push(line("GPU", format!("{busy:.0}%"), Tone::Value));
            }
            let fmt = |v: Option<f32>, unit: &str| {
                v.filter(|v| v.is_finite())
                    .map_or_else(|| "—".to_owned(), |v| format!("{v:.0} {unit}"))
            };
            let ghz =
                |v: Option<f32>| v.map_or_else(|| "—".into(), |v| format!("{:.2} GHz", v / 1000.0));
            rows.push(line("GPU clock", ghz(h.gpu_mhz), Tone::Value));
            rows.push(line("Temperatura", fmt(h.temperature_c, "°C"), Tone::Value));
            rows.push(line("Clock VRAM", ghz(h.memory_mhz), Tone::Value));
            rows.push(line("Ventoinha", fmt(h.rpm, "rpm"), Tone::Value));
            rows.push(line(
                "Potência",
                format!("{} / {}", fmt(h.watts, "W"), fmt(h.power_percent, "%")),
                Tone::Value,
            ));
            rows.push(line("Clock CPU", ghz(h.cpu_mhz), Tone::Value));
            rows.push(line(
                "Núcleo mais ocupado",
                fmt(h.core_percent, "%"),
                Tone::Value,
            ));
            if let Some(name) = h.cpu_name {
                rows.push(line("Nome CPU", name, Tone::Value));
            }
            if let Some(name) = h.gpu_name {
                rows.push(line("Nome GPU", name, Tone::Value));
            }
            let copied = f32::from_bits(COPIED.load(Ordering::Relaxed));
            if copied.is_finite() {
                rows.push(line(
                    "Cópias",
                    format!("{copied:.1} MB/quadro"),
                    Tone::Value,
                ));
            }
            // The processors: this process's share of all of them, and the
            // whole PC's (near 100% the PC is the limit, not the card).
            if let Some((own, pc, busiest)) = super::cpu_percent() {
                let tone = if pc >= 90.0 { Tone::Fixed } else { Tone::Value };
                rows.push(line("CPU", format!("{pc:.0}%"), tone));
                let tone = if busiest >= 90.0 {
                    Tone::Fixed
                } else {
                    Tone::Value
                };
                rows.push(line("CPU do jogo", format!("{own:.0}%"), Tone::Value));
                rows.push(line("Thread mais ocupada", format!("{busiest:.0}%"), tone));
            }
            // Memory: the process's private memory in the PC's physical
            // memory (`crate::host::private_resident`); the card's own memory in
            // use, the target the layer aims to stay under
            // (`crate::cardmem`) and the budget, then that memory by the
            // layer's pools ([`memory`]); and the PC's memory shared with
            // the card once it is used.
            rows.push(line(
                "RAM",
                format!("{:.1} GB", gb(crate::host::private_resident())),
                Tone::Value,
            ));
            if let Some(mem) = super::sensors::memory() {
                rows.push(line(
                    "RAM PC",
                    format!("{:.1} / {:.1} GB", gb(mem.used), gb(mem.total)),
                    Tone::Value,
                ));
                if let Some((used, limit)) = mem.commit {
                    rows.push(line(
                        "Commit",
                        format!("{:.1} / {:.1} GB", gb(used), gb(limit)),
                        Tone::Value,
                    ));
                }
            }
            if let Some((w, h, _)) = output {
                let range = if crate::hdr::hdr_active() {
                    "HDR"
                } else {
                    "SDR"
                };
                rows.push(line("Saída", format!("{w} × {h} {range}"), Tone::Value));
                if let Some((rw, rh)) = crate::dlss::render_extent().filter(|_| w != 0) {
                    rows.push(line(
                        "Render",
                        format!("{rw} × {rh}  {:.0}%", 100.0 * rw as f32 / w as f32),
                        Tone::Value,
                    ));
                }
            }
            let upscaler = match crate::dlss::upscaler() {
                crate::dlss::DLSS => "DLSS",
                crate::dlss::FSR => "FSR",
                crate::dlss::XESS => "XeSS",
                _ => "do jogo",
            };
            rows.push(line("Upscaler", upscaler, Tone::Value));
            let rr = crate::rr::status();
            let rr = if rr.starts_with("Active") {
                "ativo"
            } else if rr.starts_with("On ") {
                "aguardando"
            } else if rr.starts_with("Off ") {
                "desligado"
            } else {
                "indisponível"
            };
            rows.push(line("RR", rr, Tone::Value));
            let fg = if crate::xefg::paused() {
                "XeFG pausado".to_owned()
            } else if let Some(count) = xess {
                format!("XeFG {count}×")
            } else if each > 0 {
                format!(
                    "{} {}×",
                    if crate::dlssfg::running() == Some(crate::dlssfg::Generator::Fsr) {
                        "FSR FG"
                    } else {
                        "DLSS-G"
                    },
                    each + 1
                )
            } else if crate::xefg::presents() {
                "XeFG aguardando".to_owned()
            } else {
                "desligada".to_owned()
            };
            rows.push(line("FG", fg, Tone::Value));
            rows.push(line("Reflex", crate::reflex::hud_mode(), Tone::Value));
            let warp = match crate::framewarp::overlay_stats() {
                None => "desligado",
                Some(fw) if fw.blocked.is_some() => "indisponível",
                Some(fw) if !fw.trusted => "calibrando",
                Some(fw) if fw.backend == 0 || fw.warped_frames == 0 => "aguardando NGX",
                Some(_) => "ativo",
            };
            rows.push(line("Warp", warp, Tone::Value));
            if let Some(g) = crate::host::host().and_then(|h| h.video_memory_groups()) {
                let over = |group: [u64; 4]| {
                    if group[1] > group[0] {
                        Tone::Fixed
                    } else {
                        Tone::Value
                    }
                };
                let target = crate::cardmem::figures().map_or(g[0][0], |f| f.target());
                rows.push(line(
                    "VRAM total",
                    format!(
                        "{:.1} / {:.1} / {:.1} GB",
                        gb(g[0][1]),
                        gb(target),
                        gb(g[0][0])
                    ),
                    over(g[0]),
                ));
                memory(&mut rows, g[0][0], g[0][1], target);
                if g[1][0] > 0 {
                    rows.push(line(
                        "Memória compartilhada",
                        format!("{:.1} / {:.1} GB", gb(g[1][1]), gb(g[1][0])),
                        over(g[1]),
                    ));
                }
            }
            // Reflex 2 Frame Warp metrics (only shown in the expanded panel when enabled).
            if let Some(fw) = crate::framewarp::overlay_stats() {
                rows.push(section("Frame Warp", ""));
                for (label, value, tone) in framewarp_rows(fw) {
                    rows.push(line(label, value, tone));
                }
            }
            // Host pipelines made and loaded so far; and, while any is being
            // made, those being made now and those queued behind them (the
            // queue's count holds both).
            let [made, loaded, making, waiting] = crate::pipeline::host_counts();
            rows.push(section(
                "Pipelines",
                format!("{} / {making}", made + loaded),
            ));
            if waiting > 0 {
                rows.push(line(
                    "Compilação",
                    format!("{making} comp. · {} fila", waiting.saturating_sub(making)),
                    Tone::Fixed,
                ));
            }
            rows.push(shortcut("Ocultar painel"));
            Panel { columns, rows }
        }
    }

    /// Formats the Reflex 2 Frame Warp rows for the complete view.
    fn framewarp_rows(fw: crate::framewarp::OverlayStats) -> Vec<(&'static str, String, Tone)> {
        let mut out = Vec::with_capacity(2);
        if let Some(reason) = fw.blocked {
            out.push(("Estado", reason.into(), Tone::Fixed));
            return out;
        }
        if !fw.trusted {
            out.push((
                "Estado",
                "Aguardando câmera ou calibração".into(),
                Tone::Dim,
            ));
            return out;
        }
        if fw.backend == 0 || fw.warped_frames == 0 {
            out.push(("Estado", "Aguardando avaliação NGX".into(), Tone::Dim));
            return out;
        }
        out.push(("Warps NGX", fw.warped_frames.to_string(), Tone::Now));
        out.push((
            "Idade da entrada",
            format!("{:.1} ms", fw.age_ms),
            Tone::Value,
        ));
        let gpu_ms = fw.gpu_us as f64 / 1000.0;
        out.push((
            "GPU warp",
            format!("{gpu_ms:.2} ms · {:.1} graus", fw.warp_deg),
            Tone::Value,
        ));
        out
    }

    #[cfg(test)]
    mod tests {
        use super::*;
        use crate::framewarp::OverlayStats;

        #[test]
        fn framewarp_failure_overrides_earlier_success() {
            let mut stats = OverlayStats {
                backend: 1,
                blocked: Some("Falha ao avaliar Latewarp"),
                trusted: true,
                gpu_us: 120,
                age_ms: 21.6,
                warp_deg: 1.4,
                warped_frames: 100,
            };
            let rows = framewarp_rows(stats);
            assert_eq!(rows.len(), 1);
            assert_eq!(rows[0].1, "Falha ao avaliar Latewarp");
            stats.blocked = None;
            stats.backend = 0;
            assert_eq!(framewarp_rows(stats)[0].1, "Aguardando avaliação NGX");
            stats.backend = 1;
            assert_eq!(framewarp_rows(stats)[0].1, "100");
        }

        #[test]
        fn framewarp_overlay_rows_fit_columns() {
            let cases = [
                OverlayStats {
                    backend: 0,
                    blocked: Some("Pausado com geração de quadros"),
                    trusted: false,
                    gpu_us: 0,
                    age_ms: 0.0,
                    warp_deg: 0.0,
                    warped_frames: 0,
                },
                OverlayStats {
                    backend: 0,
                    blocked: None,
                    trusted: false,
                    gpu_us: 0,
                    age_ms: 0.0,
                    warp_deg: 0.0,
                    warped_frames: 0,
                },
                OverlayStats {
                    backend: 1,
                    blocked: None,
                    trusted: true,
                    gpu_us: 120,
                    age_ms: 21.6,
                    warp_deg: 1.4,
                    warped_frames: 100,
                },
            ];
            for stats in cases {
                for (label, value, _) in framewarp_rows(stats) {
                    assert!(
                        label.chars().count() + 1 + value.chars().count() <= COLUMNS as usize,
                        "row too wide: '{label}' + '{value}' > {COLUMNS}"
                    );
                }
            }
        }
    }
}
