from common import *
f=g/'descriptor/host.rs'
l=m/f
s=read(f)
s=s.replace('use std::sync::Mutex;', '''use std::sync::{LazyLock, Mutex};
use std::sync::atomic::{AtomicU64, AtomicUsize, Ordering};
use std::collections::HashMap;
use crate::residency::{Publication, PublicationFence};''',1)
s=s.replace('pub(crate) struct HostHeap {','pub(crate) struct HostHeap {\n    paging_id: u64,')
s=s.replace('            made_ready: (0..count)', '''            paging_id: {
                static NEXT: AtomicU64 = AtomicU64::new(1);
                NEXT.fetch_add(1, Ordering::Relaxed)
            },
            made_ready: (0..count)''')
block=lines(l,409,481)
block=block[:block.index('#[derive(Default)]')] if '#[derive(Default)]' in block else block
block=block.replace('    source: Option<usize>,\n','').replace('handle, record, fence, source,','handle, record, fence,')
block=block.replace('            let heap = unsafe', '''            // SAFETY: SHADER_HEAPS stays read locked until the remake
            // completes. Heap::drop takes its write lock before freeing memory.
            let heap = unsafe''').replace('if host.paging_id == id =>','if host.paging_id == id && heap.handle(index) == Some(pending.handle) =>').replace('By::Drain, Again::Paging(&pending)','By::Drain, true, Some(&pending)')
s=s.replace('/// Whether ' + chr(96)+'view'+chr(96)+' is of a texture', '''// One ticket per heap lifetime and slot. A cloned fence survives
// residency pruning. Never hold PAGING_SLOTS across a heap/slot lock.
'''+block+'''
impl HostHeap {
    pub(super) fn forget_paging(&self) {
        if PAGING_COUNT.load(Ordering::Acquire) != 0 {
            let mut slots = PAGING_SLOTS.lock().unwrap_or_else(|e| e.into_inner());
            slots.retain(|&(id, _), _| id != self.paging_id);
            PAGING_COUNT.store(slots.len(), Ordering::Release);
        }
    }
}

// Only bindless slots can be republished. Per-list slots must be ready
// before returning to the recorder, or fail before the list can be used.
#[derive(Default)]
struct PagingAttempt {
    bindless: bool,
    retry: bool,
    fence: Option<PublicationFence>,
}

impl PagingAttempt {
    fn settle(&mut self, texture: &ID3D12Resource) -> bool {
        match crate::residency::settle(texture, self.retry) {
            Ok(()) => true,
            Err(Some(fence)) if self.bindless => {
                self.fence = Some(fence);
                false
            }
            Err(Some(fence)) => {
                fence.finish();
                true
            }
            Err(None) => crate::host::fail(format_args!("device lost during texture publication")),
        }
    }
}

/// Whether '''+chr(96)+'view'+chr(96)+' is of a texture',1)
assert 'struct PagingAttempt' in s
s=s.replace('self.make_from(index, handle, by, true)','self.make_from(index, handle, by, true, None)').replace('self.make_from(index, handle, by, false)','self.make_from(index, handle, by, false, None)').replace('self.make_from(index, handle, By::HeapPass, false)','self.make_from(index, handle, By::HeapPass, false, None)')
s=s.replace('by: By, again: bool) -> Mirrored','by: By, again: bool, retry: Option<&PendingSlot>) -> Mirrored')
s=s.replace('''        let [tag, i, generation] = super::read_record::<3>(handle);
        // Generations start''','''        // Under the same stripe as the normal writer, consume only the
        // ticket we inspected and revalidate the current record/generation.
        if let Some(pending) = retry
            && (!remove_paging_slot((self.paging_id, index), pending.ticket) || made.get() != 0)
        {
            return Mirrored::Held;
        }
        let record = super::read_record::<3>(handle);
        if retry.is_some_and(|pending| pending.record != record) {
            return Mirrored::Held;
        }
        let [tag, i, generation] = record;
        // Generations start''')
s=s.replace('        // A slot the title freed while it showed','''        // A record can outlive the object. Pin only a still-live texture
        // for a delayed remake. Placed views resolve their address afresh.
        let _source = match (retry, &view) {
            (Some(_), Some(View::Shader(r, _) | View::Unordered(r, _, _))) => {
                let Some(pin) = crate::resource::held_texture(*r) else { return Mirrored::Held };
                Some(pin)
            }
            (Some(_), None) => return Mirrored::Held,
            _ => None,
        };
        // A slot the title freed while it showed''')
s=s.replace('            let kept = if later {','''            let mut paging = PagingAttempt { bindless: true, retry: retry.is_some(), fence: None };
            let kept = if later {''')
s=s.replace('make_event_found(at, found.take())','make_event_found(at, found.take(), &mut paging)').replace('                match (&event, making) {','                match (&event, making) {\n                    (None, _) if paging.fence.is_some() => {}')
s=s.replace('match make_shaped(&view, at) {','match make_inner(&view, at, &mut paging).map(|v| v.map(|(k, shift, shape, _)| (k, shift, shape))) {')
s=s.replace('            let (stand_in, fallback_shape) = if kept.is_none() && !self.sampler {','''            if let Some(fence) = paging.fence {
                queue_paging_slot((self.paging_id, index), handle, record, fence);
                publication = Ok(0);
            }
            let (stand_in, fallback_shape) = if kept.is_none() && !self.sampler {''')
s=s.replace('make_inner(view, at)?','make_inner(view, at, &mut PagingAttempt::default())?').replace('make_inner(view, write_at)?','make_inner(view, write_at, &mut PagingAttempt::default())?')
s=s.replace('fn make_inner(view: &View, at: D3D12_CPU_DESCRIPTOR_HANDLE)', 'fn make_inner(view: &View, at: D3D12_CPU_DESCRIPTOR_HANDLE, paging: &mut PagingAttempt)').replace('make_inner(&view, at);','make_inner(&view, at, paging);')
s=s.replace('make_event(view, at).map','make_event_found(at, crate::texevents::lookup(view), paging).map')
start=s.index('fn make_event(\n')
s=s[:start]+s[s.index('/// ',s.index('make_event_found(at, crate::texevents::lookup(view))',start)):]
s=s.replace('/// ['+chr(96)+'make_event'+chr(96)+'] of what','/// Make the event view of what')
s=s.replace('    found: Result<(std::sync::Arc<crate::texevents::Hosted>, [u32; 10]), crate::texevents::Miss>,','    found: Result<(std::sync::Arc<crate::texevents::Hosted>, [u32; 10]), crate::texevents::Miss>,\n    paging: &mut PagingAttempt,')
s=s.replace('crate::residency::settle(texture);','if !paging.settle(texture) { return Ok(None) }',2).replace('crate::residency::settle(texture);','if !paging.settle(texture) { return None }')
save(f,s)
sub(g/'descriptor.rs','            crate::draw::forget_heap(&host);','            host.forget_paging();\n            crate::draw::forget_heap(&host);')
sub(g/'host.rs','        let due = crate::texevents::due();','''        if crate::descriptor::host::PAGING_COUNT.load(Ordering::Acquire) != 0 {
            crate::descriptor::host::retry_paging_slots();
        }
        let due = crate::texevents::due();''')
sub(g/'residency.rs','impl PublicationFence {','''impl PublicationFence {
    pub(crate) fn finish(&self) {
        if let Err(e) = wait_for(&self.fence, self.value, Instant::now() + GATE_WAIT) {
            crate::host::fail(format_args!("texture paging failed before per-list publication: {e}"));
        }
    }
''')
sub(g/'texevents.rs','    crate::descriptor::stage::left(late.address, late.address + 1);','    crate::descriptor::stage::promoted(late.address);')
sub(g/'descriptor/stage.rs','/// The kept views of placed memory,','''/// A mip promotion can leave the title record unchanged. Invalidate
/// in-flight range lookups as well as the named placed generation.
pub(crate) fn promoted(address: u64) {
    let end = address.saturating_add(1);
    changed(address, end);
    left(address, end);
}

#[test]
fn repeated_promotion_invalidates_identical_placed_addresses() {
    let address = 0x1234_5000;
    for _ in 0..2 {
        let stamp = seq();
        promoted(address);
        assert!(met_since(stamp, (address, address + 1)));
    }
    let rolled = VecDeque::from([(LOG as u64 + 1, 1, 2)]);
    assert!(met_in(&rolled, 0, (address, address + 1)));
}

/// The kept views of placed memory,''')

