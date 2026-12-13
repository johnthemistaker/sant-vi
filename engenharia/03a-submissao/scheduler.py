"""Intersect consumer wall intervals with private QPC thread-state evidence, if available."""
import bisect, collections as co, csv, json, statistics
from pathlib import Path
from analyze import require
def apply(report,anchors,events):
    # Anchors are (qpc, qpc_hz, host_begin_us, host_end_us).
    valid=[(q,hz,a,b) for q,hz,a,b in anchors if hz>0 and 0<=b-a<=10]
    require(len(valid)>=2 and len({v[1] for v in valid})==1,'insufficient QPC calibration')
    hz=valid[0][1]; offsets=[(a+b)/2-q*1e6/hz for q,_,a,b in valid]
    offset=statistics.median(offsets)
    spread=max(abs(k-offset) for k in offsets)
    require(spread<=25,'QPC drift, mixed captures or discontinuity')
    bounds=(min(v[2] for v in valid),max(v[3] for v in valid))
    states=co.defaultdict(list)
    for ev in events:
        require(ev['state'] in ('ready','running','blocked','unknown'),'state')
        lo,hi=(int(ev[k])*1e6/hz+offset for k in ('start_qpc','end_qpc'))
        require(lo<hi,'nonpositive state')
        states[int(ev['tid'])].append((lo,hi,ev['state']))
    for rows in states.values():
        rows.sort()
        require(all(a[1]<=b[0] for a,b in zip(rows,rows[1:])),'inconsistent scheduler evidence')
    def split(tid,a,b):
        if a>=b or a<bounds[0] or b>bounds[1]:return None
        out=dict(ready=0,running=0,blocked=0,unknown=b-a)
        entries=states[tid]
        i=max(0,bisect.bisect_left(entries,(a,))-1)
        while i<len(entries):
            x,y,state=entries[i]
            if x>=b:break
            dt=max(0,min(b,y)-max(a,x))
            if state!='unknown':out['unknown']-=dt;out[state]+=dt
            i+=1
        return {k:round(v,3) for k,v in out.items()}
    result=[]
    for r in report['rows']:
        if not all(k in r for k in ['take','post','signal_end']):continue
        a=max(r['post'],r['signal_end'])
        result.append(dict(call=r['call'],tid=r['tid'],observed_to_take=split(r['tid'],a,r['take']),
            take_to_enter=split(r['tid'],r['take'],r['enter']),
            signal_to_enter=split(r['tid'],r['signal_end'],r['enter'])))
    return dict(anchor_count=len(valid),max_offset_error_us=spread,coverage_us=bounds,rows=result)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    for field in ['timeline','analysis','states','output']:p.add_argument(field)
    a=p.parse_args()
    anchors=[]
    with open(a.timeline,'rb') as f:
        for line in f:
            if not line.startswith(b's_clock\t'):continue
            x=line.split()
            anchors.append(tuple(int(x[i]) for i in [11,12,4,5]))
    with open(a.states,encoding='utf-8-sig') as f:
        out=apply(json.loads(Path(a.analysis).read_text()),anchors,csv.DictReader(f))
    with open(a.output,'x') as f:json.dump(out,f,indent=2)
