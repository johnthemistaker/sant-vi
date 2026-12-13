from percurso import *
from collections import defaultdict
def diagnosis(n):
 logs=runs/n/'logs'
 events=[json.loads(l) for l in (logs/'route.jsonl').read_text().splitlines()]
 groups=defaultdict(list)
 for x in events:
  if x['event']=='scene':groups[x['step']].append(x)
 print('step, capture, strongest local ref, displacement, weak frames, nearest approach from all tapes')
 refs=[(name,j,describe(gray(path(name,j)))) for name,stop in [(ref,40),('s3-rua2',33),('s3-confirm40',47)] for j in range(1,stop+1,2)]
 for k,entries in groups.items():
  v=max(entries,key=lambda x:x['score'])
  i=entries[-1]['image']
  g=describe(gray(logs/('rua%04d.jpg'%i)))
  score,j,id=max((match(g,f),j,name) for name,j,f in refs)
  print(k,i,v['ref'],round(v['score']),round(v['dx']),sum(r['score']<8 for r in entries), id,j,score)
if __name__=='__main__':diagnosis(sys.argv[1])
