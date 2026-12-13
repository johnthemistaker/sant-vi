from session import *
import subprocess as sp
from statistics import median
from collections import defaultdict
rev='ee54fe9'
root=ssd/'builds'/rev
out={'head':sp.check_output(['git','-C','src','rev-parse','HEAD']).decode().strip()}
check(out['head'].startswith(rev) and not sp.check_output(['git','-C','src','status','--porcelain']),'git')
out['sha256']=sha(root/'bin/vodka.exe')
check(out['sha256']==sha(lab/'bin'/rev/'vodka.exe')=='9577830a5ac017ab9a662acf9e0877a8141b9cdf1ef4bcb04411eda02480a6dd','build')
check(read(root/'files.json')=={p.relative_to(root).as_posix():sha(p)for p in tree(root) if p.name!='files.json'},'package')
out['files']=len(read(root/'files.json'))
needles=[b'RTROW ',b'inline_promotion_racing_release_has_a_producer',b'burst09',b'checks package files without opening the host',b'SANT_STOCK_READERS',b'SANT_READER_DIR',b'ADAPTER {}',b'synthetic_timeline',b'd3d_positions']
exe=(root/'bin/vodka.exe').read_bytes()
out['test_strings_absent']=[i.decode() for i in needles if i not in exe]
check(len(needles)==len(out['test_strings_absent']),'test strings')
out['test_dependencies']=[v for v in (lab/'bin'/rev/'vodka.d').read_text(encoding='utf8').replace(chr(92),'/').split() if v.endswith(('gpu_test.rs','/replay.rs','/tests.rs'))]
readers={}
text=(lab/'src/crates/larp-gpu/src/shader_replace.rs').read_text(encoding='utf8')
for a,b in re.findall(r'\(0x([a-f0-9]{16}), 0x([a-f0-9]{32})\)',text):
 p=root/'bin/shader-replace'/(a+'.compute.dxil')
 check(int.from_bytes(p.read_bytes()[4:20],'little')==int(b,16),a)
 check(sha(p)==sha(lab/'src/target/shader-replace'/p.name),a)
 readers[a]=[b,sha(p)]
check(len(readers)==6,'readers')
out['readers']=readers
rt=defaultdict(lambda:defaultdict(list))
for l in next((lab/'logs').glob('suite3-*.log')).read_text(encoding='utf8',errors='replace').splitlines():
 if l.startswith('RTROW '):
  _,name,k,arm,total,req,size,cpu,t0,t1,wall,digest=l.split()
  rt[name][arm].append((int(size),float(cpu),float(t0),float(t1),float(wall),digest))
out['rt']={}
for k,g in rt.items():
 check(len({v[-1]for arr in g.values()for v in arr})==1,k)
 out['rt'][k]={a:[len(v),*[median(y) for y in list(zip(*v))[:-1]]]for a,v in g.items()}
out['drs']=w.drs();guard()
print(out['head'],out['files'],len(readers),out['test_dependencies'][:3],out['rt'].get('dense'))
(lab/'evidence/audit.json').write_text(json.dumps(out,indent=2))
