import json, math,sys,itertools,statistics as st,csv
from pathlib import Path
root=Path(__file__).resolve().parent/'evidence'
metrics=['wait_us','demand_us','submit_us','fence_us','end_us','create_us','barrier_us','init_us','p50','p95','p99','max','work_us','driver_us','front_us','cpu_ms','peakws','peakcommit','local_peak','shared_peak','blob_bytes','calls','made','loaded','passed','before','repeated_ns','wall_ms','tail4','over50']
def stats(tag):
    out=root/tag
    rows=list(map(json.loads,(out/'pairs.jsonl').read_text().splitlines()))
    for row in rows:
        assert row['A']['hash']==row['B']['hash']
        for k in 'AB':
            x=row[k]
            x['local_peak']=max(x['local'+str(i)] for i in range(4))
            x['shared_peak']=max(x['shared'+str(i)] for i in range(4))
            x['over50']=sum(m>=50000 for m in x['order'])
            x['tail4']=max(sum(x['order'][pos:pos+4]) for pos in range(0,len(x['order']),4))
    result={}
    for scenario in sorted({x['scenario'] for x in rows}):
        r=[x for x in rows if x['scenario']==scenario]
        assert abs(sum(x['sequence']=='AB' for x in r)-len(r)/2)<=0.5
        summary={}
        for m in metrics:
            d={}
            for arm in 'AB':
                v=[row[arm][m] for row in r]
                med=st.median(v)
                d[arm]=dict(med=med,mad=st.median(abs(x-med) for x in v),min=min(v),max=max(v),raw=v)
            diffs=[a-b for a,b in zip(d['A']['raw'],d['B']['raw'])]
            d['delta_median']=st.median(diffs)
            d['wins']=sum(x>0 for x in diffs)
            d['count']=len(r)
            d['by_order']={k:st.median(x for x,y in zip(diffs,r) if y['sequence']==k) for k in ['AB','BA'] if any(y['sequence']==k for y in r)}
            if d['A']['med']>0:d['change_pct']=100*(d['B']['med']/d['A']['med']-1)
            summary[m]=d
        result[scenario]=summary
        print(scenario,len(r))
        for m in ['wait_us','submit_us','p95','p99','work_us','cpu_ms','tail4','over50']:
            d=summary[m]
            print(m,*(str(round(d[t]['med'],2))+'+-'+str(round(d[t]['mad'],2)) for t in 'AB'),d['wins'],round(d.get('change_pct',0),2))
    (out/'stats.json').write_text(json.dumps(result,indent=1))
    with (out/'pairs.csv').open('w',newline='') as f:
        w=csv.writer(f)
        w.writerow(['scenario','id','sequence','arm',*metrics,'hash'])
        for row in rows:
            for arm in 'AB':
                w.writerow([row['scenario'],row['id'],row['sequence'],arm,*[row[arm][m] for m in metrics],row[arm]['hash']])
if __name__=='__main__':stats(sys.argv[1])

