from compile import *
proof={}
for n,h in json.loads((work/'new.json').read_bytes()).items():
 f=target/n
 assert sha(f)==h
 dump=sp.check_output([os.environ['DXC'],'-dumpbin',f])
 assert dump==(work/(n+'.txt')).read_bytes()
 lines=dump.decode().splitlines()
 if n.startswith(('002e','dbdb')):
  votes=[i for i,l in enumerate(lines) if 'call i1 @dx.op.waveAllTrue(' in l]
  assert len(votes)==2
  start=votes[0]-5
  seq=lines[start:votes[1]+1]
  ops=['waveReadLaneFirst']*2+['icmp eq i32','icmp eq i32','and i1','waveAllTrue']*2
  assert len(seq)==len(ops) and all(op in l for l,op in zip(seq,ops))
  assert all('br ' not in l for l in seq)
  proof[n]=dict(start=start+1,end=votes[1]+1,votes=[i+1 for i in votes],branches=0)
 else:
  assert not any('atomicrmw' in l and 'addrspace(3)' in l for l in lines)
  steps=[]
  for i,l in enumerate(lines):
   m=re.fullmatch(r'  (%\d+) = xor i32 (%\d+), (\d+)',l)
   if not m or m[2]+' = call i32 @dx.op.waveGetLaneIndex' not in lines[i-1]: continue
   if all('@dx.op.waveReadLaneAt.i32' in v and f'i32 {m[1]})' in v for v in lines[i+1:i+7]):
    steps.append(dict(delta=int(m[3]),line=i+1,reads=6))
  assert [v['delta'] for v in steps]==([1,2,4,16] if n.startswith('0e64') else [1,2,4]),steps
  assert not any('br ' in l for l in lines[steps[0]['line']-2:steps[-1]['line']+6])
  proof[n]=dict(steps=steps,atomicrmw_lds=0)
 print(n,proof[n])
(work/'proof.json').write_text(json.dumps(proof,indent=2))

