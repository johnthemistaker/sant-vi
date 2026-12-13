from producer import lines,ts,stats,Path,re,csv,json
data=list(csv.DictReader(open('../01-cpu/evidence/population.csv')))
assert len(data)==138
for n in 'B UI2 UIW U I'.split():
 samples=[]
 for l in lines(Path('../auditoria-32-20261212')/n/'play.err'):
  if "frame in the layer" not in l:continue
  match=re.search(r'per frame over (\d+) frames: .*?ExecuteCommandLists ([\d.]+) .*?blocking waits for a frame event ([\d.]+) .*?a frame slept, ([\d.]+) ms',l)
  if match:samples.append((ts(l),match))
 for row in data:
  if row['n']!=n:continue
  t,m=min(samples,key=lambda p:abs(p[0]-int(row['end'])))
  assert abs(t-int(row['end']))<2_000_000 and int(m[1])==int(row['frames']) and abs(float(m[2])-float(row['exe']))<.011
  row.update(frame_event_ms=float(m[3]),slept_ms=float(m[4]))
out={}
for name,subset in [('all',data),('ns>=5',[r for r in data if float(r['ns'])>=5]),('ns<5',[r for r in data if float(r['ns'])<5])]:
 count=sum(int(r['frames']) for r in subset)
 out[name]=dict(blocks=len(subset),frames=count,**{k:sum(int(r['frames'])*float(r[k]) for r in subset)/count for k in ['frame_event_ms','slept_ms','ns','exe']},block_wait=stats(r['frame_event_ms'] for r in subset))
out['outliers']=[{k:r[k] for k in ['n','i','local','frames','draw','fps','frame_event_ms','ns','gfx','exe','maxms']} for r in data if r['frame_event_ms']>1]
rest=[r for r in data if r['frame_event_ms']<=1]
out['sensitivity']=dict(blocks=len(rest),**{k:sum(int(r['frames'])*float(r[k]) for r in rest)/sum(int(r['frames']) for r in rest) for k in ['frame_event_ms','ns']})
print(out['outliers'],out['sensitivity'])
Path('evidence/blocking.json').write_text(json.dumps(out,indent=2))
