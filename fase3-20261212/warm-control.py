from session import *
from trial import inputs
processcheck()
src=ssd/'sessoes/sant-control-02'
previous=read(src/'logs/exit.json')
check(previous['reason']=='close' and previous['before']==previous['after']==read(lab/'evidence/transition.json')['previous'],'control')
check('sample_end' in (src/'logs/events.log').read_text(),'sample')
base=ssd/'controle'
for it in read(f25/'AB/candidata/manifest.json')['files']:
 check(sha(base/it['name'])==it['sha256'].lower(),it['name'])
path=ssd/'sessoes/sant-control-warm'
mkdir(path);(path/'logs').mkdir();(path/'temp').mkdir()
print(inputs(src,path),flush=True)
sys.exit(run(path,base,'control',timeout=540))
