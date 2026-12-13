"""Sensitivity only. Keep 256 physical records per lane for both protocol strides."""
import csv,statistics as st,collections,sys
from pathlib import Path
if '--generate' in sys.argv:
 s=Path('temp/driver.rs').read_text('utf8')
 for before,after in [
 ('(k & 16383)','(k & 255) * self.record_step'),
 ("struct Scene<'a> {","struct Scene<'a> { record_step:usize,"),
 ('for workers in [1, 3] {','for record_step in [1,64] { let workers=3;'),
 ('for ratio in [32, 128] {','for ratio in [32] {'),
 ('let scene = Scene {','let scene = Scene { record_step,'),
 ('session,workers,stride','record_step,session,workers,stride'),
 ('{id},{workers},{stride}','{record_step},{id},{workers},{stride}')]:
  assert s.count(before)==1,before
  s=s.replace(before,after)
 Path('temp/stride.rs').write_text(s,'utf8')
 sys.exit()
base={tuple(row[k] for k in ['session','stride','unique','variant']):row for row in csv.DictReader(open('evidence/pairs.csv')) if row['ratio']=='32' and row['workers']=='3'}
groups=collections.defaultdict(list)
for row in csv.DictReader(open('evidence/stride.csv')):
 key=tuple(row[k] for k in ['session','stride','unique','variant'])
 assert row['updates']==base[key]['updates'] and row['distinct_drain']==base[key]['distinct_drain']
 groups[row['record_step'],*key].append(row)
assert len(groups)==64
with open('evidence/stride-summary.csv','w',newline='') as f:
 w=csv.writer(f);w.writerow('record_step session stride unique variant delta50 wins a50 a95 a99 amax b50 b95 b99 bmax'.split())
 for key,g in sorted(groups.items()):
  assert len(g)==16 and sum(int(r['order']) for r in g)==8
  d=[float(r['a_us'])-float(r['b_us']) for r in g]
  values=[]
  for side in ('a_us','b_us'):
   v=[float(r[side]) for r in g]
   values.extend([st.median(v),max(v),max(v),max(v)])
  w.writerow([*key,round(st.median(d),3),sum(x>0 for x in d),*values])
  if key[-1]=='both':print(*key,round(st.median(d),2),sum(x>0 for x in d))
