//! Submit relocation ahead of this submission's lists and order it with compute.

use super::*;
use crate::mips::CompactionMove;

impl Host {
    /// Called under the submission lock, before this submission's mip
    /// uploads. Relocation only reads textures whose earlier upload landed.
    pub(super) fn compact_streamed_textures(&self, number: u64) {
        use crate::texevents::Hosted;
        let send = |moves: &[CompactionMove]| self.send_compacted_textures(number, moves);
        let adaptive = crate::texheap::compaction::mode() == 2;
        let handles = if adaptive {
            crate::mips::compact_adaptive(
                &self.device,
                number,
                || self.texture_compaction_idle(number),
                Hosted::complete_for_compaction,
                Hosted::relocated,
                send,
            )
        } else {
            crate::mips::compact_streaming(
                &self.device,
                number,
                Hosted::complete_for_compaction,
                Hosted::relocated,
                send,
            )
        };
        let measure = adaptive && !handles.is_empty() && crate::f2::on();
        let started = measure.then(std::time::Instant::now);
        let mut refreshed = 0;
        for handle in handles {
            let slots = crate::texevents::slots_showing(handle);
            crate::mips::remade(slots.len() as u64);
            refreshed += slots.len();
            for slot in slots {
                crate::descriptor::remake(slot, crate::descriptor::host::By::Drain);
            }
        }
        if let Some(started) = started {
            crate::f2::emit(
                "texture_publish",
                format_args!(
                    "submission={number} slots={refreshed} cpu_us={}",
                    started.elapsed().as_micros(),
                ),
            );
        }
    }

    // No preceding title list may fetch a mutable bindless descriptor.
    // A GPU completion can be newer than the relay's CPU watermark. The
    // submission lock prevents a new title send between these observations
    // and publication. Mip uploads and the copy itself use the direct queue.
    fn texture_compaction_idle(&self, number: u64) -> bool {
        if finished() >= number.saturating_sub(1) {
            return true;
        }
        [crate::queues::GRAPHICS, crate::queues::COMPUTE]
            .into_iter()
            .all(|q| {
                let latest = self.signalled[q].load(Ordering::Acquire);
                // SAFETY: a query on this host's live queue fence.
                let done = unsafe { self.fences[q].GetCompletedValue() };
                done != u64::MAX && done >= latest
            })
    }

    fn send_compacted_textures(&self, number: u64, moves: &[CompactionMove]) -> bool {
        let _zone = larp_tracy::zone!("mips: compact streamed textures");
        let Some((lease, list)) = self.small_list() else {
            return false;
        };
        crate::cardzones::layer(&list, true, "layer: streamed texture compaction");
        let closed = unsafe {
            for job in moves {
                crate::texheap::compaction::record_copy(&list, job.from(), &job.into, job.rest());
            }
            crate::cardzones::layer_close(&list);
            list.Close().and_then(|()| list.cast::<ID3D12CommandList>())
        };
        let command = match closed {
            Ok(command) => command,
            Err(error) => {
                tracing::warn!(%error, "streamed texture compaction copy list failed");
                // Drop the unusable list before giving its allocator back.
                drop(list);
                drop(lease);
                return false;
            }
        };

        // Direct queue order covers graphics readers; this send orders
        // earlier compute flights too, including reads via bindless views.
        // The regular sends signal orders later compute lists after the copy.
        self.graphics_send(crate::queues::SEND_MIP_HANDLES, |_| false);
        unsafe { self.queues[crate::queues::GRAPHICS].ExecuteCommandLists(&[Some(command)]) };
        self.card_sent(crate::queues::GRAPHICS);
        let held: Vec<_> = moves
            .iter()
            .map(|job| (job.from().clone(), job.into.clone()))
            .collect();
        retire(held);
        keep_small(number, (lease, list), Vec::new());
        true
    }
}
