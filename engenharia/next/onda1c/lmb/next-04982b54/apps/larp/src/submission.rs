//! Observations on the supported image only. No new detour ABI.
//! The two release call sites still hold the engine lock. Do not read
//! the slot after returning to the caller, even on a one-item queue.
use larp_gpu::probe as p;
use larp_loader::callhook::{self, Before, Regs};
use std::sync::atomic::{AtomicBool, AtomicU64, AtomicUsize, Ordering::Relaxed};

static BASE: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicBool = AtomicBool::new(false);
static SLOTS: [AtomicU64; 96] = [const { AtomicU64::new(0) }; 96];
const WRITE: usize = 0x75e0dc0;
const READ: usize = WRITE + 4;
const DEPTH: usize = WRITE + 8;
const RING: usize = 0x75df2a8;

unsafe extern "C" fn attempt(regs: *mut Regs) {
    if !LIVE.load(Relaxed) {
        return;
    }
    // SAFETY: loader's saved registers, valid only in this callback.
    let origin = unsafe { (*regs).ret }.wrapping_sub(BASE.load(Relaxed) as u64);
    p::event("s_attempt", 0, [origin, p::parent(), 0, 0, 0, 0]);
}

unsafe extern "C" fn post(_: *mut Regs) {
    sample(true);
}
unsafe extern "C" fn take(_: *mut Regs) {
    sample(false);
}

fn sample(post: bool) {
    if !LIVE.load(Relaxed) {
        return;
    }
    let at = p::now();
    let base = BASE.load(Relaxed);
    // SAFETY: fixed globals in this build, inside the producer/consumer
    // critical section after the cursor and occupancy changes. Only
    // initialized scalar fields of the just written/read record are used.
    let word = |off: usize| unsafe { ((base + off) as *const u32).read_unaligned() };
    let wide = |off: usize| unsafe { ((base + off) as *const u64).read_unaligned() };
    let i = word(if post { WRITE } else { READ }) as usize;
    let depth = word(DEPTH);
    if i >= SLOTS.len() || depth > 96 {
        p::event(
            "s_invalid",
            at,
            [post as u64, i as u64, depth as u64, 0, 0, 0],
        );
        LIVE.store(false, Relaxed);
        return;
    }
    let off = RING + 72 * i;
    let id = if post { p::id() } else { 0 };
    let old = SLOTS[i].swap(id, Relaxed);
    let item = if post { id } else { old };
    if post == (old != 0) {
        p::event(
            "s_invalid",
            at,
            [post as u64, i as u64, depth as u64, old, id, 0],
        );
    }
    if !post {
        p::take(item);
    }
    let q = wide(off);
    let kind = if post { "s_post" } else { "s_take" };
    p::event(
        kind,
        at,
        [
            item,
            i as u64,
            depth as u64,
            q,
            p::parent(),
            word(off + 32) as u64,
        ],
    );
    p::event(
        if post { "s_range" } else { "s_read" },
        0,
        [
            item,
            word(off + 28) as u64,
            word(off + 24) as u64,
            wide(off + 48),
            wide(off + 64),
            wide(off + 16),
        ],
    );
}

pub fn install(hash: &str, base: usize) {
    if !p::on()
        || !hash.eq_ignore_ascii_case(
            "b99f876b74d4a77f03af5f878223b27bd647b5c35a79d5decd9f716504239e93",
        )
    {
        return;
    }
    let sites: [(usize, usize, Before); 6] = [
        (0x50bb340, 0x1f6330, attempt),
        (0x50bb3d3, 0x1f6330, attempt),
        (0x1f6457, 0x4e9b640, attempt),
        (0x2481f98, 0x4e9b640, attempt),
        (0x1f64fe, 0x4e9b630, post),
        (0x2482021, 0x4e9b630, take),
    ];
    for (site, target, _) in sites {
        // SAFETY: known executable ranges of this exact image before startup.
        let code = unsafe { std::slice::from_raw_parts((base + site) as *const u8, 5) };
        if !callhook::is_call_to(code, base + site, base + target) {
            return;
        }
    }
    BASE.store(base, Relaxed);
    for (site, target, callback) in sites {
        // SAFETY: same preflight as above. No title code running. The loader
        // preserves the original call, volatile state and return address.
        if unsafe { callhook::redirect_call(base + site, base + target, callback) }.is_err() {
            tracing::warn!(site, "submission observations unavailable");
            return;
        }
    }
    LIVE.store(true, Relaxed);
    p::event("s_session", 0, [1, 96, 0, 0, 0, 0]);
}
