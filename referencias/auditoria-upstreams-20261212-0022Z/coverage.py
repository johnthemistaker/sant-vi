from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).parent))
from link_compute import *
import datetime as dt
def coverage():
 ids=json.loads(text('compute-ids.json'));mix=json.loads(text('by-crlf.json'))['sant']
 rep={p.name.split('.')[0] for p in (C/'candidata/bin/shader-replace').glob('*.compute.dxil')}
 guide=text(A/'GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md')
 logs=sorted((C/'partida/logs').glob('20261211-*'))
 known=json.loads(text('compute-links.json'))
 old=json.loads(text(A/'inventario-cache.json'))
 prior0=set(old['old']);prior2={k for t,k in old['blobs']}
 prior1={k for t,k in old['blobs'] if t<dt.datetime.fromisoformat('2026-12-11T22:59:30+00:00').timestamp()*1e6}
 starts=[prior0,prior1,prior2]
 slow=[[(r['key'],int(r['ms']),int(r['frame'])) for r in csv.DictReader((A/f'blobs-{n}.csv').open()) if r['kind']=='compute'] for n in (1,2)]
 slow.append([(k,int(ms.replace('.','')),int(f)) for f,ms,k in re.findall(r'\| \[(\d+)\]\(.+?play\.err:\d+\) \| [\d:,]+ \| ([\d.]+) \| \+[\d.]+ \| \x60([0-9a-f]{32})\x60',guide) if k in known])
 allblobs={p.parent.name+p.name for p in B.glob('??/'+'?'*30)}
 allrows=[]
 results=[]
 for src in sorted(ids.keys()&mix.keys()):
    k=mix[src];f=V/k[:2]/k[2:]
    if src in rep:continue
    fields,code=decode(f.read_bytes())
    candidates={hostkey(r,code) for st in [True,False] if (r:=root(fields,st))}
    if not candidates:continue
    allrows.append(dict(sh=src,k=ids[src]['key'],seed=ids[src]['seed'],inHist=ids[src]['inHist'],mtime=f.stat().st_mtime,sz=len(code),b=sorted(candidates)))
 print('raw pool',len(allrows),len(rep),'replaced',sum(k in rep for k in ids))
 sources=sorted(allrows,key=lambda x:(-x['sz'],x['sh']))
 save('compute-policy-inputs.json',sources)
 for i,prev in enumerate(starts):
    t0=dt.datetime.fromisoformat(text(logs[i]/'play.err').replace('\x1b[2m','')[:27]).timestamp()
    ranked=[r for r in sources if r['mtime']<t0 and not prev.intersection(r['b'])]
    print('r',i+1,'new ranks count',len(ranked),'first existing misses',sum(r['mtime']>=t0 for r in sources))
    rows=[]
    for k,ms,frame in slow[i]:
        candid=[(j+1,r) for j,r in enumerate(ranked) if k in r['b']]
        rows.append(dict(blob=k,ms=ms,frame=frame,candidates=[dict(rank=j,sh=r['sh'],k=r['k'],sz=r['sz'],seed=r['seed'],inHist=r['inHist']) for j,r in candid]))
        print(frame,ms,[(j,r['sh'],r['seed']) for j,r in candid])
    result=dict(session=i+1,pool=len(ranked),targets=rows)
    for n in [32,64,128,256,512,len(ranked)]:
        selected=ranked[:n];keys={k for r in selected for k in r['b']}
        hits=len(keys.intersection(allblobs-prev))
        caught=[m for m in rows if m['blob'] in keys]
        result[str(n)]=[len(caught),len(rows),hits,len(selected)]
    print('topN,coverage,possible spend', {k:v for k,v in result.items() if k.isdigit()})
    results.append(result)
 save('coverage.json',results)
if __name__=='__main__':coverage()

