//! Host texture support for streaming compaction, included by texevents.

use super::*;

impl Hosted {
    pub(crate) fn compaction_slot_count(handle: u64) -> usize {
        with_registry(|registry| registry.by_address.get(&handle).map_or(0, |slots| slots.len()))
    }

    pub(crate) fn complete_for_compaction(&self, finished: u64) -> bool {
        let sent = self.sent.load(Relaxed);
        self.ready() && sent != 0 && sent <= finished && self.queued.load(Relaxed) == 0
    }

    /// The copy has been queued ahead of this submission. Preserve metadata
    /// for views, but give the replacement its own publication epoch.
    pub(crate) fn relocated(
        &self,
        texture: ID3D12Resource,
        bytes: u64,
        number: u64,
    ) -> Arc<Hosted> {
        ALIVE[0].fetch_add(1, Relaxed);
        ALIVE[1].fetch_add(bytes, Relaxed);
        let sized = &ALIVE_BY[size_class(bytes)];
        sized[0].fetch_add(1, Relaxed);
        sized[1].fetch_add(bytes, Relaxed);
        MADE[self.kind].fetch_add(1, Relaxed);
        Arc::new(Hosted {
            desc: self.desc,
            title: self.title,
            made: OnceLock::from(Some((texture, bytes))),
            kind: self.kind,
            ready: AtomicBool::new(true),
            sent: AtomicU64::new(number),
            queued: Default::default(),
            left: AtomicBool::new(false),
            entries: Default::default(),
            early: Early::new(),
            early_state: Default::default(),
            rest: self.rest,
            present: std::sync::atomic::AtomicU32::new(self.present.load(Relaxed)),
        })
    }
}
