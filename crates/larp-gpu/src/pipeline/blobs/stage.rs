//! Small one-shot read-ahead for the earliest previously used keys. The
//! driver still validates the content on demand. No speculative driver
//! objects for disk hits. No work in the absence of a lazy prediction.
use super::{Arc, AtomicU64, HashMap, Mutex, OnceLock, Relaxed};
use std::io::Read;

const LIMIT: u64 = 16 << 20;
const SINGLE: u64 = 1 << 20;
const FILES: u64 = 128;
static READS: AtomicU64 = AtomicU64::new(0);
static HITS: AtomicU64 = AtomicU64::new(0);
static USED: AtomicU64 = AtomicU64::new(0);
static STAGED: OnceLock<Mutex<HashMap<String, Arc<[u8]>>>> = OnceLock::new();

pub(super) fn prefetch(name: &str) {
    static ON: OnceLock<bool> = OnceLock::new();
    if !*ON.get_or_init(|| std::env::var_os("LARP_PSO_READ_AHEAD").is_none_or(|x| x != "0"))
        || USED.load(Relaxed) >= LIMIT
        || READS.load(Relaxed) >= FILES
    {
        return;
    }
    if super::QUEUED
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .as_ref()
        .is_some_and(|q| q.contains_key(name))
    {
        return;
    }
    let Some(dir) = super::entries() else { return };
    if READS.fetch_add(1, Relaxed) >= FILES {
        return;
    }
    let io=crate::f2::phase(2);
    let Ok(file) = std::fs::File::open(super::path_of(dir, name)) else {
        return;
    };
    let Ok(meta) = file.metadata() else { return };
    if !meta.is_file() || meta.len() > SINGLE || meta.len() <= super::HEADER as u64 {
        return;
    }
    let mut bytes = Vec::with_capacity(meta.len() as usize);
    if file.take(SINGLE + 1).read_to_end(&mut bytes).is_err() || bytes.len() as u64 != meta.len() {
        return;
    }
    drop(io);
    let Some(data) = crate::f2::measure(3,||super::validated_payload(&bytes)) else {
        return;
    };
    let data = Arc::<[u8]>::from(data);
    let mut map = STAGED
        .get_or_init(Mutex::default)
        .lock()
        .unwrap_or_else(|e| e.into_inner());
    if !super::super::make::ahead::open() || USED.load(Relaxed) + data.len() as u64 > LIMIT {
        return;
    }
    // Cumulative, not recycled. Unused guesses cannot trigger repeated I/O.
    USED.fetch_add(data.len() as u64, Relaxed);
    map.insert(name.to_owned(), data);
}

pub(super) fn remove(name: &str) -> Option<Arc<[u8]>> {
    STAGED
        .get()?
        .lock()
        .unwrap_or_else(|e| e.into_inner())
        .remove(name)
}

pub(super) fn take(name: &str) -> Option<Arc<[u8]>> {
    let bytes = remove(name)?;
    HITS.fetch_add(1, Relaxed);
    Some(bytes)
}

pub(super) fn expire() {
    let Some(staged) = STAGED.get() else { return };
    static EXPIRED: std::sync::atomic::AtomicBool = std::sync::atomic::AtomicBool::new(false);
    if EXPIRED.swap(true, Relaxed) {
        return;
    }
    let unused = std::mem::take(&mut *staged.lock().unwrap_or_else(|e| e.into_inner()));
    #[cfg(test)]
    if super::super::replay::standalone() {
        println!(
            "STAGED reads={} hits={} bytes={} unused={}",
            READS.load(Relaxed),
            HITS.load(Relaxed),
            USED.load(Relaxed),
            unused.len()
        );
    }
    tracing::info!(
        reads = READS.load(Relaxed),
        hits = HITS.load(Relaxed),
        bytes = USED.load(Relaxed),
        unused = unused.len(),
        "pipeline ahead: validated blob reads"
    );
}
