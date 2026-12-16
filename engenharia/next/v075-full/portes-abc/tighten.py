from common import *
f=g/'descriptor/host.rs'
sub(f,'''            if let Some(fence) = paging.fence {
                queue_paging_slot((self.paging_id, index), handle, record, fence);
                publication = Ok(0);
            }
            let (stand_in, fallback_shape) = if kept.is_none() && !self.sampler {''','''            let (stand_in, fallback_shape) = if let Some(fence) = paging.fence {
                queue_paging_slot((self.paging_id, index), handle, record, fence);
                publication = Ok(0);
                // This exact record was already visible. Keep its old
                // resident copy until the promotion can replace it.
                if made.get() == key && self.keeps(index) {
                    made.set(0);
                    return Mirrored::Resolved(Some(view));
                }
                // Constructing the neutral texture itself waits for a GPU
                // upload. A typed null is safe even on a stalled device.
                (None, null_for_shaped(&view, at))
            } else if kept.is_none() && !self.sampler {''')
# A live resource must not be treated as unmade on a subsequent free.
sub(f,'                    made.set(0);\n                    return Mirrored::Resolved(Some(view));','                    made.set(REMADE_AWAY);\n                    return Mirrored::Resolved(Some(view));')
sub(f,'pending.ticket) || made.get() != 0)','pending.ticket) || !matches!(made.get(), 0 | REMADE_AWAY))')
sub(f,'}\n\n\nimpl HostHeap {\n    pub(super) fn forget_paging','}\n\nimpl HostHeap {\n    pub(super) fn forget_paging')
sub(f,'        let record = super::read_record::<3>(handle);\n        if retry.is_some_and','''        let record = super::read_record::<3>(handle);
        if retry.is_some_and''')
f=g/'residency.rs'
sub(f,'        && !crate::cardmem::figures().is_some_and(|f| f.over_budget())','        && !OVER_BUDGET.load(Ordering::Relaxed)')
sub(f,'static PAGING_BACKOFF:', '''// Reuse the existing frame sample, avoiding a memory query or mutex on creation.
static OVER_BUDGET: AtomicBool = AtomicBool::new(false);

pub(crate) fn note_budget(over: bool) {
    OVER_BUDGET.store(over, Ordering::Relaxed);
}

static PAGING_BACKOFF:''')
sub(g/'cardmem.rs','    l.figures = fresh_figures();','''    l.figures = fresh_figures();
    crate::residency::note_budget(l.figures.is_some_and(|f| f.over_budget()));''')
f=g/'residency.rs'
s=read(f).replace('\n\n\n','\n\n')
save(f,s)
f=g/'host.rs'
sub(f,'                        let notes = r.notes.lock().unwrap_or_else(|e| e.into_inner());\n                        history','''                        let Ok(notes) = r.notes.try_lock() else { return Vec::new() };
                        history''')
sub(f,'                    } else if let Some(r) = run {\n                        let pipelines = r.pipelines.lock().unwrap_or_else(|e| e.into_inner());','''                    } else if let Some(r) = run && let Ok(pipelines) = r.pipelines.try_lock() {''')

