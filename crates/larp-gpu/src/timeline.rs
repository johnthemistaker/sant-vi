//! Optional bounded per-list recording. No wait in producers. GPU clocks
//! are kept separate from the monotonic host time used by f2 and scopes.
use std::{
    cell::Cell,
    io::{BufWriter, Write},
    sync::{
        OnceLock,
        atomic::{AtomicU64, Ordering::Relaxed},
        mpsc,
    },
    time::{Duration, Instant},
};
type Fields = [u64; 6];
#[derive(Clone, Copy, Default)]
pub(crate) struct Context {
    pub call: u64,
    pub submission: u64,
    pub frame: u64,
}
impl Context {
    pub const EMPTY: Self = Self {
        call: 0,
        submission: 0,
        frame: 0,
    };
}
thread_local! {static CURRENT: Cell<Context> = const {Cell::new(Context::EMPTY)};}
static WRITER: OnceLock<Option<mpsc::SyncSender<Message>>> = OnceLock::new();
static DROPPED: AtomicU64 = AtomicU64::new(0);
enum Message {
    Row(&'static str, Context, u64, u64, u32, Fields),
    Flush(mpsc::Sender<()>),
}
fn init() -> Option<mpsc::SyncSender<Message>> {
    let path = std::env::var_os("LARP_TIMELINE_PATH")?;
    let f = match std::fs::File::create_new(path) {
        Ok(f) => f,
        Err(e) => {
            tracing::warn!(error=%e,"Sant-VI timeline file unavailable");
            return None;
        }
    };
    let (tx, rx) = mpsc::sync_channel(8192);
    std::thread::Builder::new().name("sant-timeline".into()).spawn(move||{
    let mut out=BufWriter::with_capacity(256*1024,f);
    let mut since=Instant::now();
    if writeln!(out,"event\tframe\tcall\tsubmission\tstart_us\tend_us\ttid\ta\tb\tc\td\te\tf\tdropped").is_err(){return;}
    loop {
        match rx.recv_timeout(Duration::from_millis(200)){
          Ok(Message::Row(kind,x,t0,t1,thread,[a,b,c,d,e,f]))=>{
            if writeln!(out,"{kind}\t{}\t{}\t{}\t{t0}\t{t1}\t{thread}\t{a}\t{b}\t{c}\t{d}\t{e}\t{f}\t{}",x.frame,x.call,x.submission,DROPPED.load(Relaxed)).is_err(){break;}
          }
          Ok(Message::Flush(done))=>{if out.flush().is_err(){break;}let _=done.send(());}
          Err(mpsc::RecvTimeoutError::Timeout)=>{}
          Err(mpsc::RecvTimeoutError::Disconnected)=>break,
        }
        if since.elapsed()>=Duration::from_millis(200){
           if out.flush().is_err(){break;}
           since=Instant::now();
        }
    }
 }).ok()?;
    Some(tx)
}
#[inline]
pub(crate) fn on() -> bool {
    WRITER.get_or_init(init).is_some()
}
#[inline]
pub(crate) fn now() -> u64 {
    if on() { crate::f2::us() } else { 0 }
}
pub(crate) fn context() -> Context {
    if !on() {
        return Context::EMPTY;
    }
    let mut x = CURRENT.get();
    if x.frame == 0 {
        x.frame = crate::frame::current();
    }
    x
}
pub(crate) fn emit_for(kind: &'static str, x: Context, at: u64, args: Fields) {
    let Some(Some(tx)) = WRITER.get() else { return };
    let end = crate::f2::us();
    let msg = Message::Row(
        kind,
        x,
        if at == 0 { end } else { at },
        end,
        crate::host::thread_id(),
        args,
    );
    if tx.try_send(msg).is_err() {
        DROPPED.fetch_add(1, Relaxed);
    }
}
pub(crate) fn event(kind: &'static str, at: u64, args: Fields) {
    if on() {
        emit_for(kind, context(), at, args)
    }
}
pub(crate) struct Scope(&'static str, Context, u64, Fields, Option<Context>);
impl Drop for Scope {
    fn drop(&mut self) {
        emit_for(self.0, self.1, self.2, self.3);
        if let Some(old) = self.4 {
            CURRENT.set(old)
        }
    }
}
pub(crate) fn span(kind: &'static str, a: u64, b: u64) -> Option<Scope> {
    if !on() {
        return None;
    }
    Some(Scope(kind, context(), now(), [a, b, 0, 0, 0, 0], None))
}
pub(crate) fn call(kind: &'static str, a: u64, b: u64) -> Option<Scope> {
    if !on() {
        return None;
    }
    let x = Context {
        call: crate::f2::id(),
        submission: 0,
        frame: crate::frame::current(),
    };
    Some(Scope(
        kind,
        x,
        now(),
        [a, b, 0, 0, 0, 0],
        Some(CURRENT.replace(x)),
    ))
}
pub(crate) fn submission(
    n: u64,
    queue: usize,
    count: usize,
    start: u64,
    locked: u64,
    own: bool,
) -> Option<Scope> {
    if !on() {
        return None;
    }
    let x = Context {
        submission: n,
        ..context()
    };
    Some(Scope(
        "submit",
        x,
        start,
        [queue as u64, count as u64, locked, now(), own as u64, 0],
        Some(CURRENT.replace(x)),
    ))
}
pub(crate) fn flush() {
    let Some(Some(tx)) = WRITER.get() else { return };
    let (done, wait) = mpsc::channel();
    if tx.try_send(Message::Flush(done)).is_ok() {
        let _ = wait.recv_timeout(Duration::from_millis(500));
    }
    tracing::info!(lost = DROPPED.load(Relaxed), "Sant-VI timeline end");
}

#[cfg(test)]
#[test]
#[ignore = "fresh private timeline file per invocation"]
fn synthetic_timeline() {
    assert!(on());
    let mut workers = vec![];
    for i in 0..4 {
        workers.push(std::thread::spawn(move || {
            for k in 1..=64 {
                assert_eq!(context().call, 0);
                let _call = call("execute", i, 1);
                let c = context().call;
                let n = i * 64 + k;
                {
                    let _submit = submission(n, 0, 1, now(), now(), false);
                    assert_eq!(context().submission, n);
                    event("list", 0, [n, 0, 0, 0, 0, 0]);
                    {
                        let _nested = call("nested", 0, 0);
                        assert_ne!(c, context().call);
                    }
                    assert_eq!(context().call, c);
                    event("fence", 0, [0, n, 0, 0, 0, 0]);
                }
                assert_eq!(context().submission, 0);
            }
        }));
    }
    for worker in workers {
        worker.join().unwrap();
    }
    flush();
    assert_eq!(DROPPED.load(Relaxed), 0);
    let path = std::env::var_os("LARP_TIMELINE_PATH").unwrap();
    let body = std::fs::read_to_string(path).unwrap();
    assert_eq!(body.lines().count(), 1 + 4 * 64 * 5);
    assert!(body.lines().all(|s| s.split('\t').count() == 14));
}

/// Reconnect worker-side submissions with the call that detached their lists.
pub(crate) fn install(x: Context) -> Option<Scope> {
    if !on() {
        return None;
    }
    Some(Scope(
        "fifo_run",
        x,
        now(),
        [0; 6],
        Some(CURRENT.replace(x)),
    ))
}
