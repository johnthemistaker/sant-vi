import csv, pathlib, json, statistics as st, sys, collections, random
p=pathlib.Path(sys.argv[1])
groups=collections.defaultdict(dict)
with p.open(encoding='utf-8-sig') as f:
    for row in csv.DictReader(f):
        key=(row.get('scope','planejar_e_emitir'),row['case'],int(row['n']))
        groups[key].setdefault(row['arm'],{})[int(row['rep'])]=row
output=[]
rng=random.Random(602)
for (scope,case,n),arms in groups.items():
    a=arms.get('original',{});b=arms.get('candidata',{})
    rounds=sorted(a.keys()&b.keys())
    if not rounds:continue
    field='ns_per_batch' if 'ns_per_batch' in a[rounds[0]] else 'ns_per_table'
    keys=('digest','spans','batches')
    assert all(all(a[i].get(k)==b[i].get(k) for k in keys) for i in rounds)
    old=[float(a[i][field]) for i in rounds]
    new=[float(b[i][field]) for i in rounds]
    change=[(1-y/x)*100 for x,y in zip(old,new)]
    q=sorted(st.median(rng.choices(change,k=len(change))) for _ in range(2000))
    output.append(dict(scope=scope,case=case,n=n,pairs=len(rounds),old=st.median(old),new=st.median(new),
                       improvement=st.median(change),ci95=[q[50],q[1949]],old_range=[min(old),max(old)],
                       new_range=[min(new),max(new)],equivalent=True))
print(json.dumps(output,indent=2))

