from pathlib import Path
import csv,re,json,datetime as dt,statistics as st,math
root=Path(r'C:\Sant-VI-dev\runtime-20261211\partida\logs')
dest=Path(__file__).resolve().parent
def dump(name,rows):
    with (dest/name).open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
def stamp(t):return dt.datetime.fromtimestamp(t/1e6,dt.timezone(dt.timedelta(hours=-3))).strftime('%H:%M:%S.%f')[:-3]
def quant(a,p):return sorted(a)[math.ceil(p*len(a))-1]
def union(spans):
    out=[]
    for a,b in sorted(spans):
        if out and out[-1][1]>=a:out[-1]=(out[-1][0],max(out[-1][1],b))
        else:out.append((a,b))
    return out
def overlap(a,b,u):return sum(max(0,min(b,y)-max(a,x)) for x,y in u)
def report(rows):
    us=[x['us'] for x in rows]
    total=sum(us)
    result=dict(n=len(us),sec=total/1e6,fps=len(us)*1e6/total,p50=quant(us,.5)/1000,p95=quant(us,.95)/1000,p99=quant(us,.99)/1000,worst=max(us)/1000,overlap=sum(x['pso_us'] for x in rows)/1e6)
    for t in [100,500,1000]:
        r=[x for x in rows if x['us']>t*1000]
        result[str(t)]=dict(n=len(r),with_pso=sum(x['pso_us']>0 for x in r),s=sum(x['us'] for x in r)/1e6,pso=sum(x['pso_us'] for x in r)/1e6,compute=sum(x['compute_us'] for x in r)/1e6)
    return result
blobpath=root.parent/'cache/pipelines/blobs'
baseline=Path(r'C:\Sant-VI-dev\comparativo-20261210\vodka-0.5.2\cache\pipelines\blobs')
snapshot=dest/'inventario-cache.json'
if snapshot.exists():
    data=json.loads(snapshot.read_text(encoding='utf-8'))
    old=set(data['old'])
    blobs=data['blobs']
else:
    assert baseline.is_dir() and blobpath.is_dir()
    old={p.parent.name+p.name for p in baseline.glob('??/'+'?'*30)}
    blobs=sorted((p.stat().st_mtime_ns//1000,p.parent.name+p.name) for p in blobpath.glob('??/'+'?'*30))
    snapshot.write_text(json.dumps(dict(old=sorted(old),blobs=blobs)),encoding='utf-8')
summary=[]
for idx,name in enumerate(['20261211-195237-073','20261211-195930-905'],1):
    lines=re.sub(r'\x1b\[[0-9;]*m','',(root/name/'play.err').read_text(encoding='utf-8',errors='replace')).splitlines()
    raw=[]; stalls=[]; mem=[]; rt=[]; gpu=[]; close=10**18
    for i,l in enumerate(lines):
        if not re.match('^2026-',l):continue
        t=round(dt.datetime.fromisoformat(l.split()[0]).timestamp()*1e6)
        if 'XeSS: context initialised' in l:init=t
        if 'title: suspending (window closed)' in l:close=t
        if 'title present intervals raw' in l:
            end=int(re.search(r'end_unix_us=(\d+)',l)[1])
            samples=json.loads(l.split('samples_us=')[1])
            raw.append((end-sum(samples),end,samples,i+1))
        if 'pipeline: stall on draw/dispatch' in l:
            ms,kind,here,frame=re.search(r'ms=(\d+) kind="(.*?)".*made_here=(\w+) frame=(\d+)',l).groups()
            stalls.append((t-int(ms)*1000,t,kind,int(frame),here,i+1))
        if 'own memory in use' in l:
            v,b,sh=map(int,re.search(r'own memory in use (\d+) of a budget of (\d+).*shared with the card in use (\d+)',l).groups())
            row=dict(clock=stamp(t),line=i+1,t=t,local=v,budget=b,over=v-b,shared=sh)
            for k,p in dict(free="free in the layer's heaps there",texFree="streamed textures' heaps",geometry='geometry pieces',stream='streamed textures',kept='kept mip textures',rt='ray tracing',other='no pool .*?:',target='target',texture='texture objects',copies='title memory copies',dropped=r'kept textures dropped for it \(').items():
                m=re.search(p+(r' (\d+)' if k!='dropped' else r'(\d+)'),l)
                row[k]=int(m[1]) if m else 0
            mem.append(row)
        if 'Sant-VI RT positions' in l:
            rt.append(dict(t=t,line=i+1,**{k:int(v) for k,v in re.findall(r'(\w+)=(\d+)',l)}))
        if "the card's time by what ran" in l:
            def val(p):
                m=re.search(p+r' ([\d.]+)',l)
                return float(m[1]) if m else None
            gpu.append(dict(t=t,clock=stamp(t),line=i+1,frames=val('per frame over'),graphics=val('graphics queue'),gap=val('between lists'),notSent=val('a submission not yet sent'),xess=val(r'upscaler \(XeSS\)'),rt=val('position copies for the builds')))
    uspan=union([(a,b) for a,b,*_ in stalls])
    comp=union([(a,b) for a,b,k,*_ in stalls if k=='compute'])
    groups=[x for x in raw if x[0]>=init and x[1]<close]
    start=groups[0][0];end=groups[-1][1];frames=[]
    for a,b,samples,line in groups:
        for u in samples:
            frames.append(dict(clock=stamp(a+u),line=line,end_us=a+u,us=u,pso_us=overlap(a,a+u,uspan),compute_us=overlap(a,a+u,comp)))
            a+=u
        assert a==b
    mem=[x for x in mem if start<=x['t']<=end+100000]
    gpu=[x for x in gpu if start+100000<x['t']<end+100000]
    rt=[x for x in rt if start<x['t']<end+100000]
    assert max(abs(y[0]-x[1]) for x,y in zip(groups,groups[1:]))<5000
    dump(f'frames-{idx}.csv',frames)
    dump(f'memoria-{idx}.csv',mem)
    dump(f'gpu-{idx}.csv',gpu)
    dump(f'rt-{idx}.csv',rt)
    dump(f'pso-{idx}.csv',[dict(start_us=a,end_us=b,clock_end=stamp(b),kind=k,frame=f,here=h,line=i) for a,b,k,f,h,i in stalls])
    top=sorted(frames,key=lambda x:-x['us'])[:6]
    mpeak=max(mem,key=lambda x:x['local']);mover=max(mem,key=lambda x:x['over'])
    allstats=report(frames)
    periods=[dict(start=stamp(a),end=stamp(b),fps=len(samples)*1e6/(b-a),n=len(samples),pso_ms=overlap(a,b,uspan)/1000,line=i) for a,b,samples,i in groups]
    dump(f'janelas-{idx}.csv',periods)
    r=dict(run=name,start=stamp(start),end=stamp(end),stats=allstats,best=max(periods,key=lambda p:p['fps']),top=top,over=sum(x['over']>0 for x in mem),count=len(mem),peak=mpeak,excess=mover,freeMax=max(x['free'] for x in mem),rtPayloadReduction=1-sum(x['payload'] for x in rt)/sum(x['expanded'] for x in rt),gpuMedian={k:st.median(x[k] for x in gpu if x[k]!=None) for k in ('graphics','gap','notSent','xess')},withoutStalls=len(frames)*1e6/(sum(f['us'] for f in frames)-sum(f['pso_us'] for f in frames)))
    summary.append(r)
    print(idx,'old',len(old),'private',len(blobs),'new in interval',sum(k not in old and start<=t<=end for t,k in blobs))
    matches=[]
    for a,b,k,f,h,i in stalls:
        if h!='true' or not start<=b<=end or b-a<1000000:continue
        candidates=[(t-b,key) for t,key in blobs if abs(t-b)<=5000]
        delta,key=candidates[0] if len(candidates)==1 else (None,None)
        matches.append(dict(line=i,frame=f,clock=stamp(b),ms=(b-a)//1000,kind=k,n=len(candidates),key=key,delta_us=delta,absent=key not in old if key else None))
    dump(f'blobs-{idx}.csv',matches)
    for sub in [matches,[m for m in matches if m['kind']=='compute']]:
        print('slow',len(sub),'1 match',sum(m['n']==1 for m in sub),'not in ref',sum(m['absent']==True for m in sub))
    print('max clock gap us',max(abs(y[0]-x[1]) for x,y in zip(groups,groups[1:])))
    print('extra',[(x['line'],x['us'],x['pso_us']) for x in frames if x['us']>500000 and x['pso_us']==0])
    print('gpu medians',r['gpuMedian'],len(gpu))
    assert all(0<=x['compute_us']<=x['pso_us']<=x['us'] for x in frames)
    assert abs(r['stats']['overlap']*1e6-overlap(start,end,uspan))<5000
(dest/'resumo.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')

