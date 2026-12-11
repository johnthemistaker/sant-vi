//! Short descriptor lists use a private tail of their own list's current
//! scratch chunk. No pointer is used across a recording generation. The
//! chunk is still owned, held and retired by HostList, exactly as before.
use std::sync::OnceLock;

pub(crate) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        let active = std::env::var("LARP_TABLE_PAGES").as_deref() == Ok("1");
        if active {
            tracing::info!("Sant-VI: list-local descriptor pages");
        }
        active
    })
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
