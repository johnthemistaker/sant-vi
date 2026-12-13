pub(crate) const SRV: u32 = 0;
pub(crate) const UAV: u32 = 1;
pub(crate) const CBV: u32 = 2;
pub(crate) const CLASS_SHIFT: u32 = 16;
pub(crate) const INDEX: u32 = 0xFFFF;
pub(crate) fn entries(described: Described, out: &mut Vec<u32>) -> Option<u32> {
    let (layout, persistent) = match described {
        Described::None => return None,
        Described::Transient(layout) => (layout, false),
        Described::Persistent(i) => (*persistent()?.layouts.get(i as usize)?, true),
    };
    if layout == 0 {
        return None;
    }
    let byte = |at: u64| -> usize {
        // SAFETY: a layout the title's fill or table object names, title
        // data that lives as long as the program or the object using it.
        usize::from(unsafe { ((layout + at) as *const u8).read() })
    };
    // SAFETY: as above, its slot count.
    let count = u32::from(unsafe { ((layout + 8) as *const u16).read_unaligned() });
    // The runs as the title's code that fills such a table reads them.
    let runs = if persistent {
        [byte(10) + byte(11), byte(12) + byte(13), byte(15)]
    } else {
        [byte(11), byte(13), byte(15)]
    };
    let len = runs.iter().sum::<usize>();
    if len == 0 {
        return Some(count);
    }
    // Reserve once and validate the whole layout before publishing the
    // new entries. This keeps per-entry pushes and bounds branches out of
    // the regular table-build path.
    let start = out.len();
    out.reserve(len);
    let mut spare = &mut out.spare_capacity_mut()[..len];
    let mut at = layout + 24;
    let mut highest = 0;
    for (class, n) in [SRV, UAV, CBV].into_iter().zip(runs) {
        let (run, rest) = spare.split_at_mut(n);
        spare = rest;
        for entry in run {
            // SAFETY: the layout's `len` words begin at +24.
            let word = unsafe { (at as *const u32).read_unaligned() };
            at += 4;
            let index = word >> 16 & 0x3FF;
            highest = highest.max(index);
            entry.write(index | class << CLASS_SHIFT);
        }
    }
    if highest < count {
        // SAFETY: all `len` entries in the reserved prefix were written.
        unsafe { out.set_len(start + len) };
    } else {
        append_valid_entries(layout, count, runs, out);
    }
    Some(count)
}

/// Compares the decoded table shape, ignoring ownership bits from the old fill.
#[inline]


/// The malformed layout path compacts the valid entries in the same order.
#[cold]
fn append_valid_entries(layout: u64, count: u32, runs: [usize; 3], out: &mut Vec<u32>) {
    let mut at = layout + 24;
    for (class, n) in [SRV, UAV, CBV].into_iter().zip(runs) {
        for _ in 0..n {
            // SAFETY: as above, the layout's words.
            let word = unsafe { (at as *const u32).read_unaligned() };
            at += 4;
            let k = word >> 16 & 0x3FF;
            if k >= count {
                static ONCE: std::sync::Once = std::sync::Once::new();
                ONCE.call_once(|| {
                    tracing::warn!(
                        layout = format_args!("{layout:#x}"),
                        k,
                        count,
                        "descriptor tables: a layout names an entry past the table's size; left out (said once)"
                    )
                });
                continue;
            }
            out.push(k | class << CLASS_SHIFT);
        }
    }
}

pub(crate) fn shape(entries: &[u32], before: &[u32]) -> bool {
    const SHAPE: u32 = INDEX | 3 << CLASS_SHIFT;
    debug_assert_eq!(entries.len(), before.len());
    let (left, left_tail) = entries.as_chunks::<8>();
    let (right, right_tail) = before.as_chunks::<8>();
    // Check blocks without a branch per word, while retaining an early
    // exit at the first different block and for the small scalar tail.
    left.iter().zip(right).all(|(a, b)| {
        let differences = a.iter().zip(b).fold(0, |acc, (a, b)| acc | (a ^ b));
        differences & SHAPE == 0
    }) && left_tail.iter().zip(right_tail).all(|(a, b)| (a ^ b) & SHAPE == 0)
}
