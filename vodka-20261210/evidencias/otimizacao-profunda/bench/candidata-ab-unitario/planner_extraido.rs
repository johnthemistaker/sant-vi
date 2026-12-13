fn copy_spans(places: impl ExactSizeIterator<Item = (usize, u64, u64)>) -> Vec<CopySpan> {
    let mut starts = Vec::with_capacity(places.len());
    starts.extend(places.enumerate().filter_map(|(index, (buffer, at, len))| {
        (len != 0).then_some((buffer, at, index, at + len))
    }));
    if let Some(first) = starts.first()
        && starts.iter().all(|s| s.0 == first.0)
    {
        // Heapfeed sends target one fed buffer. In that case sorting by
        // offset and unique upload index is the same total order.
        starts.sort_unstable_by_key(|s| (s.1, s.2));
    } else {
        starts.sort_unstable();
    }
    let mut spans: Vec<CopySpan> = Vec::with_capacity(starts.len());
    let mut active = std::collections::BinaryHeap::new();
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

