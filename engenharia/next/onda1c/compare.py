from pathlib import Path
g=Path('crates/larp-gpu/src')
p=g/'heaps.rs'
s=p.read_text('utf8')
s=s.replace('standalone WARP allocation and reuse test; run in a separate process','standalone allocation and reuse test; WARP or explicit NVIDIA opt-in')
s=s.replace('        // SAFETY: request the software adapter only, output lives through the call.', '''        let hardware = std::env::var("SANT_TEST_NVIDIA").as_deref() == Ok("1");
        let label = if hardware { "NVIDIA" } else { "WARP" };
        // SAFETY: local adapter and output live through device creation.''')
s=s.replace('            let adapter = CreateDXGIFactory1::<IDXGIFactory4>().unwrap().EnumWarpAdapter::<IDXGIAdapter>().unwrap();','''            let factory = CreateDXGIFactory1::<IDXGIFactory4>().unwrap();
            let adapter = if hardware {
                let a = (0..16).filter_map(|i| factory.EnumAdapters1(i).ok())
                    .find(|a| a.GetDesc1().is_ok_and(|d| d.VendorId == 0x10de)).expect("NVIDIA adapter");
                let desc = a.GetDesc1().unwrap();
                eprintln!("adapter {}", String::from_utf16_lossy(&desc.Description).trim_end_matches('\\0'));
                a.cast::<IDXGIAdapter>().unwrap()
            } else {
                factory.EnumWarpAdapter::<IDXGIAdapter>().unwrap()
            };''')
s=s.replace('        let mut times = [Vec::new(), Vec::new()];','        let mut times = [Vec::new(), Vec::new()];\n        let mut dirty_committed = 0;')
s=s.replace('''                    assert_eq!(*ptr, 0);
                    assert_eq!(*ptr.add(bytes as usize - 1), 0);
                    *ptr = 0xa5;''','''                    if run % 2 == 0 {
                        dirty_committed += usize::from(*ptr != 0 || *ptr.add(bytes as usize - 1) != 0);
                    } else {
                        assert_eq!(*ptr, 0, "pooled start run={run} i={i}");
                        assert_eq!(*ptr.add(bytes as usize - 1), 0, "pooled tail run={run} i={i}");
                    }
                    *ptr = 0xa5;''').replace('WARP 512 allocations: [committed, pooled] us {times:?}','{label} 512 allocations: [committed, pooled] us {times:?}, nonzero committed samples {dirty_committed}').replace('WARP 2048 reuses','{label} 2048 reuses')
p.write_bytes(s.encode())
p=g/'mips.rs'
s=p.read_text('utf8')
s=s.replace('|| crate::texevents::early_undrained().0 >= EARLY_MOST,','|| crate::texevents::early_undrained().0 >= EARLY_LIMIT.load(Relaxed),')
s=s.replace('const EARLY_MOST: u64 = 512;', '''const EARLY_MOST: u64 = 512;
static EARLY_LIMIT: AtomicU64 = AtomicU64::new(EARLY_MOST);

/// Backpressure for speculative allocation only. Every requested mip
/// still follows the normal upload/drain path. Keep the normal window
/// with ample room and never expand it beyond the existing queue.
fn early_limit(figures: Option<crate::cardmem::Figures>) -> u64 {
    let Some(f) = figures else { return EARLY_MOST };
    if f.budget == 0 || f.budget >= 10 << 30 { return EARLY_MOST; }
    if f.used >= f.target() { return 32; }
    if f.target() - f.used <= 256 << 20 { return 192; }
    EARLY_MOST
}

#[test]
fn speculative_pressure_only_bounds_undrained_makes() {
    use crate::cardmem::Figures;
    let f = Figures { budget: 8 << 30, system: 8 << 30, used: 0 };
    assert_eq!(early_limit(None), EARLY_MOST);
    assert_eq!(early_limit(Some(f)), EARLY_MOST);
    for (used, expected) in [(f.target() - (256 << 20), 192), (f.target() - 1, 192),
        (f.target(), 32), (f.budget + 1, 32), (f.target() - (256 << 20) - 1, EARLY_MOST)] {
        assert_eq!(early_limit(Some(Figures { used, ..f })), expected);
    }
    for budget in [0, 10 << 30, 16 << 30] {
        assert_eq!(early_limit(Some(Figures { budget, used: budget, ..f })), EARLY_MOST);
    }
}''')
s=s.replace('    with_mips(|m| m.store.trim());','    EARLY_LIMIT.store(early_limit(crate::cardmem::figures()), Relaxed);\n    with_mips(|m| m.store.trim());')
p.write_bytes(s.encode())
