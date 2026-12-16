from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read('host.rs')
a=section(s,'    fn update(gathered: Gathered) {','    /// Before a step that writes title memory:')
b=a.replace('    fn update(gathered: Gathered) {','''    fn update(gathered: Gathered) {
        let started = std::time::Instant::now();
        Self::refresh(gathered);
        PREPARING[0].fetch_add(started.elapsed().as_micros() as u64, Ordering::Relaxed);
    }

    // A wide batch accounts for its own wall time once on the submitting
    // thread. Workers never add time that a concurrent sample could reset.
    fn refresh(gathered: Gathered) {''')
b=b.replace('            let started = std::time::Instant::now();','            #[cfg(feature = "diagnostics")]\n            let started = std::time::Instant::now();').replace('            let us = started.elapsed().as_micros() as u64;','            #[cfg(feature = "diagnostics")]\n            let us = started.elapsed().as_micros() as u64;').replace('            PREPARING[0].fetch_add(us, Ordering::Relaxed);\n','')
replace(a,b)
a=section(s,'            let before = PREPARING[0].load(Ordering::Relaxed);','        } else {\n            for gathered in self.refreshes.drain(..)')
b=a[a.index('            #[cfg'):a.index('            let summed')].replace('Self::update','Self::refresh')
b+='''            PREPARING[0].fetch_add(started.elapsed().as_micros() as u64, Ordering::Relaxed);
'''
replace(a,b)
save()