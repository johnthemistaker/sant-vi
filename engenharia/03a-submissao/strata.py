"""Compare at common previous count, group count and command volume, without replacement."""
from history import *
def sample(s):
    rows=[{k:float(v) for k,v in r.items()} for r in read(root/f'evidence/{s}.csv')]
    main=[x for x in rows if x['primary']]
    controls=co.defaultdict(list);pairs=[]
    for x in main:
        if not x['gap']:controls[x['prev'],x['groups']].append(x)
    for x in main:
        if not x['gap'] or x['calls']<1:continue
        pool=controls[x['prev'],x['groups']]
        y=min(pool,key=lambda z:abs(x['calls']-z['calls']),default=None)
        if y and abs(x['calls']-y['calls'])<=.05*x['calls']:
            pairs.append((x,y));pool.remove(y)
    metrics=('calls','prev_us','post_us','started_by_signal','final_by_signal','done_by_signal',
             'last_initial_to_execute','first_send','thin_us','last_done_us')
    def group(a):
        if not a:return {}
        return dict(n=len(a),post_gt5ms=sum(x['post_us']>5000 for x in a),metrics={m:stats(x[m] for x in a) for m in metrics},
            unfinished_start=sum(x['started_by_execute']<x['count'] for x in a),
            near_entry_100us=sum(abs(x['last_initial_to_execute'])<=100 for x in a),
            all_translated_at_signal=sum(x['done_by_signal']==x['count'] for x in a))
    out={'all':len(rows),'primary':len(main),'matched':len(pairs),'medians_of_paired_differences':{
        m:st.median(x[m]-y[m] for x,y in pairs) for m in metrics}}
    for gap in (0,1):
        a=[x for x in main if x['gap']==gap]
        out[f'primary{gap}']=group(a)
        out[f'matched{gap}']=group([p[1-gap] for p in pairs])
        out[f'others{gap}']=group([x for x in rows if not x['primary'] and x['gap']==gap])
        out[f'long{gap}']=group([x for x in a if x['post_us']>5000])
    with (root/f'evidence/{s}-matched.csv').open('w',newline='') as f:
        w=csv.writer(f);w.writerow(['gap_call','no_gap_call','relative_calls_diff'])
        for x,y in pairs:w.writerow([int(x['call']),int(y['call']),abs(x['calls']-y['calls'])/x['calls']])
    return out
out={s:sample(s) for s in ('s3-rua','s3-diag')}
for s,r in out.items():
    print(s,r['matched'],r['medians_of_paired_differences'])
    for k in ['primary1','primary0','others1','others0','long0']:
        g=r[k]
        print(k,{a:b for a,b in g.items() if a!='metrics'},g['metrics']['post_us']['median'])
(root/'evidence/strata.json').write_text(json.dumps(out,indent=2))
