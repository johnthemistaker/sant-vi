from common import *
f=ld/'hooks.rs'
s=lines(m/f,75,136).replace('        know_watchdog_kills(0, &other);\n','')
s=s[:s.index('    let (trap, caller)')] + '''    let trap = crate::crash::diagnostic_bytes::<4>(base.wrapping_add(FIXUP_MISS_TRAP));
    let caller = crate::crash::diagnostic_bytes::<25>(base.wrapping_add(FIXUP_CALLER));
    fixup_site_from(base, trap.as_slice().first().map_or(&[][..], |t| &t[..]),
        caller.as_slice().first().map_or(&[][..], |c| &c[..]))
}

''' + s[s.index('fn fixup_site_from'):]
s=s.replace('    fixup_site_from(base, trap.as_slice().first().map_or(&[][..], |t| &t[..]),\n        caller.as_slice().first().map_or(&[][..], |c| &c[..]))','''    match (trap, caller) {
        (Some(trap), Some(caller)) => fixup_site_from(base, &trap, &caller),
        _ => FixupSite::Moved,
    }''')
save(f,read(f).rstrip()+'\n\n'+s.rstrip()+'\n}\n')
f=ld/'fixup_miss.rs'
s=read(m/f).replace('!crate::crash::default_on(std::env::var("LARP_FIXUP_MISS_REPORT").ok().as_deref())','std::env::var("LARP_FIXUP_MISS_REPORT").is_ok_and(|v| v.trim() == "0")')
s=s.replace('crate::crash::readable(at, 8).then(|| unsafe { (at as *const u64).read_unaligned() })','crate::crash::diagnostic_bytes(at).map(u64::from_le_bytes)').replace('crate::crash::readable(at, 1).then(|| unsafe { (at as *const u8).read() })','crate::crash::diagnostic_bytes(at).map(u8::from_le_bytes)')
s=s.replace('TRAP.store(trap, Relaxed)','TRAP.store(trap, std::sync::atomic::Ordering::Release)').replace('TRAP.load(Relaxed)','TRAP.load(std::sync::atomic::Ordering::Acquire)')
save(f,'//! Adapted from LMB v0.6.0. Only observe a verified fatal trap.\n'+s)
sub(ld/'lib.rs','mod crash;','mod crash;\nmod fixup_miss;\npub use fixup_miss::report_fixup_misses;')
sub(ld/'crash.rs','fn diagnostic_bytes<const N:', 'pub(crate) fn diagnostic_bytes<const N:')
sub(ld/'crash.rs','    if FATAL.contains(&fault.ExceptionCode) {','''    if FATAL.contains(&fault.ExceptionCode) {
        // SAFETY: the system supplied the context for this exception.
        crate::fixup_miss::report(fault, unsafe { &*(*info).ContextRecord });''')
sub(app/'run.rs','    let image = larp_loader::load(&prepared, &images)?;','''    let image = larp_loader::load(&prepared, &images)?;
    larp_loader::report_fixup_misses(image.base(), &prepared.original_hash);''')
sub(g.parent/'Cargo.toml','windows-sys = { workspace = true, features = [','windows-sys = { workspace = true, features = ["Wdk_Graphics_Direct3D", "Win32_Graphics_Gdi", ')
sub(g/'lib.rs','mod heaps;', 'mod heaps;\nmod hags;')
f=g/'hags.rs'
save(f,'//! Read-only WDDM query adapted from LMB v0.6.0 for the selected adapter.\n'+lines(m/f,1,5)+r'''
const HW_SCH_ENABLED: u32 = 1 << 1;

fn configured() -> Option<u32> {
    use windows_sys::Win32::System::Registry::{HKEY_LOCAL_MACHINE, RRF_RT_REG_DWORD, RegGetValueW};
    use windows_sys::core::w;
    let mut mode = 0u32;
    let mut bytes = size_of::<u32>() as u32;
    // SAFETY: read a single DWORD into an equally sized local.
    let result = unsafe {
        RegGetValueW(
            HKEY_LOCAL_MACHINE,
            w!("SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers"),
            w!("HwSchMode"),
            RRF_RT_REG_DWORD,
            std::ptr::null_mut(),
            (&raw mut mode).cast(),
            &mut bytes,
        )
    };
    (result == 0).then_some(mode)
}

fn state(running: Option<bool>, configured: Option<u32>) -> &'static str {
    match (running, configured) {
        (Some(true), _) => "on",
        (Some(false), Some(2)) => "off (requested on, restart may be pending)",
        (Some(false), _) => "off",
        (None, _) => "unknown",
    }
}

pub(crate) fn log(adapter: LUID) {
    let mode = configured();
    tracing::info!(hags = state(running_on(adapter), mode), hw_sch_mode = ?mode, "GPU scheduling (WDDM 2.7)");
}

'''+lines(m/f,60,82)+'''
#[test]
fn hags_never_infers_running_from_a_registry_preference() {
    assert_eq!(state(None, Some(2)), "unknown");
    assert_eq!(state(Some(true), Some(1)), "on");
    assert!(state(Some(false), Some(2)).contains("restart"));
    assert!(!enabled_in(1));
    assert!(enabled_in(2));
}
''')
f=g/'host.rs'
sub(f,'        let (device, selected, desc) = select_device(usage)?;','''        let (device, selected, desc) = select_device(usage)?;
        crate::hags::log(desc.AdapterLuid);
        tracing::info!(threshold_ms = hitch_threshold_us() / 1000,
            "frame hitch log: pso_wait_ms measures CPU time waiting for pipelines (LARP_HITCH_MS=0 disables)");''')
sub(f,'            text.push_str(&format!("; device removed: {e}"));\n            log_removal_context();','''            text.push_str(&format!("; device removed: {e}"));
            // Uploads and paging can see removal before submission. Never
            // wait for LINE here, including when fail already owns it.
            static COLLECTING: AtomicBool = AtomicBool::new(false);
            if dred_hw_on() && !has_dred_report(&text) && !COLLECTING.swap(true, Ordering::Relaxed) {
                let line = match LINE.try_lock() {
                    Ok(line) => Some(line),
                    Err(std::sync::TryLockError::Poisoned(e)) => Some(e.into_inner()),
                    Err(std::sync::TryLockError::WouldBlock) => None,
                };
                let runs: Vec<_> = line.as_deref().into_iter().flat_map(flights_of)
                    .flat_map(|f| f.order.iter().map(|&i| f.lists[i].host())).collect();
                text.push_str(&host.removal_data(&runs));
            }
            log_removal_context();''')
sub(f,'/// Ends the run on a host GPU failure:', '''fn has_dred_report(text: &str) -> bool {
    ["; page fault", "; no page fault", "; no page-fault data", "; breadcrumbs", "; no breadcrumbs",
        "; no device-removed data", "; DRED returned", DRED_OFF].iter().any(|s| text.contains(s))
}

#[test]
fn dred_is_only_added_to_errors_without_a_report() {
    assert!(!has_dred_report("copy failure; device removed: 0x887A0005"));
    for message in ["; no breadcrumbs (error)", "; page fault at GPU address", "; DRED returned no command lists", DRED_OFF] {
        assert!(has_dred_report(message));
    }
}

/// Ends the run on a host GPU failure:''')
f=g/'pipeline/host.rs'
sub(f,'            let translated = translation(shader, quad, fallback, lean)?;', '''            let translated = translation(shader, quad, fallback, lean)?;
            if shader.hash == "f0c91b4d2578f5bf" {
                tracing::info!(hash = %shader.hash, replacement = translated.replaced, fallback, lean, quad,
                    "planar material mask: pipeline candidate");
            }''')

