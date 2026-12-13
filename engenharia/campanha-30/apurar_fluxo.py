"""Recount the two route legs from the original raw intervals, preserving rejected attempts."""
import csv
import datetime as dt
import json
import statistics as st
from pathlib import Path
from collections import defaultdict
import campanha as c
import rodada
from score import read,rows,score

def window(log, data):
    report=c.load(log/'medicao.json')
    rr=c.load(log/'route-result.json')
    events=read(log/'events.log')
    def at(i):
        return next(dt.datetime.fromisoformat(x.split()[0]).timestamp()*1e6 for x in events if x.endswith('capture %04d'%i))
    a,x,z=[at(p[1]) for p in rr['points']]
    lines=read(log/'play.err')
    route=[]
    legs=[[],[]]
    long=[]
    crossing=[]
    full=[]
    wait=[]
    for l in lines:
        if 'stall on draw/dispatch ms=' in l:
            t=dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6
            dur=int(l.split('stall on draw/dispatch ms=')[1].split()[0].split(',')[0])
            wait.append((t-dur*1000,t))
    start=next(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6 for l in lines if 'DLSS: feature made' in l)
    for t,vs in rows(lines):
        for v in vs:
            if t<start<t+v:crossing.append(v)
            if t+v>start and t+v<=z:full.append(v)
            if a<=t and t+v<=z:
                route.append(v)
                if t+v<=x:legs[0].append(v)
                elif t>=x:legs[1].append(v)
            if start<=t and t+v<=z and v>100000:
                long.append((t,v,any(t<e and t+v>b for b,e in wait)))
            t+=v
    assert score(route,extended=True)==data['route']
    assert len(crossing)==1 and len(full)==data['with_approach']['frames']+1
    data.update(transition_ms=crossing[0]/1000,full_fps=score(full)['fps'],full_gt100=score(full)['gt100'],
                full_gt500=score(full)['gt500'],full_gt1000=score(full)['gt1000'],full_seconds=sum(full)/1e6)
    assert len(long)==data['with_approach']['gt100']
    assert all((log/('rua%04d.png'%p[1])).is_file() for p in rr['points'])
    sensors=[s for s in csv.DictReader((log/'gpu.csv').open(encoding='utf-8-sig')) if a<=int(s['unix_us'])<=z]
    valid=[s for s in sensors if not s['gpm_errors'] and s['power_instant_w']]
    assert all(s['foreground']=='1' for s in sensors)
    assert len(valid)*100>=98*len(sensors) and len(sensors)-len(valid)==data['excluded_dram']
    times=[a]+[int(s['unix_us'])for s in valid]+[z]
    assert max(t-u for u,t in zip(times,times[1:]))<1000000
    data.update(sensor_samples=len(sensors),leg1=score(legs[0])['fps'],leg2=score(legs[1])['fps'],
                pso_spikes=sum(y for _,_,y in long),peak_incl=data['with_approach']['max_ms'],
                gt100_incl=len(long),gt500_incl=data['with_approach']['gt500'],gt1000_incl=data['with_approach']['gt1000'],
                slow_ms=sum(v for _,v,_ in long)/1000,midpoint=rr['points'][1][1],
                gt100_approach=sum(t+v<=a for t,v,_ in long),gpu_pct=data['sensors']['gpu_pct'],
                cpu=st.median(float(s['cpu_cores']) for s in valid if s['cpu_cores']))
    return route

def dumpcsv(file,points):
    with file.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,list(dict.fromkeys(k for p in points for k in p)))
        w.writeheader()
        w.writerows(points)

def calculate():
    out=c.lab/'fluxo/apuracao'
    out.mkdir(exist_ok=True)
    inv,fs,flags=c.build()
    digest=c.candidate_hash()
    grouped=defaultdict(list)
    points=[]
    all_rows=[json.loads(l) for l in (c.results/'rodada.jsonl').read_text(encoding='utf8').splitlines()]
    for entry in all_rows[1:]:
        if entry['result'] is None:continue
        name=entry['name']
        log=c.results/name
        arm=entry['arm']
        ex=c.load(log/'exit.json')
        assert ex['before']==ex['after']==[x['Hash'].lower() for x in c.load(c.here/'drs-session.json')]
        assert ex['reason']=='close' and ex['exit'] in (0,1)
        data=rodada.inspect_run(log,arm,digest,flags[arm])
        assert data['route']==entry['result']['route']
        assert data['seed']==inv['suporte/seed.json']
        v=window(log,data)
        if arm!='W':grouped[arm].extend(v)
        data.update(sequence=entry['seq'],arm=arm,session=name,warmup=arm=='W')
        entry['result']=data
        point={'seq':entry['seq'],'arm':arm,'session':name,**data['route']}
        point.update({k:x for k,x in data.items() if not isinstance(x,dict) and k not in ('sequence','seed','warmup')})
        points.append(point)
    (out/'rodada.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in all_rows),encoding='utf8')
    dumpcsv(out/'passagens.csv',points)
    ok=rodada.summarize(out,c.order)
    if not ok:return
    result=[]
    for arm,v in grouped.items():
        m=score(v,extended=True)
        pair=[p for p in points if p['arm']==arm]
        assert len(pair)==2
        m['longest_late_run']=max(p['longest_late_run'] for p in pair)
        weights=[(sum(1 for _ in range(1_000_000,round(p['seconds']*1e6)+1,100_000)),p['window_under30_pct']) for p in pair]
        m['window_under30_pct']=sum(n*x for n,x in weights)/sum(n for n,_ in weights)
        agg={'arm':arm,**m,'ms':1000/m['fps']}
        for k in ('gpu','notSent','prep','execute','present_title','present','join','batches','pending','at_worker','service','draws','cpu','gpu_pct'):
            agg[k]=st.mean(p[k] for p in pair) if all(p.get(k)!=None for p in pair) else None
        for k in ('gt100_incl','gt500_incl','gt1000_incl','pso_spikes','sensor_samples','excluded_dram'):
            agg[k]=sum(p[k] for p in pair)
        agg['vram_peak']=max(p['vram_peak'] for p in pair)
        agg['margin']=min(p['min_margin'] for p in pair)
        agg['peak_incl']=max(p['peak_incl'] for p in pair)
        result.append(agg)
    dumpcsv(out/'bracos.csv',result)
    (out/'bracos.json').write_text(json.dumps(result,indent=2),encoding='utf8')
if __name__=='__main__':
    calculate()
