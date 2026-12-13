from trace import *
A=Path('../auditoria-32-20261212')
B=list(csv.DictReader(open('evidence/population.csv')))
for n in 'B UI2 UIW U I'.split():
 logs=lines(A/n/'play.err')
 samples=[(ts(l),m) for l in logs if (m:=re.search(r'per frame over (\d+) frames, from .*draws and dispatches recorded: ([\d. ]+); ExecuteCommandLists begun: ([\d. ]+)',l))]
 for r in B:
  if r['n']!=n:continue
  t,m=min(samples,key=lambda p:abs(p[0]-int(r['end'])))
  assert int(m[1])==int(r['frames']) and abs(t-int(r['end']))<2e6
  for key,raw in zip(('record','execute'),m.groups()[1:]):
   x=list(map(float,raw.split()))
   assert 0<len(x)<=48; x.extend([0.]*(48-len(x)))
   r[key]=x
def compare(group):
 out={}
 for k in ['record','execute']:
  series=[sum(int(r['frames'])*r[k][i] for r in group) for i in range(48)]
  out[k]=dict(series=[round(v/sum(int(r['frames']) for r in group),3) for v in series],after25=round(sum(series[25:])/sum(series),4),after34=round(sum(series[34:])/sum(series),4),after47=round(series[-1]/sum(series),4))
 return out
res={k:compare(g) for k,g in [('all',B),('ns>=5',[r for r in B if float(r['ns'])>=5]),('ns<5',[r for r in B if float(r['ns'])<5]),('8-10k ns>=5',[r for r in B if float(r['ns'])>=5 and 8000<=float(r['draw'])<10000]),('8-10k ns<5',[r for r in B if float(r['ns'])<5 and 8000<=float(r['draw'])<10000])] if g}
Path('evidence/cadence.json').write_text(json.dumps(res,indent=1))
for k,g in res.items():print(k,*[(v['after25'],v['after34'],v['after47']) for v in g.values()])

