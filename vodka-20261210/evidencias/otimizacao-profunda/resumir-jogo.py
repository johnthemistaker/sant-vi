"""Extract only host intervals inside the measured route from stock or candidate logs."""
import argparse,csv,datetime,json,pathlib,re,statistics
from math import ceil

ESC=re.compile(r'\x1b\[[0-?]*[ -/]*[@-~]')
HEAD=re.compile(r"(\d+(?:\.\d+)?) fps, \d+(?:\.\d+)? ms/frame \((\d+(?:\.\d+)?) ms preparing: .*?, (\d+) draws/frame; dropped per frame: (\d+)")
PRESENT=re.compile(r"times between presents over (\d+) frames: shortest ([\d.]+) ms, median ([\d.]+), 95th percentile ([\d.]+), 99th ([\d.]+), longest ([\d.]+)")
FG=re.compile(r"DLSS frame generation: running status=(\S+) presented_each=(\d+)")
STALL=re.compile(r'pipeline: stall on draw/dispatch ms=(\d+)')
RAW=re.compile(r'title present intervals raw end_unix_us=(\d+) samples_us=\[([\d, ]+)\]')
COST=re.compile(r'title present intervals export cost end_unix_us=(\d+) export_us=(\d+)')

def dt(t): return datetime.datetime.fromisoformat(t)
def show(xs,key):
    vals=[r[key] for r in xs]
    return dict(median=statistics.median(vals),min=min(vals),max=max(vals)) if vals else None

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('path',type=pathlib.Path)
    a.add_argument('--json',type=pathlib.Path)
    a.add_argument('--csv',type=pathlib.Path)
    a.add_argument('--intervals',type=pathlib.Path)
    args=a.parse_args()
    p=args.path
    raw=(p/'play.err').read_bytes().decode('utf-8',errors='replace')
    rows=[(i,ESC.sub('',l)) for i,l in enumerate(raw.splitlines(),1) if l.strip()]
    marks=[l.split(' ',1) for l in (p/'marcos.log').read_text(encoding='utf-8-sig').splitlines() if ' ' in l]
    start=next((dt(t) for t,m in marks if 'ETW iniciado' in m or 'amostra nativa do título iniciou' in m),None)
    end=next((dt(t) for t,m in marks if 'ETW concluído' in m or 'ETW sem intervalos' in m or
              'amostra nativa do título concluída' in m),None)
    if not start or not end:
        raise SystemExit(f'A roda {p.name} não completou janela cronometrada')
    spans=[]
    ready=first=None
    frame_counts=[]
    present=None
    fg=[]
    samples=[]
    export=[]
    begin_us=round(start.timestamp()*1e6)
    finish_us=round(end.timestamp()*1e6)
    for num,l in rows:
        if not l.startswith('202'):
            continue
        ts=dt(l.split(maxsplit=1)[0])
        first=first or ts
        if 'the title gets its input' in l:
            ready=ts
        if m:=FG.search(l):
            fg.append(dict(line=num,status=m[1],presented_each=int(m[2]),during=start<=ts<=end))
        if m:=PRESENT.search(l):
            present=(ts,num,m.groups())
        if (m:=STALL.search(l)) and start<=ts<=end:
            spans.append((max(start,ts-datetime.timedelta(milliseconds=int(m[1]))),ts))
        if m:=RAW.search(l):
            at=int(m[1])
            for span in reversed([int(v) for v in m[2].split(',')]):
                if at<=finish_us and at-span>=begin_us:
                    samples.append((at,span))
                at-=span
        if (m:=COST.search(l)) and begin_us<=int(m[1])<=finish_us:
            export.append(int(m[2]))
        if (m:=HEAD.search(l)) and present and abs((ts-present[0]).total_seconds())<.1:
            ps,num_ps,(n,_,p50,p95,p99,worst)=present
            arrival=ps
            # Only include complete host blocks. The time of the preceding block is its start.
            prior=frame_counts[-1]['time'] if frame_counts else ts
            frame_counts.append(dict(time=arrival,line=num,present_line=num_ps,n=int(n),fps=float(m[1]),
                prep=float(m[2]),draws=int(m[3]),drops=int(m[4]),p50=float(p50),p95=float(p95),
                p99=float(p99),worst=float(worst),qual=(prior>=start and arrival<=end)))
    complete=[r.copy() for r in frame_counts if r['qual']]
    for row in complete:
        row['time']=row['time'].isoformat()
    union=0
    last=start
    for lo,hi in sorted(spans):
        union+=max(0.0,(hi-max(last,lo)).total_seconds())
        last=max(last,hi)
    report=dict(run=str(p),duration_s=(end-start).total_seconds(),boot_to_input_s=(ready-first).total_seconds() if ready else None,
             blocks=len(complete),presents=sum(r['n'] for r in complete),fps=show(complete,'fps'),draws=show(complete,'draws'),
             prep=show(complete,'prep'),p95_windows=show(complete,'p95'),p99_windows=show(complete,'p99'),
             worst_hitch=max((r['worst'] for r in complete),default=None),pso_records=len(spans),pso_union_s=union,
             fg=fg,etw=(p/'presents.csv').is_file(),frames=complete)
    if samples:
        seq=sorted(us for _,us in samples)
        pct=lambda p: seq[ceil(len(seq)*p)-1]/1000
        n=ceil(len(seq)*.01)
        report['title_intervals']=dict(n=len(seq),fps=1e6/statistics.mean(seq),p50_ms=pct(.5),p95_ms=pct(.95),p99_ms=pct(.99),
                                      one_pct_low_fps=1e6/statistics.mean(seq[-n:]),
                                      title_hitches_50ms=sum(x>=50000 for x in seq),
                                      export_us_median=statistics.median(export) if export else None,
                                      export_us_max=max(export) if export else None)
    text=json.dumps(report,indent=2,ensure_ascii=False)+'\n'
    if args.json:
        args.json.write_text(text,encoding='utf-8')
    if args.csv and complete:
        with args.csv.open('w',encoding='utf-8',newline='') as f:
            w=csv.DictWriter(f,fieldnames=list(complete[0])); w.writeheader();w.writerows(complete)
    if args.intervals and samples:
        with args.intervals.open('w',encoding='utf-8',newline='') as f:
            w=csv.writer(f)
            w.writerow(['title_present_end_unix_us','title_interval_us'])
            w.writerows(sorted(samples))
    print(text,end='')

if __name__=='__main__':
    main()

