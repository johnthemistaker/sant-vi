from pathlib import Path
g=Path('crates/larp-gpu/src')
def amend(name,*edits):
 f=g/name
 s=f.read_text()
 for old,new in edits:
  assert s.count(old)==1,(old,s.count(old))
  s=s.replace(old,new)
 f.write_text(s)
amend('pipeline/make.rs',('                feedback::observe(p,0,0,0);','                feedback::first_use(p, frame, true, made.is_some());\n                feedback::observe(p,0,0,0);'),('    {\n        if !p.computes() {\n            super::created::note_drawn','    {\n        feedback::first_use(p, frame, false, false);\n        if !p.computes() {\n            super::created::note_drawn'))
amend('pipeline/make/feedback.rs',('fn record(rows:', '''/// Only the thread winning the first-demand CAS reports its observation.
/// A publication racing that observer is a miss at the initial probe.
pub(super) fn first_use(p: &Pending, frame: u64, published: bool, ready: bool) {
    static LOG: OnceLock<bool> = OnceLock::new();
    if *LOG.get_or_init(|| std::env::var_os("LARP_S31_FIRST_USE").is_some_and(|v| v=="1")) {
        let base = p.base.as_deref().unwrap_or(p);
        tracing::info!(key=%p.key, base=%base.key, quad=p.base.is_some(), frame, published, ready, "S31 first demand");
    }
}

fn record(rows:'''))
