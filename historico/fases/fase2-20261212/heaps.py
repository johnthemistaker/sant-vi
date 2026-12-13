import subprocess,os,sys,json,statistics as st
from pathlib import Path
lab=Path(__file__).resolve().parent
d=lab/'evidence'/sys.argv[2];d.mkdir()
exe=Path(sys.argv[1])
assert 'pid='+str(os.getppid()) in Path('C:/ReC-relatorios/_work/orq/lock-pesado.txt').read_text(encoding='utf-8-sig').splitlines()
out=[]
for i in range(6):
 modes=['128-off','64-off','128-rt','64-rt','64-split']
 modes=modes[i//2:]+modes[:i//2]
 for m in modes[::1 if i%2==0 else -1]:
  size,band=m.split('-')
  env={k:v for k,v in os.environ.items() if not k.startswith(('LARP_','SANT_'))}
  env.update(LARP_CARD_HEAPS='ends'+size,LARP_TILE_HEAPS=band,LARP_NVPROFILE_READONLY='1')
  raw=subprocess.run([str(exe),'--ignored','--exact','--nocapture','heaps::replay::d3d_heaps'],env=env,cwd=exe.parent,capture_output=True,timeout=120)
  (d/f'{m}-{i}.txt').write_bytes(raw.stdout+raw.stderr)
  assert not raw.returncode and b'1 passed' in raw.stdout,raw.stderr[-500:]
  rows=[l.split() for l in raw.stdout.decode().splitlines() if l.startswith('HEAPROW ')]
  for r in rows:
   _,case,phase,k,capacity,used,empty,big,local,shared,us,freed=r
   out.append(dict(arm=m,i=i,case=case,phase=phase,k=int(k),capacity=int(capacity),used=int(used),spare=int(empty),largest=int(big),local=int(local),shared=int(shared),us=float(us),freed=int(freed)))
  print(m,i,len(rows),flush=True)
  (d/'rows.json').write_text(json.dumps(out))
