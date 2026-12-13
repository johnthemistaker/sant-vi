"""Prioritize historical cold first uses without ever using a driver blob as a creation recipe.
The cost order is training data, not an out-of-sample estimate."""
from pathlib import Path
import collections,os,json,shutil,subprocess,hashlib
root=Path(__file__).resolve().parent
src=root/'metadata'
ssd=Path("C:/Sant-VI-dev/pso-20261211")
test=ssd/'sant-a.exe'
assert hashlib.sha256(test.read_bytes()).hexdigest()=='6e1d610d8d6f58858088846423b3e7d05f76703e74abb7d77bb3010de31c841b'
assert f'pid={os.getppid()}' in Path("C:/ReC-relatorios/_work/orq/lock-pesado.txt").read_text(encoding="utf-8-sig").splitlines()
dest=src/'priority'
dest.mkdir(exist_ok=False)
shutil.copyfile(src/'created-pipelines.bin',dest/'created-pipelines.bin')
cost=collections.defaultdict(int)
for trace in json.loads((root/'evidence/coverage.json').read_text()):
    for sample in trace['samples']:
        if sample.get('later_rank'):
            k=sample['key']
            cost[k]=max(cost[k],sample['wait_ms'])
for kind in ('dispatched','drawn'):
    old=(src/('later-'+kind+'.txt')).read_text().splitlines()
    new=sorted(old,key=lambda k:-cost.get(k,0))
    assert set(old)==set(new) and len(old)==len(new)
    (dest/('later-'+kind+'.txt')).write_bytes(('\n'.join(new)+'\n').encode())
    shutil.copyfile(src/('capture-'+kind+'.txt'),dest/('capture-'+kind+'.txt'))
env={k:v for k,v in os.environ.items() if not k.startswith(('LARP_','SANT_'))}
env.update(SANT_FIXTURE=str(dest),SANT_FORMAT_MASK='7',SANT_STATES='0')
subprocess.run([str(test),'--ignored','--exact','pipeline::replay::catalog','--nocapture'],cwd=ssd,env=env,check=True,creationflags=subprocess.CREATE_NO_WINDOW)
assert (dest/'catalog.tsv').read_bytes()==(src/'catalog-first.tsv').read_bytes()
old=(src/'later-seed.txt').read_text().splitlines()[1:]
new=(dest/'later-seed.txt').read_text().splitlines()[1:]
assert len(old)==len(new)==len(set(new))==3117 and set(new)==set(old)
rows=[dict(key=k,old=old.index(k)+1,new=new.index(k)+1,training_ms=ms) for k,ms in cost.items()]
assert max(row['new'] for row in rows)<100
print('training_keys',len(rows),'max_rank',max(row['new'] for row in rows))
(root/'evidence/priority.json').write_text(json.dumps(sorted(rows,key=lambda r:r['new']),indent=2))
shutil.copyfile(dest/'later-seed.txt',src/'priority-seed.txt')
print('sha256',hashlib.sha256((src/'priority-seed.txt').read_bytes()).hexdigest())

