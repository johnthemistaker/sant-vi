"""Reconstruct per-list translation wavefronts, including negative controls."""
import csv, json, math, statistics as st, collections as co
from pathlib import Path
root=Path(__file__).resolve().parent
d=root.parent
def read(path):
    with path.open() as f: return list(csv.DictReader(f))
def stats(x):
    a=sorted(x)
    if not a:return {}
    return dict(n=len(a),mean=round(st.mean(a),3),median=st.median(a),p95=a[math.ceil(.95*len(a))-1],p99=a[math.ceil(.99*len(a))-1])
def run(s):
    ref=json.loads((d/'01-cpu/evidence'/f'{s}-join.json').read_text())
    frames=co.defaultdict(list); pre=co.defaultdict(list)
    for r in read(d/'01-cpu/evidence'/f'{s}-calls.csv'):
        frames[int(r['frame'])].append({k:int(v) for k,v in r.items()})
    for r in read(d/'01-cpu-r2/evidence'/f'{s}-pre.csv'):
        pre[int(r['call'])].append((float(r['left']),float(r['right'])))
    pairs=[(i,p,q) for a in frames.values() for b in [sorted(a,key=lambda r:r['begin'])] for i,(p,q) in enumerate(zip(b,b[1:]),2) if 31<=q['lists']<=35 and q['call']==p['call']+2]
    want={r['call'] for _,p,q in pairs for r in (p,q)}
    lo=min(p['begin'] for _,p,q in pairs)-1000000;hi=max(q['end'] for _,p,q in pairs)+1000000
    ex={};sg={};chunks={};batches=co.defaultdict(list);groups=co.defaultdict(list); waits=0
    kinds=set(b'execute thin_back thin_chunk title_signal title_wait send_groups'.split())
    with (d/'01-cpu/temp'/s/'timeline.tsv').open('rb',buffering=4<<20) as f:
        next(f)
        for n,row in enumerate(f,1):
            k=row[:row.find(b'\t')]
            if k==b'title_wait': waits+=1
            if k not in kinds: continue
            t=row.split(); b=int(t[5])
            if b<lo or b>hi: continue
            assert int(t[13])==0
            a=int(t[4]);c=int(t[2]);v=int(t[7]);tid=int(t[6])
            if k==b'thin_chunk':
                hist=chunks.setdefault(v,[])
                if hist and hist[-1][2]: hist.clear()
                hist.append((a,b,int(t[10]),int(t[9])))
            elif k==b'thin_back':
                hist=chunks.pop(v,[])
                if c in want and hist and hist[-1][2] and hist[-1][1]<=a:
                    batches[c].append((int(t[8]),hist))
            elif k==b'title_signal':sg[c]=(a,b,tid,v,int(t[8]))
            elif k==b'execute':ex[c]=(a,b,tid,v,int(t[8]))
            elif k==b'send_groups':groups[c].append((a,b))
    assert n==ref['rows'] and len(frames)==ref['frames']
    rows=[];bad=co.Counter()
    for i,p,q in pairs:
        c=q['call'];m=q['lists'];pr=c-2; primary=i==3 and m==32
        if c-1 not in sg or c not in ex or pr not in ex or ex[c][2:4]!=ex[pr][2:4] or sg[c-1][2]!=ex[c][2]:
            bad['sequence',primary]+=1;continue
        e=ex[c][0];sa,sb=sg[c-1][:2];h=batches[c]
        if sorted(j for j,_ in h)!=list(range(m)) or not ex[pr][1]<=sa<=sb<=e or ex[c][4]!=m:
            bad['mapping',primary]+=1;continue
        def ov(a,b):return round(sum(max(0,min(b,y)-max(a,x)) for x,y in pre[c]),3)
        first=sorted(z[0][0] for _,z in h)
        ends=sorted(z[-1][1] for _,z in h)
        finals=sorted(z[-1][0] for _,z in h)
        # The last START of an initial chunk is an upper bound on when
        # every recording had *some* input, never on last front Close.
        rows.append(dict(primary=int(primary),gap=int(bool(pre[c])),frame=q['frame'],pos=i,call=c,count=m,prev=p['lists'],
            prev_us=ex[pr][1]-ex[pr][0],signal_us=sb-sa,post_us=e-sb,pre_us=ov(0,e),overlap_us=ov(sb,e),
            group2_us=sum(ov(a,b) for a,b in groups[pr]),groups=len(groups[c]),calls=q['calls'],
            started_by_signal=sum(x<=sb for x in first),final_by_signal=sum(x<=sb for x in finals),
            done_by_signal=sum(x<=sb for x in ends),started_by_execute=sum(x<=e for x in first),
            first_to_execute=e-first[0],last_initial_to_execute=e-first[-1],last_final_to_execute=e-finals[-1],
            first_median_to_execute=e-st.median(first),initial_after_us=ov(first[-1],e),
            last_done_us=ends[-1]-e,thin_us=q['end']-q['begin'],first_send=min((a-e for a,b in groups[c]),default=-1)))
    with (root/'evidence'/f'{s}.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    out=dict(frames=len(frames),rows=n,waits=waits,unmatched=str(bad),anchors_range=max(ref['anchors'])-min(ref['anchors']))
    for primary in (0,1):
        for gap in (0,1):
            r=[x for x in rows if x['primary']==primary and x['gap']==gap]
            k=f'primary{primary}-gap{gap}'
            a=out[k]={key:stats(x[key] for x in r) for key in r[0]}
            a['ms_frame']={key:round(sum(x[key] for x in r)/1000/len(frames),6) for key in ('pre_us','overlap_us','group2_us','initial_after_us')}
            a['post_gt5ms']=sum(x['post_us']>5000 for x in r)
            a['all_started_by_signal']=sum(x['started_by_signal']==x['count'] for x in r)
            a['none_started_by_signal']=sum(x['started_by_signal']==0 for x in r)
            a['same_prev']={m:stats(x['post_us'] for x in r if x['prev']==m) for m in range(31,36)}
    assert not any(bad[k] for k in bad if k[1])
    return out
def campaign():
    rows=[r for r in read(d/'01-cpu/evidence/population.csv') if r['clean']=='True' and float(r['draw'])>=8000]
    assert len(rows)==88
    n=sum(int(r['frames']) for r in rows);ms=sum(float(r['s']) for r in rows)*1000/n
    return dict(frames=n,mean_ms=ms,fps=1000/ms,deficit=ms-1000/30,block_ms=stats(1000/float(r['fps']) for r in rows),
        over=sum(float(r['fps'])<30 for r in rows),even_without_ns=sum(1000/float(r['fps'])-float(r['ns'])>1000/30 for r in rows))
if __name__=='__main__':
    obj={'dense32':campaign()}
    for s in ('s3-rua','s3-diag'):
        obj[s]=run(s);print(s,obj[s]['unmatched'],flush=True)
    (root/'evidence/history.json').write_text(json.dumps(obj,indent=2))

