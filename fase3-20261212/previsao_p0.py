"""Chronological proxy. Only previous observed graphics creations can nominate a family.
The old 83510 metadata rows lack new additions. Report unknowns instead of treating them as hits."""
from pathlib import Path
import json,re,collections
root=Path(__file__).resolve().parent
sessions=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')
catalog={k:h for k,t,h in (l.split() for l in (root.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines()) if t=='G'}
sizes=collections.Counter(catalog.values())
history=set()
rows=[]
for tag in ('s3-diag','s3-rua','s3-rua2','s3-confirm40','s3-replay04','s3-replay07','s3-replay08'):
 path=sessions/tag/'logs'
 cfg=json.loads((path/'config.json').read_text(encoding='utf-8-sig'))
 plan=Path(cfg['env']['LARP_S3_PLAN'])
 pinned={(k,q=='1') for k,q in (l.split() for l in plan.read_text().splitlines()[1:])}
 text=(path/'play.err').read_text(encoding='utf8',errors='replace')
 obs={}
 for m in re.finditer(r'S3 create key=(\w+) base=(\w+) quad=(\w+) compute=false ahead=false us=(\d+).*?ready=true',text):
  key,base,quad,duration=m.groups()
  pair=(base,quad=='true')
  if int(duration)>=500000:obs[pair]=max(obs.get(pair,0),int(duration))
 learned={catalog[base] for base,quad in history if base in catalog}
 eligible={h for h in learned if sizes[h]<=8}
 found=[]
 for (base,q),us in obs.items():
  h=catalog.get(base)
  found.append(dict(base=base,quad=q,us=us,planned=(base,q) in pinned,seen=(base,q) in history,known=h is not None,size=sizes[h],family=h in learned,small=h in eligible))
 rows.append(dict(session=tag,observations=found))
 print(tag,len(found),'prior_exact',sum(i['seen'] for i in found),'prior_tuple',sum(i['family'] for i in found),'small',sum(i['small'] for i in found),'unknown',sum(not i['known'] for i in found))
 history.update(obs)
(root/'evidence/p0-temporal.json').write_text(json.dumps(rows,indent=1),encoding='utf8')
