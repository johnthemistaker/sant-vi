//! Per-operation diagnostics. Separate clocks and spans, no sums across threads.
use std::{
    cell::RefCell,
    sync::{
        OnceLock,
        atomic::{AtomicU64, Ordering::Relaxed},
    },
    time::Instant,
};
static START: OnceLock<Instant> = OnceLock::new();
static ID: AtomicU64 = AtomicU64::new(1);
pub(crate) fn id() -> u64 {
    ID.fetch_add(1, Relaxed)
}
pub(crate) fn us() -> u64 {
    1 + START.get_or_init(Instant::now).elapsed().as_micros() as u64
}
pub(crate) fn on() -> bool {
    static ENABLE: OnceLock<bool> = OnceLock::new();
    *ENABLE.get_or_init(|| std::env::var_os("LARP_F2_TRACE").is_some_and(|v| v == "1"))
}
pub(crate) fn now() -> u64 {
    if on() { us() } else { 0 }
}
pub(crate) fn emit(kind: &str, data: std::fmt::Arguments<'_>) {
    let time_us = us();
    let frame = crate::frame::current();
    tracing::info!(target:"sant",time_us,frame,kind,thread=?std::thread::current().id(),detail=%data,"F2");
    #[cfg(test)]
    if let Some(path) = std::env::var_os("SANT_TRACE_TEST") {
        use std::io::Write;
        static FILE: OnceLock<std::sync::Mutex<std::fs::File>> = OnceLock::new();
        let mut f = FILE
            .get_or_init(|| std::sync::Mutex::new(std::fs::File::create_new(path).unwrap()))
            .lock()
            .unwrap();
        writeln!(f, "{time_us} {frame} {kind} {data}").unwrap();
    }
}
#[derive(Default)]
struct Event {
    seq: u64,
    blob: String,
    source: &'static str,
    times: [u64; 7],
    hr: i32,
}
thread_local! {static EVENT:RefCell<Option<Event>>=const{RefCell::new(None)};}
pub(crate) struct Pso<'a> {
    key: &'a str,
    base: &'a str,
    frame: u64,
    queued: u64,
    begin: u64,
    stage: String,
    action: &'static str,
    previous: Option<Event>,
}
pub(crate) fn pso<'a>(
    key: &'a str,
    base: &'a str,
    shaders: &[std::sync::Arc<crate::pipeline::Shader>],
    queued: u64,
    action: &'static str,
) -> Option<Pso<'a>> {
    if !on() && (!crate::pipeline::make::adaptive::enabled() || action == "demand") {
        return None;
    }
    let begin = us();
    let seq = id();
    let stage = if on() {
        format!("{shaders:?}")
    } else {
        String::new()
    };
    let previous = EVENT.replace(Some(Event {
        seq,
        ..Default::default()
    }));
    Some(Pso {
        key,
        base,
        frame: crate::frame::current(),
        queued,
        begin,
        stage,
        action,
        previous,
    })
}
impl Pso<'_> {
    pub(crate) fn outcome(s: &mut Option<Self>, action: &'static str) {
        if let Some(s) = s {
            s.action = action;
        }
    }
}
impl Drop for Pso<'_> {
    fn drop(&mut self) {
        let Some(e) = EVENT.replace(self.previous.take()) else {
            return;
        };
        if crate::pipeline::make::adaptive::enabled() {
            crate::pipeline::make::adaptive::observed(
                self.base,
                self.base != self.key,
                self.action,
                e.source,
                e.times,
            );
        }
        if !on() {
            return;
        }
        let queue = if self.queued > 0 {
            self.begin.saturating_sub(self.queued)
        } else {
            0
        };
        let [translate, root, io, validate, cached, cold, write] = e.times;
        emit(
            "pso",
            format_args!(
                "id={} key={} base={} variant={} stages={} start_frame={} queued_us={} begin={} queue_us={queue} translate_us={translate} root_us={root} io_us={io} validate_us={validate} cached_create_us={cached} cold_create_us={cold} enqueue_us={write} blob={} source={} hr={:#x} outcome={} elapsed_us={}",
                e.seq,
                self.key,
                self.base,
                if self.key == self.base {
                    "base"
                } else {
                    "quad"
                },
                self.stage,
                self.frame,
                self.queued,
                self.begin,
                e.blob,
                e.source,
                e.hr,
                self.action,
                us() - self.begin
            ),
        );
    }
}
pub(crate) fn blob(name: &str) {
    if on() {
        EVENT.with_borrow_mut(|e| {
            if let Some(e) = e {
                if !e.blob.is_empty() {
                    e.blob.push(',')
                }
                e.blob.push_str(name);
            }
        })
    }
}
pub(crate) fn source(v: &'static str) {
    if on() || crate::pipeline::make::adaptive::enabled() {
        EVENT.with_borrow_mut(|e| {
            if let Some(e) = e {
                e.source = v
            }
        })
    }
}
pub(crate) fn refused(hr: i32) {
    if on() {
        EVENT.with_borrow_mut(|e| {
            if let Some(e) = e {
                e.hr = hr
            }
        })
    }
}
pub(crate) struct Timer(usize, u64);
impl Drop for Timer {
    fn drop(&mut self) {
        if self.1 != 0 {
            EVENT.with_borrow_mut(|e| {
                if let Some(e) = e {
                    e.times[self.0] += us() - self.1
                }
            })
        }
    }
}
pub(crate) fn phase(n: usize) -> Timer {
    Timer(
        n,
        if crate::pipeline::make::adaptive::enabled() {
            us()
        } else {
            now()
        },
    )
}
pub(crate) fn measure<T>(n: usize, f: impl FnOnce() -> T) -> T {
    let _t = phase(n);
    f()
}
