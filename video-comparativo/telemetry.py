"""Formatos de play.err e PresentMon Console 2.6.1 --v1_metrics --qpc_time."""
import csv, json, math, re, statistics
from datetime import datetime
from pathlib import Path
from bisect import bisect_right

ROOT = Path(__file__).resolve().parent

def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))

def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')

def check(ok, msg):
    if not ok:
        raise ValueError(msg)

def native(path):
    out = dict(prep=[], windows=[], memory=[], pressure=[], raw=[], features=[])
    with path.open(encoding='utf-8', errors='replace') as f:
        for line in f:
            line = re.sub(r'\x1b\[[0-9;]*m','',line)
            try:
                t = datetime.fromisoformat(line.split(' ', 1)[0]).timestamp()
            except (ValueError, OverflowError):
                continue
            if 'streamed memory:' in line and '2800 MB' in line or 'baked and linked' in line:
                out['features'].append(line.strip())
            m = re.search(r'([\d.]+) fps, ([\d.]+) ms/frame.*?(\d+) draws/frame.*?\((\d+) being made\)',line)
            if m:
                out['windows'].append([t,*map(float,m.groups())])
            m = re.search(r'([\d.]+) ms preparing\b', line)
            if m:
                out['prep'].append([t,float(m[1])])
            m = re.search(r"card's own(?: memory)? in use (\d+)(?: MB)? of a budget of (\d+).*?shared with the card in use (\d+)",line)
            if m:
                out['memory'].append([t,*map(int,m.groups())])
            m = re.search(r"card's own: budget (\d+) MB, in use (\d+) MB.*?shared with the card: budget \d+ MB, in use (\d+) MB",line)
            if m:
                out['memory'].append([t,int(m[2]),int(m[1]),int(m[3])])
            m = re.search(r'streaming pressure:.*?\blevel=(\d+)',line)
            if m:
                out['pressure'].append([t,int(m[1])])
            m = re.search(r'title present intervals raw end_unix_us=(\d+) samples_us=\[([\d, ]+)\]',line)
            if m:
                out['raw'].append([int(m[1]),[int(x) for x in m[2].split(',') if x.strip()]])
    return out

def report(path):
    n = native(path)
    mem=n['memory']
    return dict(source=str(path),windows=len(n['windows']),last_window=n['windows'][-1:],
                memory_samples=len(mem),memory_period_s=round(statistics.median(b[0]-a[0] for a,b in zip(mem,mem[1:])),3) if len(mem)>1 else None,
                minimum_headroom_MB=min((b-u for _,u,b,_ in mem),default=None),
                raw_intervals=sum(len(d) for _,d in n['raw']),pressure=n['pressure'],features=n['features'])

def presents(path, pid, freq, chain=None):
    groups={}
    with path.open(encoding='utf-8-sig',newline='') as f:
        for row in csv.DictReader(f):
            r={k.lower():v for k,v in row.items()}
            if int(r['processid']) != pid:
                continue
            key=r['swapchainaddress'].lower()
            groups.setdefault(key,[]).append(r)
    if chain is None:
        check(len(groups)==1,f'Selecione swapchain no sync.json: {[(k,len(v)) for k,v in groups.items()]}')
        chain=next(iter(groups))
    rows=groups[chain.lower()]
    out=[]
    for r in rows:
        q=int(r['qpctime'])/freq
        d=float(r['msbetweenpresents'])
        if not out and d==0:
            continue
        check(0<d<60000 and (not out or q>out[-1][0]),'Intervalo ou QPC inválido')
        check(r['dropped'] in ('0','1'),'ETW sem classificação de exibição')
        if out:
            check(abs((q-out[-1][0])*1000-d)<0.5,'Descontinuidade QPC / msBetweenPresents')
        out.append((q,d,int(r['dropped'])))
    return out

def stats(rows):
    ms=[r[1] for r in rows]
    if not ms:
        return {}
    ordered=sorted(ms, reverse=True)
    k=math.ceil(len(ms)*.01)
    spikes=[x>max(50,2*statistics.median(ms[max(i-30,0):i])) if i>=10 else x>100 for i,x in enumerate(ms)]
    return dict(n=len(ms),fps=1000/statistics.mean(ms),low=1000/statistics.mean(ordered[:k]),
                p99=ordered[math.floor(.01*len(ms))],maximum=ordered[0],dropped=sum(r[2] for r in rows),
                stutters=sum(v and (i==0 or not spikes[i-1]) for i,v in enumerate(spikes)))

def latest(data,t,age):
    i=bisect_right(data,t,key=lambda r:r[0])-1
    return data[i][1:] if i>=0 and t-data[i][0]<=age else None

if __name__=='__main__':
    import sys
    save(ROOT/'reports'/'historical.json', [report(Path(x)) for x in sys.argv[1:]])


