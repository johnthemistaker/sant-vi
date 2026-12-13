"""Repeat burst09 with all six orderings of entry, candidate and diagnostic, keeping failures."""
from aa import sample,root,stats
import itertools,hashlib,json,shutil
prior=root.parent/'02-pso-r2/target/release/deps/larp_gpu-9bba2b304d25d2a9.exe'
assert hashlib.sha256(prior.read_bytes()).hexdigest()=='b33a8bbbc41340069169bd927258a6e07653dd631931b07716512ec6b02525c1'
shutil.copyfile(prior,root/'target/entry-tests.exe')
arms=['entry-tests.exe','production-tests.exe','probe-tests.exe']
samples=[]
orders=list(itertools.permutations(range(3)))
for i,order in enumerate([tuple(range(3))]+orders+orders[::-1]):
    for j in order:
        r=sample(arms[j],'timeline::burst09',True,f'pressure-{i}-{j}')
        r['warmup']=i==0
        samples.append(r)
summary={}
for name in arms:
    rows=[r for r in samples if not r['warmup'] and r['binary']==name]
    summary[name]=dict(lost_runs=sum(r['lost']>0 for r in rows),lost_total=sum(r['lost'] for r in rows),
        wall_us=stats(r['wall_us'] for r in rows),worker_p99_us=stats(r['worker_p99_us'] for r in rows))
print(summary)
(root/'evidence/pressure.json').write_text(json.dumps(dict(summary=summary,rows=samples),indent=2))
