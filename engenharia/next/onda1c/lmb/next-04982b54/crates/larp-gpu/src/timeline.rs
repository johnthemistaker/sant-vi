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
    let fast = std::env::var_os("LARP_TIMELINE_V2").is_some_and(|v| v == "1");
    let (tx, rx) = mpsc::sync_channel(if fast { 65536 } else { 8192 });
    std::thread::Builder::new()
        .name("sant-timeline".into())
        .spawn(move || {
            if let Err(e) = writer(rx, f, fast) {
                tracing::warn!(error=%e,"timeline write failed");
            }
        })
        .ok()?;
    Some(tx)
}
// TSV remains compatible with the original parser. Do not allocate
// or format on graphics workers. Encode a complete row in the writer.
fn append_row(out: &mut Vec<u8>, kind: &str, values: [u64; 13]) {
    out.extend_from_slice(kind.as_bytes());
    let mut digits = [0u8; 20];
    for mut n in values {
        out.push(b'\t');
        let mut i = digits.len();
        loop {
            i -= 1;
            digits[i] = b'0' + (n % 10) as u8;
            n /= 10;
            if n == 0 {
                break;
            }
        }
        out.extend_from_slice(&digits[i..]);
    }
    out.push(b'\n');
}
fn writer(rx: mpsc::Receiver<Message>, f: std::fs::File, fast: bool) -> std::io::Result<()> {
    let mut out = BufWriter::with_capacity(256 * 1024, f);
    let mut batch = Vec::with_capacity(128 * 1024);
    let mut since = Instant::now();
    writeln!(
        out,
        "event\tframe\tcall\tsubmission\tstart_us\tend_us\ttid\ta\tb\tc\td\te\tf\tdropped"
    )?;
    loop {
        let mut next = match rx.recv_timeout(Duration::from_millis(200)) {
            Ok(x) => Some(x),
            Err(mpsc::RecvTimeoutError::Timeout) => None,
            Err(mpsc::RecvTimeoutError::Disconnected) => return out.flush(),
        };
        for i in 0..1024 {
            let Some(msg) = next.take() else { break };
            match msg {
                Message::Row(kind, x, t0, t1, thread, [a, b, c, d, e, f]) => {
                    let dropped = DROPPED.load(Relaxed);
                    if fast {
                        append_row(
                            &mut batch,
                            kind,
                            [
                                x.frame,
                                x.call,
                                x.submission,
                                t0,
                                t1,
                                u64::from(thread),
                                a,
                                b,
                                c,
                                d,
                                e,
                                f,
                                dropped,
                            ],
                        );
                    } else {
                        writeln!(
                            out,
                            "{kind}\t{}\t{}\t{}\t{t0}\t{t1}\t{thread}\t{a}\t{b}\t{c}\t{d}\t{e}\t{f}\t{dropped}",
                            x.frame, x.call, x.submission
                        )?;
                    }
                }
                Message::Flush(done) => {
                    out.write_all(&batch)?;
                    batch.clear();
                    out.flush()?;
                    let _ = done.send(());
                }
            }
            if !fast || i == 1023 {
                break;
            }
            if batch.len() > 110 * 1024 {
                break;
            }
            next = rx.try_recv().ok();
        }
        if !batch.is_empty() {
            out.write_all(&batch)?;
            batch.clear();
        }
        if since.elapsed() >= Duration::from_millis(200) {
            out.flush()?;
            since = Instant::now();
        }
    }
}
#[inline]
pub(crate) fn on() -> bool {
    WRITER.get_or_init(init).is_some()
}
#[inline]
pub(crate) fn now() -> u64 {
    if on() { micros() } else { 0 }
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
    emit_interval(tx, kind, x, at, micros(), args)
}
pub(crate) fn phase(kind: &'static str, at: u64, end: u64, q: usize, len: usize) {
    let Some(Some(tx)) = WRITER.get() else { return };
    emit_interval(tx, kind, context(), at, end, [q as u64, len as u64, 0, 0, 0, 0])
}
fn emit_interval(tx: &mpsc::SyncSender<Message>, kind: &'static str, x: Context, at: u64, end: u64, args: Fields) {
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
        call: next_id(),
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
    #[cfg(all(feature = "s03a", not(test)))]
    event("s_end", 0, [DROPPED.load(Relaxed), 0, 0, 0, 0, 0]);
    // Only shutdown may wait. A full producer queue must not lose the flush.
    let mut msg = Message::Flush(done);
    let start = Instant::now();
    let ack = loop {
        match tx.try_send(msg) {
            Ok(()) => {
                break wait
                    .recv_timeout(Duration::from_secs(2).saturating_sub(start.elapsed()))
                    .is_ok();
            }
            Err(mpsc::TrySendError::Full(returned)) if start.elapsed() < Duration::from_secs(2) => {
                msg = returned;
                std::thread::sleep(Duration::from_millis(1));
            }
            _ => break false,
        }
    };
    tracing::info!(
        lost = DROPPED.load(Relaxed),
        flushed = ack,
        "Sant-VI timeline end"
    );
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

#[test]
#[cfg(test)]
fn integer_encoder_matches_tsv() {
    let mut v = vec![];
    let fields = [
        0,
        1,
        2,
        9,
        10,
        77,
        123,
        1000,
        100001,
        4294967295,
        0,
        1,
        u64::MAX,
    ];
    append_row(&mut v, "test", fields);
    assert_eq!(
        String::from_utf8(v).unwrap(),
        format!("test\t{}\n", fields.map(|i| i.to_string()).join("\t"))
    );
}

#[test]
#[cfg(test)]
#[ignore = "standalone concurrent timeline burst from run 09"]
fn burst09() {
    assert!(on());
    let path = std::env::var_os("LARP_TIMELINE_PATH").unwrap();
    let batches = 24;
    let barrier = std::sync::Barrier::new(6);
    let begin = Instant::now();
    let times = std::thread::scope(|scope| {
        let mut tasks = vec![];
        for tid in 0..6 {
            let barrier = &barrier;
            tasks.push(scope.spawn(move || {
                let mut times = Vec::new();
                for frame in 0..batches {
                    barrier.wait();
                    let t = Instant::now();
                    for i in (tid..11949u64).step_by(6) {
                        emit_for(
                            "thin_chunk",
                            Context {
                                frame,
                                call: i,
                                submission: 1,
                            },
                            now(),
                            [0xdeadbeef123, i % 1024, 98, 0, 1, 0],
                        );
                    }
                    times.push(t.elapsed().as_micros());
                    std::thread::sleep(Duration::from_millis(9));
                }
                times
            }));
        }
        tasks
            .into_iter()
            .flat_map(|t| t.join().unwrap())
            .collect::<Vec<_>>()
    });
    flush();
    let elapsed = begin.elapsed().as_micros();
    let mut times = times;
    times.sort_unstable();
    let mut seen = vec![false; 11949 * batches as usize];
    let mut rows = 0;
    use std::io::BufRead;
    for l in std::io::BufReader::new(std::fs::File::open(path).unwrap())
        .lines()
        .skip(1)
    {
        let l = l.unwrap();
        let mut f = l.split('\t');
        assert_eq!(f.next(), Some("thin_chunk"));
        let frame: usize = f.next().unwrap().parse().unwrap();
        let i: usize = f.next().unwrap().parse().unwrap();
        assert_eq!(f.count(), 11);
        assert!(!std::mem::replace(&mut seen[frame * 11949 + i], true));
        rows += 1;
    }
    let lost = DROPPED.load(Relaxed);
    assert_eq!(rows + lost, batches * 11949);
    println!(
        "BURST rows={rows} lost={lost} wall_us={elapsed} worker_median_us={} worker_p99_us={}",
        times[times.len() / 2],
        times[(times.len() * 99).div_ceil(100) - 1]
    );
}

fn micros() -> u64 {
    static CLOCK: OnceLock<Instant>=OnceLock::new();
    CLOCK.get_or_init(Instant::now).elapsed().as_micros() as u64+1
}
fn next_id()->u64{
    static NEXT:AtomicU64=AtomicU64::new(1);
    NEXT.fetch_add(1,std::sync::atomic::Ordering::Relaxed)
}
