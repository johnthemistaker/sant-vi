from feed_report import analyse
import json
from pathlib import Path
x=analyse(Path('logs/probe.log').read_text('utf8').splitlines())
assert x['blocks']==2 and x['totals']['frames']==2
for key,us,miss in [('zero',500,1),('named',300,2)]:
 row=x['cohorts'][key]
 assert row['hits']==1 and row['misses']==miss and row['missing_us']==120
 assert sum(row[k] for k in 'pre drain tail prep error'.split())==us
assert x['heaps'][1]==dict(marks=7,drains=3,distinct_sum=5,frame_sum=4)
assert x['heaps'][2]==dict(marks=1,drains=2,distinct_sum=1,frame_sum=1)
Path('evidence/probe.json').write_text(json.dumps(x,indent=2))
print('Real log format, missing link, zero, named, frame boundaries and two heap identities checked.')
