"""Offline reader of a finished Trace session. No driver API."""
from pathlib import Path
import argparse,json,re,collections
def collect(logs):
 text=re.sub(r'\x1b\[[0-9;]*m','',(logs/'play.err').read_text(encoding='utf8',errors='replace'))
 first={};builds=collections.defaultdict(list);submits=[]
 for line in text.splitlines():
  data=dict(re.findall(r'([\w_]+)=([^ ]+)',line))
  if 'S31 first demand' in line:first.setdefault(data['key'],data)
  if 'S3 create key=' in line:builds[data['key']].append(data)
  if 'S31 submit us' in line:submits.append(data)
 freq={};dur=collections.Counter();samples=collections.Counter();maximum=collections.Counter();drop=0
 with (logs/'timeline.tsv').open('rb') as f:
  assert next(f).startswith(b'event\tframe')
  for row in f:
   if not row.endswith(b'\n') or row.count(b'\t')!=13:raise ValueError('partial row')
   if not row.endswith(b'\t0\n'):drop=max(drop,int(row.rsplit(b'\t',1)[1]))
   if not row.startswith((b'gpu_zone\t',b'frequency\t')):continue
   r=row.split(b'\t')
   if r[0]==b'frequency':
    q,hz=map(int,r[7:9])
    if hz:
     assert freq.setdefault(q,hz)==hz
   elif 31<=int(r[9])<=33:
    n=(int(r[1]),int(r[8]),int(r[9]))
    dt=int(r[11])-int(r[10])
    if dt<0:raise ValueError('negative GPU time')
    dur[n]+=dt;samples[n]+=1;maximum[n]=max(maximum[n],dt)
 return dict(dropped=drop,frequency=freq,pass_frames=[dict(frame=k[0],queue=k[1],code=k[2],ms=v*1000/freq[k[1]],stretches=samples[k],longest=maximum[k]*1000/freq[k[1]]) for k,v in sorted(dur.items())],demand=[dict(probe=d,creations=builds.get(k,[])) for k,d in first.items()],submit=submits)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('logs',type=Path);args=p.parse_args()
 assert (args.logs/'exit.json').is_file()
 result=collect(args.logs)
 print(json.dumps(result))
