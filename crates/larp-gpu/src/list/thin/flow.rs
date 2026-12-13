//! Transfer closed recording generations to the ordered submission worker.
//! No ownership of a mutable title front escapes. Reset creates a new generation.
//! The old back stays out of BACKS until after detach, even across a title Release.
use super::{
    Arc, AtomicU64, Front, OnceLock, Recording, Relaxed, This, front, is_front, join_batch,
};

pub(crate) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        let on = std::env::var("LARP_FLOW").as_deref() == Ok("1")
            && !cfg!(any(feature = "diagnostics", feature = "s03a"))
            && crate::submitahead::on();
        if on {
            tracing::info!("flow: closed recordings join on the ordered submission worker");
        }
        on
    })
}

pub(super) fn before_external(f: &Front) {
    if f.submitted && enabled() {
        crate::submitahead::drain(crate::submitahead::Drain::Other);
    }
}

pub(crate) struct Batch(Vec<Arc<Recording>>);
static BATCHES: AtomicU64 = AtomicU64::new(0);
static OPEN: AtomicU64 = AtomicU64::new(0);
static LEFT: AtomicU64 = AtomicU64::new(0);
static JOIN_US: AtomicU64 = AtomicU64::new(0);

pub(crate) fn capture(lists: &[This]) -> Option<Batch> {
    if lists.is_empty() {
        return None;
    }
    let mut slots = Vec::with_capacity(lists.len());
    let mut open = 0;
    for &l in lists {
        if !is_front(l) {
            return None;
        }
        let f = front(l);
        if !f.closed || f.submitted || !f.unrecorded.is_empty() {
            return None;
        }
        let rec = f.recording.as_ref()?;
        open += u64::from(!rec.done());
        slots.push(Arc::clone(rec));
    }
    // Commit only after validating the whole batch. Duplicates retain their positions.
    for &l in lists {
        front(l).submitted = true;
    }
    BATCHES.fetch_add(1, Relaxed);
    OPEN.fetch_add(open, Relaxed);
    Some(Batch(slots))
}

impl Batch {
    pub(crate) fn finish(self, submit: impl FnOnce(&[This])) {
        let start = std::time::Instant::now();
        let mut pending: Vec<_> = self.0.iter().filter(|r| !r.done()).cloned().collect();
        LEFT.fetch_add(pending.len() as u64, Relaxed);
        join_batch(&mut pending);
        JOIN_US.fetch_add(start.elapsed().as_micros() as u64, Relaxed);
        let backs: Vec<_> = self
            .0
            .iter()
            .enumerate()
            .map(|(i, r)| {
                let back = r.back();
                assert!(r.done() && !back.is_null(), "incomplete closed recording");
                crate::timeline::event("thin_back", 0, [back as u64, i as u64, 0, 0, 0, 0]);
                back
            })
            .collect();
        submit(&backs);
    }
}

pub(crate) fn line(frames: f64) {
    if enabled() {
        let per = |x: &AtomicU64| x.swap(0, Relaxed) as f64 / frames;
        tracing::info!(
            "flow per frame: batches={:.3} pending_at_title={:.3} pending_at_worker={:.3} join_ms={:.3}",
            per(&BATCHES),
            per(&OPEN),
            per(&LEFT),
            per(&JOIN_US) / 1000.
        );
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::list::{List, Made, boxed};
    use std::ptr::null;
    use std::sync::atomic::Ordering::Acquire;

    fn fixture() -> Box<List> {
        let mut list = boxed(0, null(), Made::Front);
        list.thin.begin(0, null());
        // Hold the recording before service. The test will play the translator.
        super::super::held(&list.thin.recording.as_ref().unwrap().inner).scheduled = true;
        list.thin.close();
        list
    }

    #[test]
    fn fallback_is_atomic() {
        let mut list = fixture();
        let ptr: This = std::ptr::from_mut(&mut *list).cast();
        assert!(capture(&[ptr, null()]).is_none());
        assert!(!list.thin.submitted);
        list.thin.closed = false;
        assert!(capture(&[ptr]).is_none());
        list.thin.closed = true;
        list.thin.unrecorded.push(vec![1]);
        assert!(capture(&[ptr]).is_none());
        assert!(!list.thin.submitted);
    }

    #[test]
    fn pending_generations_survive_reset_release_and_duplicates() {
        let mut a = fixture();
        let mut b = fixture();
        let x: This = std::ptr::from_mut(&mut *a).cast();
        let y: This = std::ptr::from_mut(&mut *b).cast();
        let batch = capture(&[x, y, x]).unwrap();
        assert!(capture(&[x]).is_none());
        let ra = batch.0[0].clone();
        let rb = batch.0[1].clone();
        let weak = Arc::downgrade(&ra);
        a.thin.begin(0, null());
        drop(b);
        assert!(!ra.abandoned.load(Acquire) && !rb.abandoned.load(Acquire));
        assert!(!ra.done() && !rb.done());
        let (tx, rx) = std::sync::mpsc::channel();
        crate::submitahead::push_recordings(3, std::time::Instant::now(), move || {
            batch.finish(|backs| {
                tx.send(backs.iter().map(|&p| p as usize).collect::<Vec<_>>())
                    .unwrap()
            });
        });
        rb.run();
        assert!(rx.try_recv().is_err());
        ra.run();
        let expected = vec![ra.back() as usize, rb.back() as usize, ra.back() as usize];
        assert_ne!(expected[0], expected[1]);
        drop((ra, rb));
        assert_eq!(
            rx.recv_timeout(std::time::Duration::from_secs(5)).unwrap(),
            expected
        );
        let (tx, rx) = std::sync::mpsc::channel();
        crate::submitahead::push_call(move || tx.send(weak.upgrade().is_none()).unwrap());
        assert!(rx.recv_timeout(std::time::Duration::from_secs(5)).unwrap());
    }
}
