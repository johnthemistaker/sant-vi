from changes_base import *
amend('heaps.rs',('use std::collections::BTreeMap;', 'mod fit;\nuse std::collections::BTreeMap;'),('    let one = crate::perf_flags::heap_grow_one();','''    let one = crate::perf_flags::heap_grow_one();
    let pack = kind == Kind::Card && fit::enabled();'''),('                let (&at, &n) = h.free.iter().find','''                if pack && h.free_bytes < len { return None; }
                let (&at, &n) = h.free.iter().find'''),('            h.free.remove(&at);\n            if n > len {','''            let (at,n) = if pack { fit::choose(&h.free, len, at, n) } else { (at,n) };
            h.free.remove(&at);
            if n > len {'''))
(g/'heaps').mkdir(exist_ok=True)
