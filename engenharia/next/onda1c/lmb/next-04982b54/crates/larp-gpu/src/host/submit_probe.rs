//! Sparse output for the normal card-times run. No new GPU queries or waits.
//! Sample the synchronous path up to issue only, not its wait for completion.
use std::{sync::OnceLock, time::Instant};
pub(super) struct Probe(Option<Sample>);
struct Sample {
    last: Instant,
    elapsed: [u64; 13],
    threshold: u64,
}
impl Probe {
    pub(super) fn begin() -> Self {
        static US: OnceLock<u64> = OnceLock::new();
        let threshold = *US.get_or_init(|| {
            std::env::var("LARP_S31_SUBMIT_US")
                .ok()
                .and_then(|v| v.parse().ok())
                .unwrap_or(0)
        });
        Self((threshold != 0).then(|| Sample {
            last: Instant::now(),
            elapsed: [0; 13],
            threshold,
        }))
    }
    #[inline]
    pub(super) fn mark(&mut self, i: usize) {
        if let Some(s) = &mut self.0 {
            let now = Instant::now();
            s.elapsed[i] = now.saturating_duration_since(s.last).as_micros() as u64;
            s.last = now;
        }
    }
    pub(super) fn report(mut self, submission: u64, queue: usize, lists: usize, late: bool) {
        self.mark(12);
        let Some(s) = self.0 else { return };
        let total: u64 = s.elapsed.iter().sum();
        if total >= s.threshold || submission % 128 == 0 {
            let [
                enter,
                plan,
                dependencies,
                sweep,
                slots,
                order,
                collect,
                watch_recheck,
                steps_flush,
                snapshots,
                uploads,
                before,
                issue,
            ] = s.elapsed;
            tracing::info!(
                frame = crate::frame::current(),
                submission,
                queue,
                lists,
                late,
                total,
                enter,
                plan,
                dependencies,
                sweep,
                slots,
                order,
                collect,
                watch_recheck,
                steps_flush,
                snapshots,
                uploads,
                before,
                async_issue_us = if late { issue } else { 0 },
                sync_before_issue_us = if late { 0 } else { issue },
                "S31 submit us"
            );
        }
    }
}
