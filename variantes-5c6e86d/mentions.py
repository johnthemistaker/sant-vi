from install import *
import re
path=work/'evidence/host-proof.json'
data=read(path)
log=re.sub(r'\x1b\[[0-9;]*m','',(cfg/'play.err').read_text(encoding='utf8',errors='replace'))
pairs={}
for key in data['matched']:
 rows=[x for x in log.splitlines() if 'cardzones:' in x and 'draws: mesh '+key in x]
 ps=sorted(set(h for line in rows for h in re.findall(r'draws: mesh '+key+r' \+ pixel ([0-9a-f]{16})',line)))
 check(rows and ps,(key,len(rows)))
 pairs[key]=dict(blocks=len(rows),pixel=ps)
check(sha(cfg/'play.err')==read(work/'hashes.json')[(cfg/'play.err').relative_to(old).as_posix()],'preservation')
print(pairs)
data['cardzone_mentions']={k:v['blocks']for k,v in pairs.items()}
store(work/'evidence/usage.json',dict(session=session,interference=True,usage=pairs))
if read(path)!=data:
 copy(path,work/'evidence/host-proof-raw-ansi.json')
 path.write_text(json.dumps(data,indent=1),encoding='utf8')
p=work/'proof.py'
s=p.read_text(encoding='utf8').replace('hits={k:sum(k in x and',r"""log=re.sub(r'\x1b\[[0-9;]*m','',log)
hits={k:sum('draws: mesh '+k in x and""")
p.write_text(s,encoding='utf8')
