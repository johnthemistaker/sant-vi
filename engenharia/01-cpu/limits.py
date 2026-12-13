from trace import *
def get(id,k):
 return [dict((n,float(v)) for n,v in r.items()) for r in csv.DictReader(open('evidence/'+id+'-'+k+'.csv'))]
out={}
for id in ['s3-diag','s3-rua']:
 js=json.loads(Path('evidence/'+id+'-join.json').read_text())
 calls=get(id,'calls');gaps=get(id,'gaps')
 by={c['call']:c for c in calls}
 # Avoid charging repeated submissions to the same barrier or counting at frame edges.
 for valid in ('all','nonzero'):
  totals=collections.Counter();series=collections.defaultdict(list);seen=set()
  for g in sorted(gaps,key=lambda t:t['start']):
   if valid=='nonzero' and not g['list']:continue
   c=by.get(g['call'])
   if not c or c['lists']!=g['lists'] or c['begin']>g['start']:continue
   x=g['end']-g['gap_us'];y=g['start']
   if x>=y:continue
   x=max(x,c['begin']-100000)
   if y-x>100000:continue
   totals['gaps']+=1;totals['gap']+=y-x
   if g['call'] in seen:continue
   seen.add(g['call'])
   pre=max(0,c['begin']-x)
   exposed=max(0,min(y,c['end'])-max(x,c['begin']))
   overlap=max(0,min(y,c['end'],g['last_close_us'])-max(x,c['begin']))
   totals['pre']+=pre;totals['drain']+=exposed
   totals['pendingDrain']+=overlap
   if g['last_index']>0:totals['prefixCeiling']+=overlap
   if not c['pending']:totals['alreadyCompleteAtCheck']+=pre
   if g['last_close_us']<c['begin']:totals['translationFinishedBeforeCall']+=max(0,c['begin']-max(x,g['last_close_us']))
   series['pre_us'].append(pre);series['lists'].append(c['lists']);series['commands'].append(c['calls'])
  out[id+'-'+valid]=dict(calls=len(seen),matched=int(totals.pop('gaps')),per_frame={k:round(v/js['frames']/1000,5) for k,v in totals.items()},distributions={k:stats(v) for k,v in series.items()})
print({k:v['per_frame'] for k,v in out.items()})
p=json.loads(Path('evidence/population.json').read_text())['all']
out['arithmetic']={str(x):{'remaining_ms':p['ms']-x*p['ns'],'fps':1000/(p['ms']-x*p['ns'])} for x in [0,.1,.25,.5,.75,1]}
out['need30']=(p['ms']-1000/30)/p['ns']
out['need40']=(p['ms']-25)/p['ns']
Path('evidence/limits.json').write_text(json.dumps(out,indent=2))
