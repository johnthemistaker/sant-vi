//! Optional CPU side of the submission study. Built out of production.
//! The bounded timeline writer owns the session and loss counter.
use crate::timeline;
use std::cell::Cell;
use std::sync::atomic::{AtomicU64, Ordering::Relaxed};

pub fn id() -> u64 {
    static NEXT: AtomicU64 = AtomicU64::new(1);
    NEXT.fetch_add(1, Relaxed)
}
pub fn on() -> bool {
    timeline::on()
}
pub fn now() -> u64 {
    timeline::now()
}
pub fn event(kind: &'static str, start: u64, fields: [u64; 6]) {
    timeline::event(kind, start, fields);
}

thread_local! {
    static PARENT: Cell<u64> = const { Cell::new(0) };
    static ITEM: Cell<u64> = const { Cell::new(0) };
    static VARIANT: Cell<Option<(u64,u32)>> = const { Cell::new(None) };
}
pub fn parent() -> u64 {
    PARENT.get()
}
pub fn take(item: u64) {
    ITEM.set(item);
}
pub fn item() -> u64 {
    ITEM.get()
}
pub(crate) fn variant(token: u64, flags: u32) {
    VARIANT.set(Some((token, flags)));
}
pub(crate) fn execute(queue: u64, generation: u64) {
    let v = VARIANT.take();
    let (token, flags) = v.unwrap_or_default();
    event(
        "s_exec",
        0,
        [
            queue,
            generation,
            item(),
            v.is_some() as u64,
            token,
            flags as u64,
        ],
    );
}

pub struct Work {
    kind: &'static str,
    start: u64,
    fields: [u64; 6],
}
pub fn work(kind: &'static str, key: u64, aux: u64) -> Work {
    let unique = id();
    Work {
        kind,
        start: now(),
        fields: [unique, PARENT.replace(unique), key, aux, item(), 0],
    }
}
impl Drop for Work {
    fn drop(&mut self) {
        PARENT.set(self.fields[1]);
        event(self.kind, self.start, self.fields);
    }
}

/// Couple a D3D12 calibration sample (GPU,QPC) to our Instant domain.
/// Keep both endpoints so the analyzer can reject wide sandwiches.
pub(crate) fn clock(queue: usize, gpu: u64, qpc: u64, gpu_hz: u64) {
    use windows_sys::Win32::System::Performance::{
        QueryPerformanceCounter, QueryPerformanceFrequency,
    };
    if !on() {
        return;
    }
    let (mut host, mut hz) = (0, 0);
    // SAFETY: two local outputs.
    unsafe {
        if QueryPerformanceFrequency(&mut hz) == 0 {
            return;
        }
        let at = now();
        if QueryPerformanceCounter(&mut host) != 0 {
            event(
                "s_clock",
                at,
                [queue as u64, gpu, qpc, gpu_hz, host as u64, hz as u64],
            );
        }
    }
}

#[test]
#[ignore = "private process with a fresh timeline path"]
fn s03a_writer() {
    let _ = on();
    let mut samples = Vec::new();
    let start = std::time::Instant::now();
    for frame in 0..240 {
        let t = std::time::Instant::now();
        let _phase = work("s_phase", 7, frame);
        for _ in 0..8 {
            let _job = work("s_kick", 8, 9);
            for _ in 0..32 {
                let rec = id();
                event("s_front", now(), [rec, parent(), 1, 0, 0, 0]);
                event("s_done", 0, [rec, 0, 0, 0, 0, 0]);
                event("s_member", 0, [rec, 0, 0, 0, 0, 0]);
            }
        }
        samples.push(t.elapsed().as_nanos());
        if frame % 8 == 7 {
            std::thread::sleep(std::time::Duration::from_millis(3));
        }
    }
    event("s_end", 0, [0; 6]);
    timeline::flush();
    samples.sort_unstable();
    println!(
        "s03a on={} wave_ns={} {} {} total_us={}",
        on(),
        samples[119],
        samples[227],
        samples[237],
        start.elapsed().as_micros()
    );
}
