//! Short descriptor lists use a private tail of their own list's current
//! scratch chunk. No pointer is used across a recording generation. The
//! chunk is still owned, held and retired by HostList, exactly as before.
use std::sync::OnceLock;

#[derive(Clone, Copy, PartialEq, Eq)]
enum Mode {
    Direct,
    Paged,
    Staged,
}

fn mode() -> Mode {
    static MODE: OnceLock<Mode> = OnceLock::new();
    *MODE.get_or_init(|| {
        let mode = match std::env::var("LARP_TABLE_PAGES").as_deref() {
            Ok("1") => Mode::Paged,
            Ok("staged") => Mode::Staged,
            _ => return Mode::Direct,
        };
        tracing::info!(
            staged = mode == Mode::Staged,
            "Sant-VI: list-local descriptor pages"
        );
        mode
    })
}
pub(crate) fn enabled() -> bool {
    mode() != Mode::Direct
}
pub(super) fn staged() -> bool {
    mode() == Mode::Staged
}

/// A CPU mirror only for the exclusive bytes reserved for descriptor
/// tables. Never used for root constants, readbacks, or copies the GPU
/// writes. Each allocation has a stable address through prepare_close.
/// Retain at most 8 KiB while idle, use at most 64 KiB per active list.
#[derive(Default)]
pub(crate) struct Writes {
    slots: Vec<Write>,
    used: usize,
}
struct Write {
    data: Vec<u32>,
    destination: usize,
    bytes: usize,
}

impl Writes {
    // SAFETY: destination is a disjoint reserved subrange of this recording's
    // scratch, writable through flush. Each returned pointer is used during
    // recording only, never after close, reset, or list abandonment.
    pub(crate) unsafe fn reserve(&mut self, destination: usize, bytes: u64) -> usize {
        if self.used >= 64 || bytes > 1024 {
            return destination;
        }
        if self.used == self.slots.len() {
            self.slots.push(Write {
                data: vec![0; 256],
                destination,
                bytes: 0,
            });
        }
        let slot = &mut self.slots[self.used];
        self.used += 1;
        slot.destination = destination;
        slot.bytes = bytes as usize;
        slot.data.as_mut_ptr() as usize
    }

    // SAFETY: the caller owns a finished recording, before it can be sent.
    // A private page includes any padding and tail. No later allocation
    // (including GPU copies) can name that tail in this recording.
    pub(crate) unsafe fn flush(&mut self) {
        for s in &self.slots[..self.used] {
            unsafe {
                std::ptr::copy_nonoverlapping(
                    s.data.as_ptr().cast::<u8>(),
                    s.destination as *mut u8,
                    s.bytes,
                );
            }
        }
        self.reset();
    }
    pub(crate) fn reset(&mut self) {
        self.used = 0;
        self.slots.truncate(8);
    }
}

#[inline]
pub(crate) fn grant(len: u64, left: u64, paged: bool) -> u64 {
    debug_assert!(left >= len);
    if paged && len <= 128 {
        1024.min(left)
    } else {
        len
    }
}

#[derive(Default)]
pub(crate) struct Page {
    list: u64,
    heap: usize,
    chunk: usize,
    offset: u64,
    address: usize,
    remaining: u64,
}

#[inline]
fn bytes(words: usize) -> u64 {
    (words as u64 * 4).max(1).next_multiple_of(16)
}

impl Page {
    #[allow(clippy::too_many_arguments)]
    pub(crate) fn remember(
        &mut self,
        list: u64,
        heap: usize,
        chunk: usize,
        offset: u64,
        address: usize,
        words: usize,
        granted: u64,
    ) {
        let n = bytes(words);
        debug_assert!(n <= granted);
        *self = Self {
            list,
            heap,
            chunk,
            offset: offset + n,
            address: address + n as usize,
            remaining: granted - n,
        };
    }

    // The only caller uses HostList::id() while recording. A reset replaces
    // that id before returning any of the list's mappings to the spare pool.
    #[inline]
    pub(crate) fn take(
        &mut self,
        list: u64,
        heap: usize,
        words: usize,
    ) -> Option<(usize, u64, *mut u32)> {
        let n = bytes(words);
        if self.list != list || self.heap != heap || self.remaining < n {
            return None;
        }
        let out = (self.chunk, self.offset, self.address as *mut u32);
        self.offset += n;
        self.address += n as usize;
        self.remaining -= n;
        Some(out)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reset_switch_boundary_and_alignment() {
        let mut page = Page::default();
        assert_eq!(grant(32, 80, true), 80);
        assert_eq!(grant(256, 4096, true), 256);
        assert_eq!(grant(32, 4096, false), 32);
        page.remember(5, 1, 8, 64, 0x1000, 3, 80);
        assert!(page.take(6, 1, 1).is_none());
        assert!(page.take(5, 2, 1).is_none());
        assert!(page.take(5, 1, 17).is_none());
        assert_eq!(page.take(5, 1, 0), Some((8, 80, 0x1010 as *mut u32)));
        assert_eq!(page.take(5, 1, 9), Some((8, 96, 0x1020 as *mut u32)));
        assert!(page.take(5, 1, 1).is_none());
    }
}

#[test]
fn stage_tail_reset_and_capacity() {
    let mut w = Writes::default();
    let mut data = vec![11u32; 65 * 256];
    for i in 0..65 {
        let addr = unsafe { data.as_mut_ptr().add(i * 256) } as usize;
        let dst = unsafe { w.reserve(addr, 16) };
        assert_eq!(dst == addr, i == 64);
        unsafe {
            (dst as *mut u32).write(i as u32 + 1);
        }
    }
    assert_eq!(data[0], 11);
    unsafe {
        w.flush();
    }
    for i in 0..65 {
        assert_eq!(data[i * 256], i as u32 + 1);
        assert_eq!(data[i * 256 + 4], 11);
    }
    assert_eq!(w.slots.len(), 8);
    let dst = unsafe { w.reserve(data.as_mut_ptr() as usize, 16) };
    unsafe {
        (dst as *mut u32).write(555);
    }
    w.reset();
    unsafe {
        w.flush();
    }
    assert_eq!(data[0], 1);
}
