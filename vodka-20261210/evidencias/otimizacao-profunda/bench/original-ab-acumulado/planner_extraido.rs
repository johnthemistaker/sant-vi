fn copy_spans(places: impl ExactSizeIterator<Item = (usize, u64, u64)>) -> Vec<CopySpan> {
    let mut starts = Vec::with_capacity(places.len());
    starts.extend(places.enumerate().filter_map(|(index, (buffer, at, len))| {
        (len != 0).then_some((buffer, at, index, at + len))
    }));
    starts.sort_unstable();
    let mut spans: Vec<CopySpan> = Vec::with_capacity(starts.len());
    let mut active = std::collections::BinaryHeap::new();
    for buffer in starts.chunk_by(|a, b| a.0 == b.0) {
        let mut next = buffer.iter().peekable();
        let mut at = buffer[0].1;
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
    spans
}

