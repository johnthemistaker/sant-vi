from common import *
f=g/'residency.rs'
l=m/f
s=read(f)
s=s.replace('use windows::core::Interface;', '''use windows::core::Interface;
use std::time::{Duration, Instant};
use windows::Win32::Foundation::{ERROR_TIMEOUT, HANDLE, WAIT_FAILED};
use windows::Win32::Graphics::Dxgi::DXGI_ERROR_DEVICE_REMOVED;
use windows::Win32::System::Threading::{CreateEventW, WaitForSingleObject};

// Bounded waits and independent publication fences adapted from LMB #120.
'''+lines(l,217,220)+lines(l,226,230))
s=s.replace('struct Pending {','struct Pending {\n    device: usize,')
s=s.replace('    if paging.is_some() {','''    if paging.is_some() && !PAGING_BACKOFF.load(Ordering::Acquire)
        && !crate::cardmem::figures().is_some_and(|f| f.over_budget())
    {''')
s=s.replace('    p.pending.push(Pending {','    p.pending.push(Pending {\n        device: device.as_raw() as usize,')
s=s[:s.index('fn prune(')]+lines(l,348,393).replace('fn prune(p: &mut Paging, retired: &mut Vec<ID3D12Resource>) {','fn prune(p: &mut Paging, retired: &mut Vec<ID3D12Resource>) -> windows::core::Result<()> {').replace('        if completed >= p.pending[i].value {','''        if completed == u64::MAX {
            // Leave the entry visible to every other submitter.
            return Err(DXGI_ERROR_DEVICE_REMOVED.into());
        }
        if completed >= p.pending[i].value {''').replace('            if completed != u64::MAX {\n                p.free.push(PagingFence {\n                    device: done.device,\n                    fence: done.fence,\n                    value: done.value,\n                });\n            }','            p.free.push(PagingFence { fence: done.fence, value: done.value });').replace('Ordering::Release);\n}\n\n#[cfg(test)]','Ordering::Release);\n    Ok(())\n}\n\n#[cfg(test)]')+lines(l,394,452)
s=s[:s.rindex('    Ok(())')]+'''    Ok(())
}

'''+lines(l,267,284)+'\n'+read(f).split('/// Submit a host command list batch')[0][-0:0]+'''/// Submit only after the queue wait or its bounded fallback succeeded.
///
/// # Safety
/// The lists are closed, valid for this queue and kept alive through execution.
pub(crate) unsafe fn execute(queue: &ID3D12CommandQueue, lists: &[Option<ID3D12CommandList>]) {
    if let Err(error) = gate(queue) {
        crate::host::fail(format_args!("texture paging failed before GPU submission: {error}"));
    }
    // SAFETY: the caller meets ExecuteCommandLists' requirements.
    unsafe { queue.ExecuteCommandLists(lists) };
}

'''+lines(l,470,608)+'''
#[cfg(test)]
mod tests {
    use super::*;
    use std::cell::Cell;
    use std::os::windows::io::{AsRawHandle, BorrowedHandle};
    use windows::Win32::Foundation::{E_NOTIMPL, WAIT_TIMEOUT};
    use windows::Win32::System::Threading::SetEvent;

'''+lines(l,692,698)+lines(l,708,805)+'}\n'
s=s.replace('    prune(&mut p, &mut retired);','    prune(&mut p, &mut retired)?;',1).replace('        prune(&mut p, &mut retired);','        prune(&mut p, &mut retired).map_err(|_| None)?;')
s=s.replace('    let _note = crate::stall::doing(crate::stall::Doing::CardWait, value);\n','')
s=s.replace('unsafe impl Send for PublicationFence {}\n','')
save(f,s)

