from pathlib import Path
v=Path(__file__).parent
gp='crates/larp-gpu/src'
n=v.parent/'src'/gp; c=v/'ref-clancy/crates/clancy-gpu/src'; u=v/'ref-vodka'/gp; h=v/'ref-shadder'/gp
def lines(p):return p.read_text(encoding='utf8').splitlines()
import re
for path in (n,c,h,u):
 print(path.parent.name,str(path).split('onda1')[-1])
 a=lines(path/'host.rs')
 for i,l in enumerate(a,1):
  if 9000<i<13800 and re.search(r'let (started =|prepared =|prep_us =)|self\.mips_send|fn submit\(|\.drain\(|\.flush\(|\.ExecuteCommandLists\(|SUBMISSION_US\[0\]',l):print(i,l.strip()[:108])
for file in ['ownedslab.rs','descriptor.rs','barriers.rs','mips.rs','shadow.rs','rt.rs','list/thin.rs']:
 print(file)
 for d in [n,c,h,u]:
  a=lines(d/file)
  print(len(a),' '.join(str(i)+l.strip().split('(')[0][:32] for i,l in enumerate(a,1) if re.search(r'fn (record\(|place\(|changed_runs|transition_runs|upload_ready|back_list\(|at_handle\(|object_asked\()',l)))
