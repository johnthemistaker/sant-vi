from changes_base import *
f=g/'host.rs'
s=f.read_text()
s=s.replace('mod copy_stream;', 'mod copy_stream;\nmod submit_probe;')
for i,v in enumerate(['let trace_start=crate::timeline::now();','let trace_locked=crate::timeline::now();','let step1 = crate::timeline::now();','let step2 = crate::timeline::now();','let step3 = crate::timeline::now();','let step4 = crate::timeline::now();','let phase=crate::timeline::span("submit_ask",queue as u64,runs.len() as u64);','SUBMIT_SPANS.set(spans);','crate::vmcalls::set(crate::vmcalls::Phase::Refresh);','batch.flush();','let phase=crate::timeline::span("submit_uploads",queue as u64,runs.len() as u64);','let phase=crate::timeline::span("submit_card_before",queue as u64,runs.len() as u64);','let phase=crate::timeline::span("submit_send",queue as u64,runs.len() as u64);']):
 assert s.count(v)==1,v
 s=s.replace(v,v+'\n'+('            ' if i==7 else '        ')+('let mut probe = submit_probe::Probe::begin();' if not i else f'probe.mark({i-1});'))
for v in ['            cut_executed.fire();\n            drop(phase);','        self.behind_copies(crate::queues::GRAPHICS);\n        drop(phase);']:
 assert s.count(v)==1
 s=s.replace(v,v+'\n'+(' '* (len(v)-len(v.lstrip())))+'probe.report(this_submission, queue, runs.len(), late);')
assert 'mod submit_probe;' in s
f.write_text(s)
amend('cardzones.rs',('                    _=>continue,\n                };\n                crate::timeline::emit_for("gpu_zone"', '''                    label if pass_probe_enabled() => match pass_code(label) {
                        Some(code)=>code,
                        None=>continue,
                    },
                    _=>continue,
                };
                crate::timeline::emit_for("gpu_zone"'''))
