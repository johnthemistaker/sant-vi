"""Independent join on the translation back end and list index. No producer timestamps."""
from history import *
import time
def intervals(histories,lo,hi):
    end=lo;covered=0
    for a,b in sorted((u,v) for h in histories for u,v,n,z in h if v>lo and u<hi):
        e=min(b,hi);covered+=max(0,e-max(a,end));end=max(e,end)
    return covered
def analyze(s):
    data={int(x['call']):x for x in read(root/'evidence'/f'{s}.csv') if int(x['primary'])}
    batches=co.defaultdict(dict);work=co.defaultdict(list);ex={};sig={}
    lo=min(data);hi=max(data)
    with (d/'01-cpu/temp'/s/'timeline.tsv').open('rb',buffering=4<<20) as f:
        next(f)
        for batch in iter(lambda:f.readlines(4<<20),[]):
            started=time.process_time()
            for line in batch:
                if not line.startswith((b'thin_chunk\t',b'thin_back\t',b'execute\t',b'title_signal\t')):continue
                t=line.split();k=t[0];c=int(t[2]);a=int(t[4]);b=int(t[5]);key=t[7]
                if k==b'thin_chunk':
                    if work[key] and work[key][-1][3]:work[key].clear()
                    work[key].append((a,b,int(t[9]),int(t[10])))
                elif k==b'thin_back':
                    hist=work.pop(key,[])
                    if c in data:
                        assert int(t[8]) not in batches[c] and hist and hist[-1][3] and hist[-1][1]<=a
                        batches[c][int(t[8])]=hist
                elif k==b'execute' and c in data:ex[c]=a
                elif k==b'title_signal' and c+1 in data:sig[c+1]=b
            time.sleep((time.process_time()-started)*1.5)
    out=[];tail=co.Counter()
    for c,x in data.items():
        hs=batches[c];assert set(hs)==set(range(32))
        a,b=sig[c],ex[c];assert b-a==int(x['post_us'])
        assert sum(n for h in hs.values() for u,v,n,z in h)==int(x['calls'])
        latest=max(h[0][0] for h in hs.values());idx=[i for i,h in hs.items() if h[0][0]==latest]
        delayed=[h for h in hs.values() if h[0][0]>a]
        assert len(delayed)==32-int(x['started_by_signal'])
        mask=sum(1<<i for i,h in hs.items() if h[0][0]>a)
        ordered=mask==((1<<len(delayed))-1)<<(32-len(delayed))
        # Never break ties by vector order.
        best=min(sum(n for u,v,n,z in hs[i]) for i in idx)
        worst=max(sum(n for u,v,n,z in hs[i]) for i in idx)
        out.append(dict(call=c,gap=int(x['gap']),delay=b-a,mask=mask,ordered=int(ordered),late=len(delayed),
            earlier_work=intervals(hs.values(),a,b),late_work=intervals(delayed,a,b),
            commands=sum(n for h in delayed for u,v,n,z in h),single=sum(len(h)==1 for h in delayed),
            last_min=best,last_max=worst,last_indices=' '.join(map(str,sorted(idx))),last_unique=int(len(idx)==1),
            last_single=int(all(len(hs[i])==1 for i in idx)),suffix=int(31 in idx),distance=b-latest))
    with (root/'evidence'/f'{s}-waves.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=out[0].keys());w.writeheader();w.writerows(out)
    summary={}
    for k,rows in [('gap',[r for r in out if r['gap']]),('other',[r for r in out if not r['gap']]),('long_control',[r for r in out if not r['gap'] and r['delay']>5000])]:
        summary[k]=dict(n=len(rows),last_may_be_31=sum(r['suffix'] for r in rows),unique=sum(r['last_unique'] for r in rows),
            last_always_single=sum(r['last_single'] for r in rows),ordered_when_late=sum(r['ordered'] for r in rows if r['late']),
            late=sum(r['late'] for r in rows),single=sum(r['single'] for r in rows),
            **{field:stats(r[field] for r in rows) for field in ['delay','distance','earlier_work','late_work','commands','last_min','last_max']})
    print(s,summary['gap'],flush=True)
    return summary
(root/'evidence/waves.json').write_text(json.dumps({s:analyze(s) for s in ('s3-rua','s3-diag')},indent=2))
