from pathlib import Path
g=Path('crates/larp-gpu/src')
p=g/'drivercache.rs'
s=p.read_text('utf8').replace('const PIECE: usize = 64 << 20;', '''// Follow LMB's compilation-aware trimming policy without changing
// mapped bytes, the disk cache or the application's working-set limit.
const PIECE: usize = 8 << 20;

fn yield_to_builds(mut active: impl FnMut() -> bool, mut pause: impl FnMut()) {
    while active() { pause(); }
}

fn wait_for_compilers() {
    // Only this idle maintenance worker sleeps. A queued but parked
    // pipeline does not count as a running compilation.
    yield_to_builds(|| crate::pipeline::host_counts()[2] != 0,
        || std::thread::sleep(Duration::from_millis(25)));
}''')
s=s.replace('        let t0 = Instant::now();','        if trim { wait_for_compilers(); }\n        let t0 = Instant::now();')
s=s.replace('    while at < end {\n        let n = PIECE.min(end - at);','''    while at < end {
        // Revalidate ownership AFTER sleeping: the driver may have unmapped it.
        wait_for_compilers();
        let n = PIECE.min(end - at);''')
assert s.count('wait_for_compilers();')==2
s=s.replace('    fn names_the_driver_cache() {','''    fn trimming_pauses_until_active_builds_finish() {
        let mut samples = [true, true, false, true].into_iter();
        let mut pauses = 0;
        yield_to_builds(|| samples.next().unwrap(), || pauses += 1);
        assert_eq!(pauses, 2);
        assert_eq!(samples.next(), Some(true));
        yield_to_builds(|| false, || panic!("idle trimmer must not wait"));
    }

    #[test]
    fn names_the_driver_cache() {''')
p.write_bytes(s.encode())
p=g/'pipeline/make.rs'
s=p.read_text('utf8')
assert s.count('        boost_maker(p);')==3
s=s.replace('        boost_maker(p);','        boost_maker(p, true);',1).replace('        boost_maker(p);','        boost_maker(p, false);')
a=s.index('/// Opt-in (`LARP_S02_BOOST_MAKER=1`, OFF by default): raises')
b=s.index('fn combine_boost_outcome',a)
s=s[:a]+'''/// An explicit setting keeps its original meaning. Auto only borrows
/// normal priority for a real blocking wait on a steady gameplay worker.
/// Unlike a starvation queue, this never requires dropping a draw.
fn parse_boost_maker(val: Option<&str>) -> Option<bool> {
    val.map(|v| matches!(v.trim().to_ascii_lowercase().as_str(), "1" | "on" | "true" | "yes"))
}

fn automatic_boost(blocking: bool, bulk: bool, worker: usize, cap: usize) -> bool {
    blocking && !bulk && worker < cap.min(2)
}

'''+s[b:]
a=s.index('/// Opt-in (`LARP_S02_BOOST_MAKER=1`, OFF by default).\nfn boost_maker')
b=s.index('        let handle = WORKER_HANDLES',a)
s=s[:a]+'''/// In automatic mode the worker keeps its affinity and power policy.
fn boost_maker(p: &Pending, blocking: bool) {
    static SETTING: OnceLock<Option<bool>> = OnceLock::new();
    let setting = *SETTING.get_or_init(|| parse_boost_maker(std::env::var("LARP_S02_BOOST_MAKER").ok().as_deref()));
    if setting == Some(false) || (setting.is_none() && (!blocking || bulk_building())) {
        return;
    }
    let raised = boost_maker_in(p, &PRIORITY_LOCKS, &WORKER_BOOSTED, |idx| {
        if setting.is_none() && !automatic_boost(blocking, bulk_building(), idx, in_world_worker_cap()) {
            return false;
        }
'''+s[b:]
s=s.replace('            let h = handle as windows_sys::Win32::Foundation::HANDLE;\n            let state = THREAD_POWER_THROTTLING_STATE {','''            let h = handle as windows_sys::Win32::Foundation::HANDLE;
            if setting.is_none() {
                return SetThreadPriority(h, THREAD_PRIORITY_NORMAL) != 0;
            }
            let state = THREAD_POWER_THROTTLING_STATE {''')
assert s.count('return SetThreadPriority(h, THREAD_PRIORITY_NORMAL)')==1
s=s.replace('fn s02_boost_maker_default_off_and_explicit_opt_in() {\n        for off in [None, Some(""),','''fn s02_boost_maker_auto_only_at_blocking_gameplay_waits() {
        assert_eq!(parse_boost_maker(None), None);
        assert!(automatic_boost(true, false, 0, 1));
        assert!(automatic_boost(true, false, 1, 8));
        assert!(!automatic_boost(true, false, 2, 8));
        assert!(!automatic_boost(true, false, 1, 1));
        assert!(!automatic_boost(true, true, 0, 4));
        assert!(!automatic_boost(false, false, 0, 4));
        for off in [Some(""),''')
s=s.replace('assert!(!parse_boost_maker(off),','assert_eq!(parse_boost_maker(off), Some(false),').replace('assert!(parse_boost_maker(on),','assert_eq!(parse_boost_maker(on), Some(true),')
assert 'default_off_and_explicit_opt_in()' not in s
p.write_bytes(s.encode())
p=Path('NOTICE')
s=p.read_text('utf8')
pos=s.index('A Vodka, por sua vez')
s=s[:pos]+'''A Onda 1C adapta mecanismos de limpeza de descritores de Whiskey 0.1.1
(frizzynero) via Rayunz/PIVO, v0.1.7, de gestão de memória de
thelucyyferr/whiskey v0.5.0, de reaproveitamento de cópias mapeadas de
Mandy v2.0.4 (clearfieldswimming.com/leonida/mandy) e de manutenção de
cache de larp-more-better v0.5.0. Implementação adaptada para Sant-VI.

'''+s[pos:]
p.write_bytes(s.encode())
