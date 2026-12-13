p='pipeline/make.rs'
s=read(p)
a=section(s,'/// Issue #129: during bulk','/// Whether bulk startup/loading')
sub(p,a,'''/// Throttle only *unclaimed* bulk jobs. An accepted request must never
/// wait for commit recovery behind its own MAKING state. No driver or OS
/// calls are made under the queue lock.
fn throttle_bulk(worker: usize, was_low: bool, available: Option<u64>) -> bool {
    let limit = if was_low { 6 << 30 } else { COMMIT_LOW_BYTES };
    worker >= THROTTLED_WORKERS && available.is_some_and(|n| n < limit)
}

''')
sub(p,'wait_for_commit_headroom','throttle_bulk',3)
sub(p,'''                        } else {
                            throttle_bulk(i);
                        }''','''                        }''')
sub(p,'''    let req_cap = in_world_requested_cap();
    loop {''','''    let req_cap = in_world_requested_cap();
    let mut low = false;
    loop {
        if bulk_building() && worker >= THROTTLED_WORKERS
            && (!queue.queued.is_empty() || !queue.compute_queued.is_empty())
        {
            if let Some(p) = queue.pop_requested(worker) {
                return Job::Normal(p);
            }
            drop(queue);
            low = throttle_bulk(worker, low, avail_commit_bytes());
            queue = QUEUE.lock().unwrap_or_else(|e| e.into_inner());
            if low && bulk_building() {
                if let Some(p) = queue.pop_requested(worker) {
                    return Job::Normal(p);
                }
                queue = AVAILABLE.wait_timeout(queue, Duration::from_millis(100))
                    .unwrap_or_else(|e|e.into_inner()).0;
                continue;
            }
        }''')
sub(p,'    fn offline_compile_slots_follow_the_bulk_throttle() {','''    fn persistent_low_commit_cannot_strand_a_request() {
        let mut q = Queue::new();
        for worker in 2..8 {
            let p = Arc::new(Pending::new(Vec::new(), None));
            assert_eq!(q.push(&p, QUEUED), Some(true));
            for _ in 0..8 {
                assert!(throttle_bulk(worker, true, Some(1)));
                assert!(q.pop_requested(worker).is_none());
                assert_eq!(p.queue_state.load(Ordering::Acquire), QUEUED);
            }
            assert_eq!(q.push(&p, REQUESTED), Some(false));
            assert!(Arc::ptr_eq(&p, &q.pop_requested(worker).unwrap()));
            assert_eq!(p.queue_state.load(Ordering::Acquire), MAKING);
            assert!(q.pop(worker).is_none());
        }
        assert!(!throttle_bulk(0, true, Some(0)));
        assert!(!throttle_bulk(1, true, Some(0)));
        assert!(throttle_bulk(2, true, Some(5 * GIB)));
        assert!(!throttle_bulk(2, true, Some(6 * GIB)));
    }

    #[test]
    fn offline_compile_slots_follow_the_bulk_throttle() {''')
p='pipeline.rs'
sub(p,'    translation_gate: Mutex<()>,','    translation_gate: Mutex<()>,\n    quad_gate: Mutex<()>,')
for f in ['pipeline.rs','pipeline/replay.rs']:
 import re
 put(f,re.sub(r'(?m)^([ ]*)translation_gate: std::sync::Mutex::new\(\(\)\),',r'\g<0>\n\1quad_gate: std::sync::Mutex::new(()),',read(f)))
sub(p,'    fn quad_translated_slow(&self) -> Option<&Translated> {','''    fn quad_translated_slow(&self) -> Option<&Translated> {
        // The quad path may acquire the base gate, never vice versa.
        let _gate = self.quad_gate.lock().unwrap_or_else(|e| e.into_inner());''')
sub(p,"""    // keep negative caching. Only plain stages are probed (no quad or
    // replacement fallback), serialized by the shader's translation_gate.""",'    // keep negative caching. Each variant holds its own gate.')
