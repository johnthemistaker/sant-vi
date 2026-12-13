p='pipeline/make.rs'
sub(p,'ahead: Option<Box<ahead::Slot>>','ahead: OnceLock<Box<ahead::Slot>>')
sub(p,'ahead: None,','ahead: OnceLock::new(),',2)
sub(p,'    ahead_active: usize,','    hints: VecDeque<Arc<Pending>>,\n    ahead_active: usize,')
sub(p,'            ahead_active: 0,','            hints: VecDeque::new(),\n            ahead_active: 0,')
sub(p,'&& !queue.ahead.is_empty() {','&& (!queue.ahead.is_empty() || !queue.hints.is_empty()) {')
sub(p,'if let Some((_, p)) = queue.ahead.pop_first() {','if let Some(p) = queue.hints.pop_front().or_else(|| queue.ahead.pop_first().map(|(_, p)| p)) {')
sub(p,'                queue.ahead.clear();','                queue.hints.clear();\n                queue.ahead.clear();')
p='pipeline/make/ahead.rs'
sub(p,'p.ahead = Some(Box::new(Slot {','let _ = p.ahead.set(Box::new(Slot {')
sub(p,'let Some(slot) = &p.ahead else { return };','let Some(slot) = p.ahead.get() else { return };',2)
sub(p,'if slot.queued.swap(true, Ordering::Relaxed)','if slot.rank == HINT || slot.queued.swap(true, Ordering::Relaxed)')
sub(p,'missed(p.ahead.as_deref())','missed(p.ahead.get().map(Box::as_ref))')
sub(p,'let slot = p.ahead.as_ref()?;','let slot = p.ahead.get()?;')
sub(p,'item.ahead.as_ref()','item.ahead.get()')
sub(p,'if let Some(s) = &item.ahead {','if let Some(s) = item.ahead.get() {')
sub(p,'    q.ahead.clear();','    q.hints.clear();\n    q.ahead.clear();')
sub(p,'    if !room() || busy {','''    if !room() || busy {
        if slot.rank == HINT {
            return;
        }''')
sub(p,'                if open() {\n                    q.ahead.insert','                if open() && slot.rank != HINT {\n                    q.ahead.insert')
sub(p,'            shelf.len() < 128 &&','''            // At most four not-yet-consumed first-bind guesses. They
            // cannot push out a ranked object or exceed the common budget.
            let room = slot.rank != HINT || shelf.iter().filter(|(p,_)| p.ahead.get().is_some_and(|s| s.rank == HINT)).count() < 4;
            room && shelf.len() < 128 &&''')
sub(p,'pub(super) fn launch_catalog() {','''const HINT: usize = usize::MAX;

pub(crate) fn hints_enabled() -> bool {
    static ENABLED: OnceLock<bool> = OnceLock::new();
    *ENABLED.get_or_init(|| super::adaptive::enabled() &&
        std::env::var_os("LARP_PSO_BIND_HINT").is_some_and(|x| x == "1"))
}

/// An actual recorded bind is stronger evidence than a prediction. Never
/// wait on a producer, retain a title object, or treat a bind as a draw.
/// A missed admission falls through to normal demand, including on failure.
pub(in crate::pipeline) fn bind_hint(p: &Arc<Pending>) {
    if p.made.get().is_some() || p.ahead.get().is_some()
        || p.asked.load(Ordering::Acquire) != u64::MAX
        || p.shaders.is_empty() || !open() || super::adaptive::busy()
        || super::super::skipped_shader(&p.shaders).is_some()
        || !plan().is_some_and(|plan| !plan.catalog.is_empty() && plan.hold_bytes != 0)
    {
        return;
    }
    // The regular admission and claim both use this lock. A caller
    // entering after installation must observe the same gate in take().
    let Ok(mut q) = super::QUEUE.try_lock() else { return };
    if q.hints.len() >= 8 || !q.requested.is_empty() || !open()
        || p.queue_state.load(Ordering::Relaxed) != super::NOT_QUEUED
        || p.asked.load(Ordering::Acquire) != u64::MAX
    {
        return;
    }
    if p.ahead.set(Box::new(Slot {
        rank: HINT,
        queued: AtomicBool::new(true),
        started: AtomicBool::new(false),
        value: Mutex::new(None),
    })).is_err() {
        return;
    }
    p.queued_at.store(crate::f2::now(), Ordering::Release);
    q.hints.push_back(p.clone());
    if q.hints.len() == 1 { super::AVAILABLE.notify_all(); }
}

pub(super) fn launch_catalog() {''')
p='pipeline.rs'
sub(p,'/// The host pipeline of a title pipeline;', '''/// The front retained the COM reference before writing SET_PIPELINE.
/// No draw, title address or pointer to a recording is sent to the worker.
pub(crate) fn recorded_bind(this: This) {
    if !this.is_null() && make::ahead::hints_enabled() {
        let p = pipeline(this);
        if !p.builder {
            make::ahead::bind_hint(&p.host);
        }
    }
}

/// The host pipeline of a title pipeline;''')
p='list/thin.rs'
sub(p,'        self.words.push(op | (args.len() as u64) << 16);','''        if op == Plain::SET_PIPELINE as u64 || op == RESET {
            crate::pipeline::recorded_bind(args[0] as This);
        }
        self.words.push(op | (args.len() as u64) << 16);''')
p='pipeline/replay.rs'
sub(p,'        let mem1 = memory(&adapter);','''        if let Some(ms) = std::env::var("SANT_HINT_MS").ok().and_then(|v| v.parse::<u64>().ok()) {
            if make::ahead::hints_enabled() {
                for p in psos.iter().skip(hits).take(8) {
                    make::ahead::bind_hint(p);
                    make::ahead::bind_hint(p);
                }
            }
            std::thread::sleep(Duration::from_millis(ms));
        }
        let mem1 = memory(&adapter);''')