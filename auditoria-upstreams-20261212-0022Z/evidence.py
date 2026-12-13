from pathlib import Path
import sys,csv
sys.path.insert(0,str(Path(__file__).parent))
from audit import *
from collections import Counter
from datetime import datetime
blue=text(A/'GUIA-SANT-VI-3ebf188-TRES-PARTIDAS.md')
comp=json.loads(text('compute-links.json'));gfx=json.loads(text('graphics-links.json'))
targets=[];summary=[]
for i,rr in enumerate(sorted((C/'partida/logs').glob('20261211-*')),1):
 lines=re.sub(r'\x1b\[[0-9;]*m','',text(rr/'play.err')).splitlines()
 start=next(datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in lines if 'context initialised' in l or 'DLSS: feature made' in l)
 stop=next((datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in lines if 'suspending (window closed)' in l),10**24)
 frames=[]
 for l in lines:
    if 'title present intervals raw' in l:
        b=int(re.search(r'end_unix_us=(\d+)',l)[1]);v=json.loads(l.split('samples_us=')[1]);a=b-sum(v)
        if a>=start and b<stop:frames.append((a,b))
 mem=[]
 for j,l in enumerate(lines,1):
    if 'own memory in use' not in l:continue
    t=round(datetime.fromisoformat(l.split()[0]).timestamp()*1e6)
    if not frames[0][0]<=t<=frames[-1][1]+100000:continue
    v,bud=map(int,re.search(r'own memory in use (\d+) of a budget of (\d+)',l).groups())
    tf=int(re.search(r"streamed textures' heaps (\d+)",l)[1])
    total,own=map(int,re.search(r"(\d+) MB pooled\), (\d+) MB in heaps of one texture",l).groups())
    target=bud-bud/32
    a=dict(line=j,v=v,bud=bud,tf=tf,pooled=total,own=own,V60target=target)
    for sz in [32,64,128]:
        a[str(sz)]=v>target-256 and tf>=sz*3 and (v>target or tf*4>=total)
    mem.append(a)
 print('run',i,'mem',len(mem),sum(m['v']>m['V60target'] for m in mem),'over',sum(m['v']>m['bud'] for m in mem),'own peak', max(m['own'] for m in mem),[sum(m[k] for m in mem) for k in ('32','64','128')])
 save(f'compaction-{i}.json',mem)
 inp=([(r['key'],int(r['ms']),int(r['frame']),'compute' if r['kind']=='compute' else 'graphics') for r in csv.DictReader((A/f'blobs-{i}.csv').open())] if i<3 else [(k,int(ms.replace('.','')),int(f),'compute' if k in comp else 'graphics') for f,ms,k in re.findall(r'\| \[(\d+)\]\(.+?play\.err:\d+\) \| [\d:,]+ \| ([\d.]+) \| \+[\d.]+ \| \x60([0-9a-f]{32})\x60',blue)])
 for k,ms,fr,ty in inp:
    candidates=(comp if ty=='compute' else gfx).get(k,[])
    targets.append(dict(session=i,frame=fr,kind=ty,main=fr!=2100,ms=ms,blob=k,candidates=candidates))
 for ty in ['compute','graphics']:
    ss=[e for e in targets if e['session']==i and e['kind']==ty and e['main']]
    print(ty,len(ss),Counter(len(e['candidates']) for e in ss),Counter(('variant' if y.get('quad') else 'base',bool(y.get('seed')),bool(y.get('replacement'))) for e in ss if len(e['candidates'])==1 for y in e['candidates']))
save('slow-candidates.json',targets)
for z in targets:
 if not z['candidates']:print('no reconstruction',z)
print('unique',Counter(len(e['candidates']) for e in targets if e['main']))

