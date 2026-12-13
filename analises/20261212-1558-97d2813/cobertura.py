from conferir import *
from collections import Counter
work=lab/'manual-1519'
pinned=load(work/'source.json')
seed=Path('C:/Sant-VI-dev/manual-eab701c')
def prior_file(name):
 k='partida/cache/pipelines/'+name
 f=seed/k
 assert sha(f)==pinned[k]
 return set(f.read_text().splitlines())
draw=prior_file('drawn-pipelines.txt')
quad=prior_file('quad-pipelines.txt')
cat={k:t for k,v,t in (l.split() for l in (work/'catalog-B.tsv').read_text().splitlines()) if v=='1'}
compiled={(k,0) for k,t in cat.items() if k in draw or k in quad or t=='compute'}|{(k,1) for k in quad if k in cat}
current_draw=set((base/'drawn-pipelines.txt').read_text().splitlines())
current_quad=set((base/'quad-pipelines.txt').read_text().splitlines())
next_eligible={(k,0) for k,t in cat.items() if k in current_draw or k in current_quad or t=='compute'}|{(k,1) for k in current_quad if k in cat}
old=set(r['key'] for r in __import__('csv').DictReader((base.parent/'20261212-141039-090117-gpu-opt-02/pso-lentos.csv').open()))
recap={};prior=set()
for n,o in load(base/'resultados.json').items():
 hits={(r['base'],r['quad'])for r in o['miss']}
 ids={r['key']for r in o['miss']}
 prep=[r for r in load(base/n/'preload.json') if r['ready']]
 ready={r['key']for r in prep}
 assert len(hits)==len(ids)
 assert not hits&compiled and hits<=next_eligible
 assert all(r['base'] in cat for r in o['miss'])
 assert all(not (r['key'] in ready) for r in o['miss'])
 recap[n]=dict(identities=len(ids),initial_native=len(hits&compiled),final_native=len(hits&next_eligible),final_drawn=len(ids&current_draw),prior_04=len(old&ids),overlap_older_slow=len(prior&ids),logged_preloads_from_older_slow=len(ready&prior),logged_preloads_from_04=len(old&ready),previous_example=[r for r in prep if r['key'].startswith('e765117d')],kind=dict(Counter(r['origin']for r in o['miss'])))
 print(n,recap[n])
 prior.update(ids)
(base/'cobertura.json').write_text(json.dumps(recap,indent=2))

