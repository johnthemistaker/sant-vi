from port import *
def section(s,start,end):
 i=s.index(start)
 return s[i:s.index(end,i)]
def rep(s,a,b):
 assert s.count(a)==1,a[:96]
 return s.replace(a,b)
def swap(s,a,b,c):
 return rep(s,section(s,a,b),c)
s=t.read_text()
up=show('v0.7.6',t)
s=swap(s,'fn pack_owner','#[cfg(windows)]\nfn duplicate_current',section(up,'pub(crate) fn pack_owner','#[cfg(windows)]\nfn duplicate_current'))
s=swap(s,'struct WorkerCtrl {','    #[inline]\n    fn is_boosted',section(up,"pub(crate) struct WorkerRegistration","    #[inline]\n    pub(crate) fn is_boosted"))
s=rep(s,'            match prio_mode {\n                PriorityMode::AboveNormal','''            let _registration = (prio_mode == PriorityMode::Demand)
                .then(|| WORKER_SLOTS[slot].register_current_thread());
            match prio_mode {
                PriorityMode::AboveNormal''')
s=rep(s,'''                PriorityMode::Demand => {
                    WORKER_SLOTS[slot].register_current_thread();
                }
                PriorityMode::Normal | PriorityMode::NormalUnthrottled => {}''','''                PriorityMode::Demand | PriorityMode::Normal | PriorityMode::NormalUnthrottled => {}''')
s=swap(s,'fn threads() -> usize {','#[cfg(test)]\nfn priority_for',section(up,'static TOPOLOGY:','#[cfg(test)]\nfn priority_for').replace('static TOPOLOGY: OnceLock<(usize, usize)>','static TOPOLOGY: OnceLock<usize>').replace('pub fn set_stream_topology(physical: usize, background: usize)','pub fn set_translator_cores(physical: usize)').replace('TOPOLOGY.set((physical, background))','TOPOLOGY.set(physical)').replace('TOPOLOGY.get().map_or(0, |t| t.0)','TOPOLOGY.get().copied().unwrap_or(0)'))
a=up.index('    fn frame_pool_sizing_honours_physical_cores_and_overrides()')
s=rep(s,'mod scheduler_tests {','mod scheduler_tests {\n    #[test]\n'+up[a:up.index('\n    }',a)+6]+'\n')
write(t,s)
write(l,rep(l.read_text(),'mod thin;','mod thin;\npub use thin::set_translator_cores;\npub(crate) use thin::{pack_owner, unpack_owner};'))
p=Path('crates/larp-hle/src/modules/placement.rs')
write(p,rep(p.read_text(),'pub fn start() {','''pub fn start() {
    if let Ok(cores) = classed_cores() {
        larp_gpu::list::set_translator_cores(cores.len());
    }'''))
p=gpu/'pipeline/make.rs'
s=p.read_text()
s=rep(s,'    maker: AtomicU32,','    maker: AtomicU64,')
s=s.replace('maker: AtomicU32::new(0)','maker: AtomicU64::new(0)')
s=rep(s,'fn worker_id(index: usize) -> u32 {','''#[cfg(test)]
fn worker_id(index: usize) -> u64 {''').replace('(index + 1) as u32\n    } else {\n        0\n    }\n}\n\n/// An explicit setting','(index + 1) as u64\n    } else {\n        0\n    }\n}\n\n/// An explicit setting')
s=rep(s,'/// An explicit setting keeps its original meaning.', '''// Publish the worker and a unique generation together while QUEUE is held.
// A delayed waiter must never donate to the next job on the same worker.
fn publish_maker(p: &Pending, worker: usize) {
    static EPOCH: AtomicU64 = AtomicU64::new(1);
    let token = crate::list::pack_owner(worker, EPOCH.fetch_add(1, Ordering::Relaxed));
    p.maker.store(token, Ordering::Release);
}

/// An explicit setting keeps its original meaning.''')
s=s.replace('p.maker.store(worker_id(worker), Ordering::Release);','publish_maker(&p, worker);')
s=s.replace('slot: &AtomicU32,\n    id: u32,','slot: &AtomicU64,\n    id: u64,').replace("slot: &'a AtomicU32,\n    id: u32,","slot: &'a AtomicU64,\n    id: u64,")
s=s.replace('id.checked_sub(1).map(|v| v as usize).filter(|&i| i < locks.len())','crate::list::unpack_owner(id).map(|(i, _)| i).filter(|&i| i < locks.len())')
s=rep(s,"fn new(slot: &'a AtomicU32, id: u32, current_bulk: &'a mut Option<bool>) -> Self {\n        Self { slot, id, current_bulk }", """fn new(slot: &'a AtomicU64, requested: bool, current_bulk: &'a mut Option<bool>) -> Self {
        let id = slot.load(Ordering::Acquire);
        if requested && !bulk_building()
            && let Some((idx, _)) = crate::list::unpack_owner(id)
            && idx < MAX_BOOST_WORKERS
        {
            // A waiter may have donated ABOVE_NORMAL between pop and prepare.
            let _guard = PRIORITY_LOCKS[idx].lock().unwrap_or_else(|e| e.into_inner());
            if !WORKER_BOOSTED[idx].load(Ordering::Acquire) {
                use windows_sys::Win32::System::Threading::{GetCurrentThread, SetThreadPriority};
                // SAFETY: only this worker prepares its own requested job.
                unsafe { SetThreadPriority(GetCurrentThread(), 0) };
                *current_bulk = None;
            }
        }
        Self { slot, id, current_bulk }""")
s=rep(s,'        finish_making_in(self.slot, self.id, &PRIORITY_LOCKS, &WORKER_BOOSTED, |_| {','        let restored = finish_making_in(self.slot, self.id, &PRIORITY_LOCKS, &WORKER_BOOSTED, |_| {')
s=rep(s,'        });\n    }\n}\n\nfn boost_maker_in(','''        });
        if !restored && self.current_bulk.is_none() {
            sync_worker_priority(bulk_building(), self.current_bulk);
        }
    }
}

fn boost_maker_in(''')
s=rep(s,'fn pop(&mut self, worker: usize) -> Option<Arc<Pending>> {','fn pop(&mut self, worker: usize) -> Option<(Arc<Pending>, bool)> {')
s=rep(s,'        let p = requested\n','        let is_requested = requested.is_some();\n        let p = requested\n')
s=rep(s,'        Some(p)\n    }\n\n    /// The first queued graphics','        Some((p, is_requested))\n    }\n\n    /// The first queued graphics')
s=s.replace('fn next(worker: usize, steady: usize) -> Option<(Arc<Pending>, bool)>','fn next(worker: usize, steady: usize) -> Option<(Arc<Pending>, bool, bool)>').replace('queue.pop(worker).map(|p| (p, true))','queue.pop(worker).map(|(p, requested)| (p, true, requested))').replace('queue.pop_requested(worker).map(|p| (p, true))','queue.pop_requested(worker).map(|p| (p, true, true))').replace('return Some((p, false));','return Some((p, false, false));').replace('let Some((p, counts_waiting)) = next','let Some((p, counts_waiting, requested)) = next').replace('Making::new(&p.maker, worker_id(i),','Making::new(&p.maker, requested,')
s=rep(s,'        boost_maker(p, true);\n','')
s=rep(s,'        while p.made.get().is_none() {\n            held = done.wait_timeout','        while p.made.get().is_none() {\n            boost_maker(p, true);\n            held = done.wait_timeout')
s=rep(s,'/// Raises a below-normal/EcoQoS pipeline worker to `THREAD_PRIORITY_NORMAL` when','''/// Lend priority only to the matching generation of the compiling worker when''')
s=rep(s,'                return SetThreadPriority(h, THREAD_PRIORITY_NORMAL) != 0;','''                static PRIORITY: OnceLock<i32> = OnceLock::new();
                let level = *PRIORITY.get_or_init(|| match std::env::var("LARP_PIPELINE_HOLD_PRIORITY") {
                    Ok(v) if v.trim().eq_ignore_ascii_case("normal") => THREAD_PRIORITY_NORMAL,
                    _ => 1,
                });
                return SetThreadPriority(h, level) != 0;''')
s=rep(s,'    fn s02_boost_maker_auto_only_at_blocking_gameplay_waits() {','''    fn generation_guards_repeated_worker_ownership() {
        let first = crate::list::pack_owner(1, 42);
        let next = crate::list::pack_owner(1, 43);
        let slot = AtomicU64::new(next);
        let locks = [Mutex::new(()), Mutex::new(())];
        let boosted = [AtomicBool::new(false), AtomicBool::new(false)];
        assert!(!finish_making_in(&slot, first, &locks, &boosted, |_| unreachable!()));
        assert_eq!(slot.load(Ordering::Acquire), next);
    }

    #[test]
    fn s02_boost_maker_auto_only_at_blocking_gameplay_waits() {''')
write(p,s)
