"""Read only the historical clocks, records and metadata. No driver or title."""
from pathlib import Path
from datetime import datetime
import csv, json, re, statistics, hashlib, sys
here = Path(__file__).resolve().parent
out = here/'evidence'
logs=Path('C:/Sant-VI-dev/vodka-20261210/profunda-capturas')
cache=Path('C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2/cache/pipelines')
def stamp(t): return round(datetime.fromisoformat(t).timestamp()*1e6)
def union(spans):
    res=[]
    for a,b in sorted(spans):
        if res and a<=res[-1][1]: res[-1][1]=max(b,res[-1][1])
        else: res.append([a,b])
    return res
files=sorted((x.stat().st_mtime_ns//1000,x.parent.name+x.name) for x in (cache/'blobs').glob('??/'+'?'*30) if x.is_file())
def measure(path):
    marks=(path/'marcos.log').read_text(encoding='utf-8-sig').splitlines()
    begin,end=[next(stamp(l.split(' ')[0]) for l in marks if 'amostra nativa do título '+tag in l) for tag in ('iniciou','concluída')]
    rows=[]; frames=[]
    for i,raw in enumerate((path/'play.err').read_text(encoding='utf-8',errors='replace').splitlines(),1):
        line=re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]",'',raw)
        if m:=re.search(r'title present intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line):
            at=int(m[1])
            for span in reversed(json.loads(m[2])):
                if begin<=at-span and at<=end: frames.append((at-span,at))
                at-=span
        if m:=re.search(r'stall on draw/dispatch ms=(\d+) kind="(\w+)" rts=(\d+) made_here=(\w+) frame=(\d+)',line):
            at=stamp(line.split()[0])
            if at<begin or at>end: continue
            hits=[(t-at,key) for t,key in files if -1000<=t-at<=5000]
            rows.append(dict(line=i,start=max(begin,at-int(m[1])*1000),end=at,ms=int(m[1]),kind=m[2],rts=int(m[3]),here=m[4]=='true',frame=int(m[5]),file_candidates=len(hits),file_dt_us=hits[0][0] if len(hits)==1 else None,blob=hits[0][1] if len(hits)==1 else None))
    spans=union((r['start'],r['end']) for r in rows)
    frames.sort()
    assert all(t[0]>=s[1]-100 for s,t in zip(frames,frames[1:]))
    overlap=lambda a,b:sum(max(0,min(b,y)-max(a,x)) for x,y in spans)
    tier=lambda t: [b-a for a,b in frames if b-a>=t*1000]
    n=lambda t:sum(1 for a,b in frames if b-a>=t*1000 and overlap(a,b)>0)
    pct=lambda p: sorted(tier(0))[int(len(frames)*p+0.999999)-1]/1000
    bykind={k:sum(y-x for x,y in union((r['start'],r['end']) for r in rows if r['kind']==k))/1000 for k in sorted(set(r['kind'] for r in rows))}
    total=sum(tier(0)); ms=sum(y-x for x,y in spans)/1000
    here=[r for r in rows if r['here']]
    info=dict(log=path.name,sha256=hashlib.sha256((path/'play.err').read_bytes()).hexdigest(),duration_ms=(end-begin)/1e3,n=len(frames),covered_ms=total/1e3,fps=len(frames)*1e6/total,p99=pct(.99),hitches={str(t):[n(t),len(tier(t))] for t in (50,100,150,200,300)},union_ms=ms,union_in_presents_ms=sum(overlap(a,b) for a,b in frames)/1000,union_by_kind_ms=bykind,waits=len(rows),make_here=len(here),single_blob_matches=sum(r['file_candidates']==1 for r in here),distinct_blob_matches=len(set(r['blob'] for r in here if r['blob'])),over_100ms_coverage_us=sum(overlap(a,b) for a,b in frames if b-a>=100000),over_100ms_total_us=sum(tier(100)),frames_over_100ms=[[round((a-begin)/1e3,2),(b-a)/1000,overlap(a,b)/1000] for a,b in frames if b-a>=100000])
    print(json.dumps({k:v for k,v in info.items() if k!='frames_over_100ms'}))
    (out/(path.name+'.json')).write_text(json.dumps(dict(info,waits_detail=rows),indent=2))
for prefix in ('205733','210158','210658'):
    measure(next(logs.glob('20261210-'+prefix+'*')))

