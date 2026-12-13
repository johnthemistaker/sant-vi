fn copy_spans(places: impl ExactSizeIterator<Item = (usize, u64, u64)>) -> Vec<CopySpan> {
    type Start = (usize, u64, usize, u64);
    type Active = std::collections::BinaryHeap<(usize, u64)>;
    thread_local! {
        static SPARE: std::cell::RefCell<(Vec<Start>, Active)> = const {
            std::cell::RefCell::new((Vec::new(), Active::new()))
        };
    }
    let count = places.len();
    let reuse = (128..=2048).contains(&count);
    let (mut starts, mut active) = if reuse {
        let (mut starts, active) = SPARE.take();
        starts.reserve_exact(count);
        (starts, active)
    } else {
        (Vec::with_capacity(count), Active::new())
    };
    starts.extend(places.enumerate().filter_map(|(index, (buffer, at, len))| {
        (len != 0).then_some((buffer, at, index, at + len))
    }));
    starts.sort_unstable();
    let mut spans: Vec<CopySpan> = Vec::with_capacity(starts.len());
    for buffer in starts.chunk_by(|a, b| a.0 == b.0) {
        let mut rest = buffer;
        while let Some(&(_, from, copy, to)) = rest.first() {
            let mut count = 1;
            let mut reach = to;
            // Only ranges in the same overlapping group can replace one
            // another. Adjacent ranges still belong to disjoint groups.
            while let Some(&(_, next, _, end)) = rest.get(count) {
                if next >= reach {
                    break;
                }
                reach = reach.max(end);
                count += 1;
            }
            if count == 1 {
                spans.push(CopySpan { copy, from, to });
            } else {
                sweep_copy_group(&rest[..count], &mut spans, &mut active);
            }
            rest = &rest[count..];
        }
    }
    if reuse {
        starts.clear();
        debug_assert!(active.is_empty());
        SPARE.set((starts, active));
    }
    spans
}

fn sweep_copy_group(
    group: &[(usize, u64, usize, u64)],
    spans: &mut Vec<CopySpan>,
    active: &mut std::collections::BinaryHeap<(usize, u64)>,
) {
    let mut next = group.iter().peekable();
    let mut at = group[0].1;
    loop {
        while let Some(&&(_, from, index, end)) = next.peek() {
            if from > at {
                break;
            }
            active.push((index, end));
            next.next();
        }
        while active.peek().is_some_and(|&(_, end)| end <= at) {
            active.pop();
        }
        let chosen = active.peek().copied();
        let boundary = next.peek().map(|s| s.1);
        let Some((copy, end)) = chosen else {
            let Some(from) = boundary else { break };
            at = from;
            continue;
        };
        let to = boundary.map_or(end, |from| from.min(end));
        if let Some(last) = spans.last_mut()
            && last.copy == copy && last.to == at
        {
            last.to = to;
        } else {
            spans.push(CopySpan { copy, from: at, to });
        }
        at = to;
    }
}

