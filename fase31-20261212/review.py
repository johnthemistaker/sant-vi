from changes_base import *
amend('pipeline/make/resident.rs',('feedback::supplement(plan, list, keys, containers)','feedback::supplement(plan, list, keys, containers, drawn, quads)'))
amend('pipeline/make/feedback/refill.rs',('''    containers: &HashMap<String, Vec<u8>>,
) -> Option<Plan>''','''    containers: &HashMap<String, Vec<u8>>,
    drawn: &std::collections::HashSet<String>,
    quads: &std::collections::HashSet<String>,
) -> Option<Plan>'''),('''    tracing::info!(
        room,
        added = room - left,''','''    // The cap limits promotion as well as extra work. Count identities,
    // not duplicate catalog records, and report the native overlap separately.
    let mut promoted = 0;
    let mut seen = std::collections::HashSet::new();
    for (key,row) in keys.iter().zip(list) {
        let Some(after)=out.get(key) else {continue};
        let before=plan.get(key).copied().unwrap_or_default();
        let add_base=before.base_rank().is_none() && after.base_rank().is_some();
        let add_quad=before.quad.is_none() && after.quad.is_some();
        if (!add_base && !add_quad) || !seen.insert(key) {continue;}
        let native=drawn.contains(key) || quads.contains(key)
            || (matches!(row.shaders.as_slice(), [("compute",_)]) && super::super::resident::all_compute());
        promoted+=usize::from(add_base && native) + usize::from(add_quad && quads.contains(key));
    }
    tracing::info!(
        room,
        charged = room - left,
        promoted,
        new_objects = room - left - promoted,'''))
amend('host/submit_probe.rs',('                issue,\n                "S31 submit us"','''                async_issue_us = if late {issue} else {0},
                sync_before_issue_us = if late {0} else {issue},
                "S31 submit us"'''))
amend('host.rs',('    let mut starts = Vec::with_capacity(places.len());','''    copy_spans_with(places,copy_stream::islands())
}

fn copy_spans_with(places: impl ExactSizeIterator<Item=(usize,u64,u64)>, enable_islands:bool) -> Vec<CopySpan> {
    let mut starts = Vec::with_capacity(places.len());'''),('let islands = starts.len() >= 32 && copy_stream::islands();','let islands = starts.len() >= 32 && enable_islands;'))
amend('host/copy_stream.rs',('        let mut got=[[None;512];4];','''        for enabled in [false,true] {
        let mut got=[[None;512];4];'''),('        for v in copy_spans(places.iter().copied()) {','        for v in super::copy_spans_with(places.iter().copied(),enabled) {'),('        assert_eq!(got,expected);\n    }\n}', '        assert_eq!(got,expected);\n        }\n    }\n}'))
