//! Slow, optional system queries; called only while the F9 worker builds a panel.
pub(super) struct Memory {
    pub used: u64,
    pub total: u64,
    pub commit: Option<(u64, u64)>,
}

#[cfg(windows)]
pub(super) fn memory() -> Option<Memory> {
    #[repr(C)]
    struct MemoryStatus {
        length: u32,
        load: u32,
        total_phys: u64,
        avail_phys: u64,
        total_page: u64,
        avail_page: u64,
        total_virtual: u64,
        avail_virtual: u64,
        avail_extended: u64,
    }
    #[repr(C)]
    struct PerformanceInfo {
        cb: u32,
        commit_total: usize,
        commit_limit: usize,
        commit_peak: usize,
        physical_total: usize,
        physical_available: usize,
        system_cache: usize,
        kernel_total: usize,
        kernel_paged: usize,
        kernel_nonpaged: usize,
        page_size: usize,
        handle_count: u32,
        process_count: u32,
        thread_count: u32,
    }
    #[link(name = "psapi")]
    unsafe extern "system" {
        fn GetPerformanceInfo(info: *mut PerformanceInfo, size: u32) -> i32;
    }
    #[link(name = "kernel32")]
    unsafe extern "system" {
        fn GlobalMemoryStatusEx(status: *mut MemoryStatus) -> i32;
    }
    let mut s = MemoryStatus {
        length: std::mem::size_of::<MemoryStatus>() as u32,
        load: 0,
        total_phys: 0,
        avail_phys: 0,
        total_page: 0,
        avail_page: 0,
        total_virtual: 0,
        avail_virtual: 0,
        avail_extended: 0,
    };
    // SAFETY: the structure has the Windows MEMORYSTATUSEX layout and size.
    if unsafe { GlobalMemoryStatusEx(&mut s) } == 0 {
        return None;
    }
    // SAFETY: all-zero integers are valid and cb describes the complete structure.
    let mut perf: PerformanceInfo = unsafe { std::mem::zeroed() };
    perf.cb = std::mem::size_of::<PerformanceInfo>() as u32;
    let ok = unsafe { GetPerformanceInfo(&mut perf, perf.cb) } != 0;
    let commit = ok.then(|| {
        (
            (perf.commit_total as u64).saturating_mul(perf.page_size as u64),
            (perf.commit_limit as u64).saturating_mul(perf.page_size as u64),
        )
    });
    Some(Memory {
        used: s.total_phys.saturating_sub(s.avail_phys),
        total: s.total_phys,
        commit,
    })
}
#[cfg(not(windows))]
pub(super) fn memory() -> Option<Memory> {
    None
}
