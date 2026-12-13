from seed import train,identity,control,lab,read
from collections import Counter
table={k:(stage,h) for k,stage,h in (row.split() for row in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines())}
first={k:(k,0) for k in table}
for k in (control/'cache/pipelines/quad-pipelines.txt').read_text().splitlines():first[identity(k,True)]=(k,1)
r4={first[k] for k in (control/'cache/pipelines/first-use-v1.txt').read_text().splitlines()[1:] if k in first}
for run in [2,3,4,5]:
 if run==5:slow={(x['key'],0) for x in read(lab/'evidence/s3-cold32.json')['sample']['worst_create']}
 else:slow={(x['key'],x['quad'])for x in read(lab/f'evidence/costs{run}.json') if x['frame']<2**60 and x['blocked']>=500000}
 known=set(train(run))|r4|{(k,0)for k,(kind,h)in table.items()if kind=='C'}
 missing=slow-known
 print('holdout',run,len(slow),len(missing))
 for mode,proj in [('pair',lambda h:h),('ps',lambda h:h.split(',')[-1]),('vs',lambda h:h.split(',')[0])]:
  seen=Counter(proj(table[k][1])for k,q in known if k in table and table[k][0]=='G')
  extra={(k,0)for k,(kind,h)in table.items()if kind=='G' and proj(h)in seen}-known
  print(mode,len(extra),len(extra&missing),len({(k,q)for k,q in missing if (k,0)in extra}))
 print('missing types',Counter((table.get(k,['?'])[0],q) for k,q in missing))
