p='frame.rs'
s=read(p);s=s[:s.index('        for frame in [0,1,2,77,78,20068]')]+'''        assert_eq!(resolved_interval(16667,rate).as_micros(),match rate{30=>33333,40=>25000,_=>16667});
        assert_eq!(resolved_interval(50000,rate).as_micros(),50000);
'''+s[s.index('    }\n    assert_eq!(resolved_interval(16667,0)'):]
s+='''
#[cfg(test)]
#[test]
#[ignore="separate process per event cadence"]
fn profile_clock_events() {
    let rate=pacing_rate();
    let period=match rate { 30=>33333,40=>25000,60=>16667,_=>panic!("profile") };
    // Use non-origin events on the actual clock, without initializing
    // title, reflex, watchdog or presentation. Include a real timeout,
    // five resets, a slow cutscene and a deliberately missed interval.
    let kind=if ORIGIN == 0 {1} else {0};
    let mut token=321u64;
    let device=std::ptr::null();
    for (round,ask) in [16667,16667,50000,16667,16667].into_iter().enumerate() {
        let before=last(kind).load(Ordering::Relaxed);
        assert_eq!(set_interval(device,device,ask,1,0),S_OK);
        assert_eq!(clock_interval().as_micros(), u128::from(ask.max(period)));
        assert_eq!(wait(device,kind,0,std::ptr::null(),0,&mut token),TIMEOUT);
        assert_eq!(last(kind).load(Ordering::Relaxed),before);
        let start=Instant::now();
        for _ in 0..5 {
            assert_eq!(wait(device,kind,500,std::ptr::null(),0,&mut token),S_OK);
        }
        let us=start.elapsed().as_micros();
        assert_eq!(token,321);
        let latest=last(kind).load(Ordering::Relaxed);
        assert!(latest>=before+5);
        let step=clock_interval();
        std::thread::sleep(step*2);
        assert_eq!(wait(device,kind,500,std::ptr::null(),0,&mut token),S_OK);
        assert!(last(kind).load(Ordering::Relaxed)>latest);
        println!("EVENT rate={rate} round={round} ask={ask} period={} elapsed_us={us} ticks={}",step.as_micros(),latest-before);
    }
}
'''
put(p,s)
p='pipeline.rs'
sub(p,'''        let _gate = self.quad_gate.lock().unwrap_or_else(|e| e.into_inner());
        timed(
            &self.quad,''','''        quad_once(
            &self.quad_gate, &self.quad,''')
sub(p,'''fn timed(cell: &OnceLock<Option<Translated>>, init: impl FnOnce() -> Option<Translated>) -> Option<&Translated> {''','''fn timed<T>(cell: &OnceLock<Option<T>>, init: impl FnOnce() -> Option<T>) -> Option<&T> {''')
sub(p,"/// The time taken to have a shader's translation",'''fn quad_once<'a, T>(gate: &Mutex<()>, cell: &'a OnceLock<Option<T>>, init: impl FnOnce() -> Option<T>) -> Option<&'a T> {
    let _gate = gate.lock().unwrap_or_else(|e| e.into_inner());
    timed(cell,init)
}

/// The time taken to have a shader's translation''')
p='pipeline/make/ahead.rs'
sub(p,'''    fn failed_speculative_translation_is_retryable_and_demand_failure_is_final() {
        let cell = OnceLock::new();''','''    fn shared_quad_translation_is_single_flight() {
        use std::sync::atomic::AtomicUsize;
        let cell = OnceLock::new();
        let gate = Mutex::new(());
        let calls=AtomicUsize::new(0);
        let barrier=std::sync::Barrier::new(6);
        std::thread::scope(|s| {
            for i in 0..6 {
                let execute = || super::super::super::quad_once(&gate,&cell,||{
                    calls.fetch_add(1,Ordering::SeqCst);
                    std::thread::sleep(Duration::from_millis(5));
                    Some(72u32)
                });
                let fence=&barrier;
                s.spawn(move ||{
                    fence.wait();
                    let result=if i<4 {probe(execute)} else {execute()};
                    assert_eq!(result,Some(&72));
                });
            }
        });
        assert_eq!(calls.load(Ordering::SeqCst),1);
    }

    #[test]
    fn failed_speculative_translation_is_retryable_and_demand_failure_is_final() {
        let cell: OnceLock<Option<u32>> = OnceLock::new();''')
