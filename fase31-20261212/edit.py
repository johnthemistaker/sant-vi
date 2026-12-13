from pathlib import Path
p=Path('crates/larp-gpu/src/pipeline/make')
f=p/'feedback.rs'
s=f.read_text().replace('fn rank(plan: &mut Plan, prior: &Rows) {','fn rank(plan: &mut Plan, prior: &Rows) -> usize {').replace('    }\n}\npub(super) fn restore(plan: &mut Plan) {','''    }
    room
}

mod refill;
pub(super) use refill::supplement;

pub(super) fn restore(plan: &mut Plan) {''').replace('        rank(plan, &j.prior);','''        let room = rank(plan, &j.prior);
        if std::env::var_os("LARP_S31_REFILL").is_some_and(|s| s == "1") {
            let _ = refill::ROOM.set(room);
        }''')
f.write_text(s)
f=p/'resident.rs'
s=f.read_text().replace('fn parse(text:', 'pub(super) fn parse(text:').replace('    let learned_keys = feedback::has_families().then(||','''    let families = feedback::has_families();
    let mut available = Vec::new();
    let learned_keys = (families || feedback::supplement(None).is_some()).then(||''').replace('    let relatives = learned_keys.as_ref().map(|keys| feedback::relatives(list, keys, plan, drawn, quads));','''    let expanded = learned_keys.as_ref().and_then(|keys| {
        feedback::supplement(Some((plan, list, keys, containers)))
    });
    let plan = expanded.as_ref().unwrap_or(plan);
    let relatives = learned_keys.as_ref().filter(|_| families).map(|keys| feedback::relatives(list, keys, plan, drawn, quads));''').replace('    let mut available = Vec::new();\n','').replace('feedback::supplement(None).is_some()', 'feedback::refill_enabled()').replace('feedback::supplement(Some((plan, list, keys, containers)))','feedback::supplement(plan, list, keys, containers)')
f.write_text(s)
f=p/'feedback.rs'
f.write_text(f.read_text().replace('use refill::supplement;', 'use refill::{supplement,refill_enabled};'))
(p/'feedback').mkdir(exist_ok=True)
