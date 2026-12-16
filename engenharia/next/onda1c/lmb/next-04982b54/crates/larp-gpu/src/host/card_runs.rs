//! Work over one shadow at a time. CARD_COMPARE_WIDE and CARD_FETCH
//! depend on the absolute piece number, skew and buffer size. Neither uses
//! the byte bounds of a declaration. Keep those bounds for the CPU merge.

use crate::shadow::CardSpan;

/// Set SANT_CARD_RUNS=0 at launch for the original one-pass-per-range plan.
pub(super) fn enabled() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("SANT_CARD_RUNS").is_none_or(|v| v != "0"))
}

/// The union must be a single dispatch with no extra pieces. The caller
/// supplies spans of one shadow in ascending address order.
fn joined(head: CardSpan, groups: u32, next: CardSpan) -> Option<u32> {
    if head.skew != next.skew || groups == 0 || next.pieces == 0 {
        return None;
    }
    let end = head.first.checked_add(groups)?;
    if next.first < head.first || next.first > end {
        return None;
    }
    let count = end.max(next.first.checked_add(next.pieces)?) - head.first;
    (count <= 65_535).then_some(count)
}

/// The shader dispatch and the CPU's index into its results are separate.
/// A covered range has zero groups and still consumes its own exact span.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) struct Pass {
    pub(super) at: u32,
    pub(super) groups: u32,
}

impl Pass {
    /// Share the dword and fetch ticket of each common piece. With hash
    /// updates the first comparison sees the old hash, subsequent ones
    /// may see the new one. Landing already uses the OR for each piece.
    /// Without updates every comparison returns the same flag.
    pub(super) fn absorb(&mut self, head: CardSpan, next: CardSpan, other: &mut Self) -> bool {
        let Some(groups) = joined(head, self.groups, next) else {
            return false;
        };
        // The new results must lie within the original reservation.
        if other.groups != next.pieces
            || self.at.checked_add(self.groups).is_none_or(|end| end > other.at)
            || other.at.checked_add(other.groups).is_none()
        {
            return false;
        }
        other.at = self.at + (next.first - head.first);
        other.groups = 0;
        self.groups = groups;
        true
    }
}

/// Recompute the hashes only once for pieces touched by several uploads.
pub(super) fn hashes(
    group: bool,
    mut spans: impl Iterator<Item = CardSpan>,
    mut dispatch: impl FnMut(u32, u32, u32),
) -> (u64, u64) {
    let Some(mut head) = spans.next() else { return (0, 0) };
    let mut groups = head.pieces;
    let (mut passes, mut pieces) = (0, 0);
    for span in spans {
        if group && let Some(count) = joined(head, groups, span) {
            groups = count;
        } else {
            dispatch(head.first, head.skew, groups);
            passes += 1;
            pieces += u64::from(groups);
            head = span;
            groups = span.pieces;
        }
    }
    dispatch(head.first, head.skew, groups);
    (passes + 1, pieces + u64::from(groups))
}

/// One readback buffer per call. Fold only consecutive copies from the
/// same source that touch on both sides. The CPU keeps the original
/// pieces, including their offsets, guards and per-range accounting.
pub(super) fn readbacks<T>(
    group: bool,
    pieces: &[(T, usize, usize, u64)],
    same: impl Fn(&T, &T) -> bool,
    mut copy: impl FnMut(&T, u64, u64, u64),
) {
    for run in pieces.chunk_by(|a, b| group && a.2 == b.1 && a.3.checked_add((a.2 - a.1) as u64) == Some(b.3) && same(&a.0, &b.0))
    {
        let (source, lo, _, at) = &run[0];
        let hi = run[run.len() - 1].2;
        copy(source, *lo as u64, *at, (hi - *lo) as u64);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;

    fn span(first: u32, pieces: u32) -> CardSpan {
        CardSpan {
            first,
            pieces,
            skew: 0,
            from: 0,
            to: 1,
        }
    }

    #[test]
    fn only_touching_or_overlapping_pieces_fit_one_dispatch() {
        let first = span(3, 2);
        assert_eq!(joined(first, 2, span(3, 1)), Some(2));
        assert_eq!(joined(first, 2, span(4, 3)), Some(4));
        assert_eq!(joined(first, 2, span(5, 1)), Some(3));
        assert_eq!(joined(first, 2, span(6, 1)), None);
        assert_eq!(joined(first, 2, span(2, 1)), None);
        assert_eq!(joined(first, 2, CardSpan { skew: 1, ..first }), None);
        assert_eq!(joined(first, 2, span(4, 0)), None);
        assert_eq!(joined(first, 0, first), None);
        assert_eq!(joined(first, 2, span(5, 65_533)), Some(65_535));
        assert_eq!(joined(first, 2, span(5, 65_534)), None);
        assert_eq!(joined(first, 2, span(4, u32::MAX)), None);
        assert_eq!(joined(span(u32::MAX, 1), 1, first), None);
    }

    #[test]
    fn no_absorption_without_a_separate_valid_reservation() {
        let first = Pass { at: 10, groups: 2 };
        for second in [
            Pass { at: 12, groups: 0 },
            Pass { at: 11, groups: 2 },
            Pass { at: u32::MAX, groups: 2 },
        ] {
            let (mut a, mut b) = (first, second);
            assert!(!a.absorb(span(1, 2), span(2, 2), &mut b));
            assert_eq!((a, b), (first, second));
        }
    }

    // Mirror the per-shadow loop including unchanged result capacity.
    fn plan(spans: &[CardSpan], capacity: u32) -> Vec<Pass> {
        let mut at = 7;
        let mut out: Vec<Pass> = Vec::new();
        let mut head: Option<usize> = None;
        for (i, &s) in spans.iter().enumerate() {
            let compared = at + s.pieces <= capacity;
            let mut p = Pass {
                at,
                groups: if compared { s.pieces } else { 0 },
            };
            if compared {
                if !head.is_some_and(|j| out[j].absorb(spans[j], s, &mut p)) {
                    head = Some(i);
                }
                at += s.pieces;
            } else {
                head = None;
            }
            out.push(p);
        }
        out
    }

    #[test]
    fn fragmented_page_has_one_hash_compare_and_fetch_group() {
        let spans: Vec<_> = (0..1024)
            .map(|i| CardSpan {
                from: i * 64,
                to: i * 64 + 16,
                ..span(0, 1)
            })
            .collect();
        assert_eq!(
            hashes(true, spans.iter().copied(), |a, b, c| assert_eq!((a, b, c), (0, 0, 1))),
            (1, 1)
        );
        let passes = plan(&spans, 1031);
        assert_eq!(passes.iter().map(|p| p.groups).sum::<u32>(), 1);
        assert!(passes.iter().all(|p| p.at == 7));
        // A range with no result room must take the original fallback.
        assert_eq!(plan(&spans, 1030)[1023], Pass { at: 1030, groups: 0 });
        assert_eq!(hashes(true, std::iter::empty(), |_, _, _| unreachable!()), (0, 0));
    }

    #[test]
    fn grouped_hashes_flags_tickets_and_cpu_intervals_match_serial() {
        // Distinct byte intervals including holes inside one piece, multi-piece
        // declarations, a skewed buffer start and missing result capacity.
        for seed in 0..256u32 {
            let skew = (seed * 337) % 65536;
            let mut end = 0;
            let mut spans = Vec::new();
            for i in 0..48 {
                let from = end + 1 + (seed * 139 + i * 557) % 4096 + if i % 9 == 0 { 131072 } else { 0 };
                end = from + 1 + (seed * 471 + i * 6271) % 100003;
                let first = (from + skew) >> 16;
                let pieces = ((end - 1 + skew) >> 16) + 1 - first;
                spans.push(CardSpan {
                    first,
                    skew,
                    pieces,
                    from,
                    to: end,
                });
            }
            let mut hashed = Vec::new();
            let (_, count) = hashes(true, spans.iter().copied(), |first, offset, groups| {
                assert_eq!(offset, skew);
                hashed.extend(first..first + groups);
            });
            let unique: BTreeSet<_> = spans.iter().flat_map(|s| s.first..s.first + s.pieces).collect();
            assert_eq!(count as usize, unique.len());
            assert_eq!(hashed, unique.into_iter().collect::<Vec<_>>());

            let capacity = if seed % 2 == 0 { 256 } else { 7 + seed % 90 };
            let passes = plan(&spans, capacity);
            let mut results = vec![None; capacity as usize];
            let mut tickets = BTreeSet::new();
            let changed = |piece: u32| (piece * 13 + seed) % 5 < 3;
            for (s, p) in spans.iter().zip(&passes) {
                for j in 0..p.groups {
                    let piece = s.first + j;
                    assert!(results[(p.at + j) as usize].replace(piece).is_none());
                    if changed(piece) {
                        assert!(tickets.insert(piece));
                    }
                }
            }
            let mut at = 7;
            let mut old_flags = BTreeSet::new();
            let mut new_flags = BTreeSet::new();
            let mut stored = BTreeSet::new();
            for (s, p) in spans.iter().zip(&passes) {
                let compared = at + s.pieces <= capacity;
                for j in 0..s.pieces {
                    let piece = s.first + j;
                    // Original flown compare stores the new hash after flagging.
                    if !compared || (changed(piece) && stored.insert(piece)) {
                        old_flags.insert(piece);
                    }
                    if compared {
                        assert_eq!(results[(p.at + j) as usize], Some(piece));
                        // Without hash updates every compare sees the same flag.
                        assert_eq!(tickets.contains(&piece), changed(piece));
                    } else {
                        assert_eq!(*p, Pass { at, groups: 0 });
                    }
                    if !compared || tickets.contains(&piece) {
                        new_flags.insert(piece);
                    }
                }
                if compared {
                    at += s.pieces;
                }
            }
            let intervals = |flags: &BTreeSet<u32>| {
                let mut bytes = Vec::new();
                for s in &spans {
                    for piece in s.first..s.first + s.pieces {
                        if flags.contains(&piece) {
                            let lo = (piece << 16).saturating_sub(skew).max(s.from);
                            let hi = (((piece + 1) << 16) - skew).min(s.to);
                            bytes.push((lo, hi));
                        }
                    }
                }
                bytes
            };
            assert_eq!(intervals(&old_flags), intervals(&new_flags));
        }
    }

    #[test]
    fn disabled_keeps_separate_commands_and_readback_uses_arc_identity() {
        use std::sync::Arc;
        let same = Arc::new(5);
        let other = Arc::new(5);
        let pieces = [(same.clone(), 0, 15, 0), (same, 15, 23, 15), (other, 23, 27, 23)];
        for (group, expected) in [(false, vec![15, 8, 4]), (true, vec![23, 4])] {
            let mut lengths = Vec::new();
            readbacks(group, &pieces, Arc::ptr_eq, |_, _, _, len| lengths.push(len));
            assert_eq!(lengths, expected);
        }
        let spans = [span(0, 2), span(1, 3), span(4, 1)];
        assert_eq!(hashes(false, spans.into_iter(), |_, _, _| {}), (3, 6));
        assert_eq!(hashes(true, spans.into_iter(), |_, _, _| {}), (1, 5));
    }

    #[test]
    fn readback_requires_identity_and_contiguity_on_both_sides() {
        let rows = [(0, 0, 8, 0), (0, 8, 12, 8), (1, 12, 15, 12), (1, 16, 20, 15), (1, 20, 24, 22)];
        let mut commands = Vec::new();
        readbacks(true, &rows, PartialEq::eq, |&id, lo, at, n| commands.push((id, lo, at, n)));
        assert_eq!(commands, [(0, 0, 0, 12), (1, 12, 12, 3), (1, 16, 15, 4), (1, 20, 22, 4)]);
        let mut expected = vec![None; 26];
        let mut got = expected.clone();
        for &(id, lo, hi, at) in &rows {
            for i in lo..hi {
                expected[at as usize + i - lo] = Some((id, i));
            }
        }
        for (id, lo, at, n) in commands {
            for i in 0..n {
                got[(at + i) as usize] = Some((id, (lo + i) as usize));
            }
        }
        assert_eq!(got, expected);
    }
}
