from bateria import *
import types

inv,patch,flags=build()
for k,h in inv.items():
 if k=='suporte/spawn-alternativo.jpg':assert hashlib.sha256(patch[k]).hexdigest()==h
 elif k.startswith('suporte/') or k.startswith('seed/data/'):assert sha(kit/k)==h,k
sys.path.insert(0,str(kit/'suporte'))
for module in ['session','route','verify']:
 p=kit/'suporte'/(module+'.py')
 obj=types.ModuleType(module);obj.__file__=str(p);sys.modules[module]=obj
 exec(compile(patch['suporte/'+module+'.py'],str(p),'exec'),obj.__dict__)
import percurso,session,verify
from route import Route
assert session.w.drs()==[r['Hash'].lower() for r in json.loads(patch['suporte/drs.json'])]
assert sha(kit/'suporte/watch.py')==inv['suporte/watch.py']
for arm in 'WBDF':
 assert verify.flags(arm)==flags[arm]
check(sha(Path(verify.profile['title']['file']))==verify.profile['title']['sha256'],'title')
verify.verify_data(kit/'seed')
assert len(Route().steps)==12
percurso.offline()
assert score([33333,33334,500000,500001])['late']==3
assert score([33333,33334,500000,500001])['gt500']==1
assert score([25000]*100)['window_under30_pct']==0
assert score([40000]*100)['window_under30_pct']==100
print('OFFLINE OK',len(verify.inventory['files']),order)


from route import Urban
for seq,valid in [(range(47,70),True),([52]*50,False),(range(69,46,-1),False),([47,48,50,59,69],False)]:
 tracker=Urban()
 for i,j in enumerate(seq):tracker.feed(i*2,(j,30,0,1,30),i)
 assert tracker.valid()==valid
print('PASS Urban 50/59/69')

