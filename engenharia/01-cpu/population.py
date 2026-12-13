from trace import *
A=Path('../auditoria-32-20261212')
def read(p):return list(csv.DictReader((A/(p+'.csv')).open(encoding='utf-8-sig')))
ids='B UI2 UIW U I'.split()
B=[x for x in read('blocos') if x['n'] in ids and x['clean']=='True']
assert len(B)==138
for id in ids:
 log=lines(A/id/'play.err')
 sets=[(ts(l),list(map(float,m.groups()))) for l in log if (m:=re.search(r'over (\d+) frames: (\d+) fills noted; lists built (\d+) of transient tables, (\d+) of persistent ones \((\d+) entries, (\d+) of them views.*?; (\d+) standing lists taken again .*?, (\d+) with their entries.*?, (\d+) with their buffer objects',l))]
 ways=[(ts(l),list(map(float,m.groups()))) for l in log if (m:=re.search(r'over (\d+) frames: (\d+) of bytes of the fed heap, no view made.*?made as views: (\d+) typed, (\d+) unordered, (\d+) outside',l))]
 for b in B:
  if b['n']!=id:continue
  for data,names in [(sets,'table_frames fills transient persistent entries byte_views retaken emptied opened'),(ways,'ways_frames direct typed unordered outside')]:
   t,x=min(data,key=lambda t:abs(t[0]-int(b['end'])))
   assert abs(t-int(b['end']))<2000000,(t,b['end'])
   b.update(zip(names.split(),x))
  b['placed']=sum(b[k] for k in 'direct typed unordered outside'.split())
with open('evidence/population.csv','w',newline='') as out:
 w=csv.DictWriter(out,list(B[0]));w.writeheader();w.writerows(B)
def calc(bs):
 n=sum(int(b['frames']) for b in bs);s=sum(float(b['s']) for b in bs)
 return dict(n=n,blocks=len(bs),fps=n/s,ms=s*1000/n,**{k:sum(float(b[k])*int(b['frames']) for b in bs)/n for k in 'ns gfx gap copy exe draw entries fills transient persistent placed typed unordered retaken emptied opened'.split()})
out={k:calc([b for b in B if b['n']==k]) for k in ids}
out.update(all=calc(B),low=calc([b for b in B if float(b['ns'])<5]),high=calc([b for b in B if float(b['ns'])>=5]),spread={k:stats(float(b[k]) for b in B) for k in 'entries placed fills'.split()})
assert out['all']['n']==19200
print(out['all'],out['spread'])
Path('evidence/population.json').write_text(json.dumps(out,indent=2))
