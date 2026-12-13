import csv,statistics as st,collections,math
from pathlib import Path
groups=collections.defaultdict(list)
deltas=collections.defaultdict(set)
n=0
for row in csv.DictReader(open('evidence/cross.csv')):
 k=tuple(row[f] for f in ('session','workers','stride','unique','ratio','variant'))
 id,w,s,c,r,t=k
 assert id in ('s3-rua','s3-diag') and w in ('1','3') and s in ('1','64') and c in ('48','3072') and r in ('32','128') and t in ('AA','fold','bits','both')
 assert int(row['order'])==(int(row['pair'])+['AA','bits','fold','both'].index(t))%2
 groups[k].append(row);n+=1
 deltas[id,c,r].add((row['updates'],row['distinct_drain']))
assert all(len(v)==1 for v in deltas.values()) and len(groups)==128 and n==2048
out=[]
for k,rows in sorted(groups.items()):
 assert [int(r['pair']) for r in rows]==list(range(1,17))
 a=[float(r['a_us']) for r in rows];b=[float(r['b_us']) for r in rows]
 d=[x-y for x,y in zip(a,b)]
 q=lambda v,p:sorted(v)[math.ceil(len(v)*p)-1]
 def stats(v):return [round(f,3) for f in [st.median(v),q(v,.95),q(v,.99),max(v)]]
 out.append([*k,rows[0]['updates'],rows[0]['distinct_drain'],*stats(a),*stats(b),*stats(d),round(min(d),3),round(st.median(abs(x-st.median(d)) for x in d),3),sum(x>0 for x in d)])
with open('evidence/pairs.csv','w',newline='') as f:
 writer=csv.writer(f);writer.writerow('session workers stride unique ratio variant updates distinct_drain a50 a95 a99 amax b50 b95 b99 bmax delta50 delta95 delta99 dmax dmin dmad wins'.split());writer.writerows(out)
print(n,'pairs',len(groups),'groups')
for x in out:
 if x[1]=='3' and x[4]=='32':
  print(*x[:4],x[5],x[16],x[-1])
