"""Aggregate the optional S01 log, without starting a session or reading a live cache."""
from pathlib import Path
import re,sys,json,collections
keys='frames hits unknown pre drain tail prep error before_last_close closed_to_enter pending promoted stolen slept thin made_ns attempts_approx contended slot_marks slot_distinct'.split()
def analyse(lines):
 totals=collections.Counter();n=0
 for l in lines:
  if 'S01 graphics gap us' not in l:continue
  l=re.sub(r'\x1b\[[0-9;]*m','',l)
  fields={k:int(float(v)) for k,v in re.findall(r'\b([a-z_]+)=([0-9]+(?:\.[0-9]+)?)',l) if k in keys}
  if set(keys)!=set(fields) or fields['frames']<=0:raise ValueError('incomplete S01 block')
  n+=1;totals.update(fields)
 if not n:raise ValueError('S01 not available')
 frames=totals['frames']
 known=sum(totals[k] for k in ('pre','drain','tail','prep','error'))
 if totals['before_last_close']+totals['closed_to_enter']>totals['pre']:raise ValueError('bad pre segmentation')
 return dict(blocks=n,raw=dict(totals),ms_frame={k:totals[k]/frames/1000 for k in ('unknown','pre','before_last_close','closed_to_enter','drain','tail','prep','error')},matched_fraction=known/(known+totals['unknown']) if known+totals['unknown'] else None,contended_thread_ms_frame=totals['made_ns']/frames/1e6,slot_marks_frame=totals['slot_marks']/frames,changed_slots_frame=totals['slot_distinct']/frames)
if __name__=='__main__':
 if len(sys.argv)==1:
  v=dict.fromkeys(keys,0)
  v.update(frames=10,hits=1,pre=1000,before_last_close=900,closed_to_enter=100,unknown=1000)
  line=lambda:'S01 graphics gap us '+ ' '.join(f'{k}={x}' for k,x in v.items())
  a=analyse([line(),line()])
  assert a['matched_fraction']==.5 and a['ms_frame']['pre']==.1
  v['pre']=0
  for bad in ([],['S01 graphics gap us frames=1'],[line()]):
   try:analyse(bad)
   except ValueError:continue
   raise AssertionError('accepted incomplete input')
  print('S01 synthetic parser checks passed')
 else:
  with open(sys.argv[1],encoding='utf-8',errors='replace') as f:print(json.dumps(analyse(f),indent=2))
