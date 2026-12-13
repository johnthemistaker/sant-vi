from pathlib import Path
root=Path('src/crates/larp-gpu/src')
def load(name):
 global p,s
 p=root/(name+'.rs');s=p.read_text()
def x(a,b,n=1):
 global s
 assert a in s,a
 s=s.replace(a,b,n)
def save():p.write_bytes(s.encode())
load('shadow')
i=s.index('        gap.unwrap_or_else');j=s.index('    } else {\n        (start, len)',i)
s=s[:i]+'''        let Some(bounds) = gap else {
            // Reject before consulting an old CPU mirror. window_over_taken
            // counts WindowPart exactly once, including for an unbounded SRV.
            crate::regions::window_over_taken(
                address as usize, (reach-address) as usize, start as usize,
                len as usize, std::panic::Location::caller(),
            );
            return None;
        };
        bounds
'''+s[j:]
i=s.index('    // Partly over a taken buffer',s.index('let Some(bounds)'));j=s.index('    let shadow = Arc::new(window_mirror',i)
s=s[:i]+s[j:]
x('fn clip_window_to_gap_keeps_the_ask_covered_or_refuses_it() {','''fn clip_window_to_gap_keeps_the_ask_covered_or_refuses_it() {
        // A 4 MiB cached window subsequently acquired a GPU-owned third quarter.
        let at = 0x1000_0000;
        for end in [at + (4 << 20), at + (2 << 20) + 36] {
            assert_eq!(clip_window_to_gap(at, 4 << 20, at + (2 << 20) - 36,
                end, at, at + (2 << 20)), None);
        }''')
save()
load('regions')
i=s.index('            "memory the GPU owns:',s.index('fn window_over_taken'));j=s.index('\n        );',i)
s=s[:i]+'''            "window refused: a CPU mirror would expose stale bytes of a GPU-owned buffer"'''+s[j:]
save()
load('pipeline/make')
x('let _track=resident::Creation::begin(self);','''let speculative = self.asked.load(Ordering::Relaxed) == u64::MAX;
        let _track=resident::Creation::begin(self);''')
x('let Some(made) = warmed else','let Some(mut made) = warmed else')
x('        let compute = made.is_some()', '''        // Never cache a transient speculative failure as the final draw result.
        // release_if_unasked serializes the decision with promotion. If a draw
        // won the race, finish its one retry here and wake it even on failure.
        if speculative && made.is_none() {
            if self.release_if_unasked() {
                notify_done();
                return;
            }
            forget_described();
            made = host();
        }
        let compute = made.is_some()''')
x('fn listed() {','''static LISTING: AtomicBool = AtomicBool::new(false);
struct ReadingList;
impl Drop for ReadingList {
    fn drop(&mut self) {
        LISTED_QUEUED.store(true, Ordering::Release);
        LISTING.store(false, Ordering::Release);
    }
}
fn listed() {
    LISTING.store(true, Ordering::Release);''')
x('name("larp-pipelines-listed".into()).spawn(|| {','name("larp-pipelines-listed".into()).spawn(|| {\n        let _reading = ReadingList;')
x('            LISTED_QUEUED.store(true, Ordering::Release);\n            return;', '            return;')
x('        LISTED_QUEUED.store(true, Ordering::Relaxed);\n    });','    });')
x('        LISTED_QUEUED.store(true, Ordering::Relaxed);\n    }\n    progress();','        drop(ReadingList);\n    }\n    progress();')
x('LISTED_QUEUED.store(true, Ordering::Relaxed);','LISTED_QUEUED.store(true, Ordering::Release);')
x('while WAITING.load(Ordering::Relaxed) > 0 {','while LISTING.load(Ordering::Acquire) || WAITING.load(Ordering::Acquire) > 0 {')
x('            let waiting = WAITING.load(Ordering::Relaxed);\n            let made = FINISHED','            let listed = LISTED_QUEUED.load(Ordering::Acquire);\n            let waiting = WAITING.load(Ordering::Acquire);\n            let made = FINISHED')
x('if waiting == 0 {\n                let since','if listed && waiting == 0 {\n                let since')
x('hold && LISTED_QUEUED.load(Ordering::Relaxed) && since.elapsed() >= HOLD_EMPTY','hold && since.elapsed() >= HOLD_EMPTY && WAITING.load(Ordering::Acquire) == 0')
x('let mut running = false;\n        let (steady','let mut started = 0;\n        let (steady')
x('for i in 0..while_held {','''for _ in 0..while_held {
            let i = started;
            WORKERS.fetch_add(1, Ordering::Relaxed);''')
x('tracing::warn!(error = %e, "host pipeline workers: one not started");','WORKERS.fetch_sub(1, Ordering::Relaxed);\n                tracing::warn!(error = %e, "host pipeline workers: one not started");')
x('WORKERS.fetch_add(1, Ordering::Relaxed);\n                running = true;', 'started += 1;')
x('        running\n    })','        started > 0\n    })')
x('                    super::blobs::waits_for_room();','                    // Blob persistence must never block a worker delivering a draw.')
save()
load('pipeline/created')
x('        for _ in 0..threads {\n            s.spawn(|| loop {','        let hash = || loop {')
x('            });\n        }\n    });\n    for (chunk, slot)', '''        };
        for _ in 1..threads {
            if std::thread::Builder::new().spawn_scoped(s, hash).is_err() { break; }
        }
        hash();
    });
    for (chunk, slot)''')
save()
load('pipeline/make/resident')
x('            .base\n            .or_else','            .base\n            .or(c.quad)\n            .or_else')
x('drawn.contains(&key) ||','drawn.contains(&key) || quads.contains(&key) ||')
save()
load('pipeline/blobs')
x('        create(None)?\n    };\n    super::make::created_cost(name,false,created.elapsed(),true);','''        create(None)
    };
    super::make::created_cost(name,false,created.elapsed(),pso.is_ok());
    if let Err(e) = &pso {
        tracing::warn!(name, hr=e.code().0, "uncached pipeline creation failed");
    }
    let pso = pso?;''')
save()
load('frame')
x('let interval = Duration::from_micros(us);','let interval = resolved_interval(us as u32, pacing_rate());')
x('let interval=if rate==0 {effective_interval_us(length)}else{resolved_interval(length,rate)};', '''let effective = effective_interval_us(length);
    let interval = if rate == 0 { effective } else { effective.max(resolved_interval(length, rate)) };''')
save()
load('rt')
x('    for (k, range, indexed) in writes {','''    let mut written = std::collections::HashSet::with_capacity(writes.len());
    for (k, range, indexed) in writes {
        if !written.insert(range.at) {
            // SAFETY: the list is recording, both passes write the same UAV pool.
            unsafe { l.list.ResourceBarrier(&[uav_barrier()]) };
            crate::timeline::event("rt_repeat", 0, [range.at as u64, 0, 0, 0, 0, 0]);
            written.clear();
            written.insert(range.at);
        }''')
save()
