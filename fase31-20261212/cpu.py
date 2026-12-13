from changes_base import *
amend('watch.rs',('fn ask_ahead_ranges(ranges:', 'mod batch;\nfn ask_ahead_ranges(ranges:'),('        pieces.retain(|p| !known_view(p.0 * PAGE));','''        if pieces.len() >= 32 && batch::enabled() {
            batch::filter(&mut pieces);
        } else {
            pieces.retain(|p| !known_view(p.0 * PAGE));
        }'''),('    let g = guards_read();\n    g.is_covered(block, block + 1)','''    guarded_block(&guards_read(), block)
}

fn guarded_block(g: &Guards, block: usize) -> bool {
    g.is_covered(block, block + 1)'''))
amend('host.rs',('    let mut active = std::collections::BinaryHeap::new();\n    for buffer in starts.chunk_by','''    let islands = starts.len() >= 32 && copy_stream::islands();
    let mut active = std::collections::BinaryHeap::new();
    for buffer in starts.chunk_by'''),('            while let Some(&&(_, from, index, end)) = next.peek() {','''            // When no earlier range survives to this point, consume a
            // complete non-overlapping prefix, even in a mixed batch.
            if islands && active.is_empty() {
                let tail = &buffer[buffer.len()-next.len()..];
                let mut skip = 0;
                for (j, &(_,from,copy,to)) in tail.iter().enumerate() {
                    if tail.get(j+1).is_some_and(|v|v.1 < to) { break; }
                    spans.push(CopySpan {copy,from,to});
                    skip+=1;
                }
                if skip==tail.len() {break;}
                if skip!=0 {
                    next=tail[skip..].iter().peekable();
                    at=tail[skip].1;
                }
            }
            while let Some(&&(_, from, index, end)) = next.peek() {'''))
