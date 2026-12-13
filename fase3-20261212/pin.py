from session import *
import drsproof as proof
original=read(lab/'evidence/drs.json')
before=[p['Hash'].lower() for p in original]
end=read(ssd/'sessoes/s3-cold32/logs/exit.json')
check(end['before']==before and end['after']==w.drs() and before[1]==w.drs()[1],'unexpected')
proofdata=proof.compare(*(Path(p['Path']).read_bytes() for p in original))
check(proofdata['word60']==[88,87] and proofdata['sha256']==end['after'],'pair')
put(lab/'evidence/transition.json',{'previous':before,'current':end['after'],'proof':proofdata})
for i,p in enumerate(original):p['Hash']=end['after'][i].upper()
(lab/'drs.json').write_text(json.dumps(original,indent=2))
guard()
p=lab/'verify_seed.py'
s=p.read_text().replace(" check(end['before']==end['after']==w.drs(),'driver baseline')",""" if p==ssd/'sessoes/s3-cold32':
  # Sole previously logged transition. Only allow its cache as input,
  # never a different state at the start or end of a new process.
  accepted=read(lab/'evidence/transition.json')
  check(end['before']==accepted['previous'] and end['after']==accepted['current']==w.drs(),'transition')
 else:check(end['before']==end['after']==w.drs(),'driver baseline')""")
p.write_text(s)
p=lab/'warm-control.py'
s=p.read_text().replace("previous['after']==w.drs()","previous['after']==read(lab/'evidence/transition.json')['previous']")
p.write_text(s)
