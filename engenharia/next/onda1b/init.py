from pathlib import Path as P
for name in ['draw','rt','host','pager']:
 p=P('crates/larp-gpu/src')/(name+'.rs')
 p.write_bytes(p.read_text().encode('cp1252').decode('utf8').encode())
p=P('crates/larp-hle/src/modules/xmem.rs')
t=p.read_text()
i=t.index('/// The addresses XMem')
t=t[:i]+'''/// Uncommitted address space for a late 32-bit reservation. Only the
/// executable game path takes this, before loading mods or the GPU stack.
static LOW_RESERVE: Mutex<Option<usize>> = Mutex::new(None);

pub fn reserve_low4g_cushion() {
    let mut slot = LOW_RESERVE.lock().unwrap_or_else(|e| e.into_inner());
    if slot.is_some() {
        return;
    }
    let mut range = MEM_ADDRESS_REQUIREMENTS {
        LowestStartingAddress: std::ptr::null_mut(),
        HighestEndingAddress: u32::MAX as usize as *mut c_void,
        Alignment: 2 * MIB,
    };
    let mut param = MEM_EXTENDED_PARAMETER::default();
    param.Anonymous1._bitfield = MemExtendedParameterAddressRequirements as u64;
    param.Anonymous2.Pointer = (&raw mut range).cast();
    for mb in [512, 384, 256] {
        // SAFETY: the requirements live through the call. No pages are committed.
        let ptr = unsafe {
            VirtualAlloc2(GetCurrentProcess(), std::ptr::null(), mb * MIB, MEM_RESERVE, PAGE_NOACCESS, &mut param, 1)
        };
        if !ptr.is_null() {
            *slot = Some(ptr as usize);
            tracing::info!(mb, "xmem: reserved low address space for 32-bit allocations");
            return;
        }
    }
    tracing::warn!(error = %std::io::Error::last_os_error(), "xmem: no low address reserve");
}

fn release_low_reserve() -> bool {
    let mut slot = LOW_RESERVE.lock().unwrap_or_else(|e| e.into_inner());
    let Some(base) = *slot else { return false };
    // SAFETY: the sole owner releases the entire region allocated above.
    if unsafe { VirtualFree(base as *mut c_void, 0, MEM_RELEASE) } == 0 {
        return false;
    }
    *slot = None;
    true
}

fn allocate_with_retry(
    low: bool,
    mut allocate: impl FnMut() -> *mut c_void,
) -> *mut c_void {
    let at = allocate();
    if at.is_null() && low && release_low_reserve() {
        tracing::info!("xmem: retrying 32-bit allocation after releasing low address reserve");
        return allocate();
    }
    at
}

#[test]
fn low_reserve_is_virtual_only_and_released_once_on_low_failure() {
    use windows_sys::Win32::System::Memory::VirtualQuery;
    reserve_low4g_cushion();
    let base = LOW_RESERVE.lock().unwrap().expect("low address reserve");
    reserve_low4g_cushion();
    assert_eq!(*LOW_RESERVE.lock().unwrap(), Some(base));
    // SAFETY: plain output record, querying our own reservation.
    let mut info: MEMORY_BASIC_INFORMATION = unsafe { std::mem::zeroed() };
    let len = unsafe { VirtualQuery(base as *const c_void, &mut info, size_of::<MEMORY_BASIC_INFORMATION>()) };
    assert_ne!(len, 0);
    assert_eq!(info.State, MEM_RESERVE);
    assert!(info.RegionSize >= 256 * MIB && base + info.RegionSize <= 1usize << 32);
    let null = std::ptr::null_mut();
    assert_eq!(allocate_with_retry(false, || null), null);
    let ok = std::ptr::dangling_mut::<u8>().cast::<c_void>();
    assert_eq!(allocate_with_retry(true, || ok), ok);
    let mut tries = 0;
    assert_eq!(allocate_with_retry(true, || {
        tries += 1;
        if tries == 1 { null } else { ok }
    }), ok);
    assert_eq!(tries, 2);
    assert!(!release_low_reserve());
}

'''+t[i:]
a=t.index('    let at = unsafe {\n        VirtualAlloc2(')
e=t.index('    if base.is_null() {',a)
t=t[:a]+t[a:e].replace('let at = unsafe {','let at = allocate_with_retry(constrained && flags & ADDRESS_32BIT != 0, || unsafe {').replace('\n    };','\n    });')+t[e:]
p.write_bytes(t.encode())
p=P('apps/larp/src/main.rs')
t=p.read_text().replace('                mods::start_ultrawide(exe.parent());','                larp_hle::modules::xmem::reserve_low4g_cushion();\n                mods::start_ultrawide(exe.parent());')
p.write_bytes(t.encode())
p=P('apps/larp/src/run.rs')
t=p.read_text().replace('base: usize, _rr_active: bool) {','''base: usize, rr_active: bool) {
    // A static opt-out cannot restore a denoiser on a later fallback.
    // At minimum require a working DLSS hook and active RR at startup.
    if !rr_active {
        return;
    }''')
p.write_bytes(t.encode())
