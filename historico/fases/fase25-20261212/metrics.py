from training import *
from statistics import median
e=root/'evidence'
def log(name):
 return sorted((root/'logs').glob(name+'-*.log'))[-1].read_text('utf8',errors='replace').splitlines()
def summary(seq,keys):
 return {k:[min(x[k] for x in seq),median(x[k] for x in seq),max(x[k] for x in seq)] for k in keys}
def fields(line):
 def val(s):return int(s) if s.isdigit() else s
 return {k:val(v) for k,v in re.findall(r'(\w+)=([^ \r\n]+)',line)}
def group(data,keys,metrics,quiet=False):
 groups=collections.defaultdict(list)
 for r in data:groups['/'.join(str(r[k]) for k in keys)].append(r)
 result={}
 for k,seq in sorted(groups.items()):
  result[k]=summary(seq,metrics)
  if not quiet:print(k,len(seq),*(v[1] for v in result[k].values()))
 return result
def cpu(name):
 r=[json.loads(l[l.index('{"suite":'):]) for l in log(name) if '{"suite":' in l]
 out={}
 for s in sorted(set(x['suite'] for x in r)):
  for case in sorted(set(x['case'] for x in r if x['suite']==s)):
   seq=sorted([x for x in r if x['suite']==s and x['case']==case],key=lambda x:x['rep'])
   a,b=[[x for x in seq if x.get('enabled',x.get('fifo'))==m] for m in (False,True)]
   assert len(a)==len(b)==12
   for x,y in zip(a,b):assert x.get('hash')==y.get('hash')
   for key in (['returns_ns','complete_ns','finish_p95_ns'] if s=='fifo' else ['ns']):
    def unit(x):return x[key]/x.get('iterations',1)/1000
    u,v=map(lambda z:median(map(unit,z)),[a,b])
    n=s+'/'+case+'/'+key
    out[n]=dict(arms_us=[list(map(unit,x)) for x in [a,b]],median_us=[u,v],pct=100*(v-u)/u,wins=sum(unit(y)<unit(x) for x,y in zip(a,b)))
    print(n,round(u,3),round(v,3),round(out[n]['pct'],2),out[n]['wins'])
 dump(name+'-cpu.json',out)
def pso(label):
 r=[json.loads(l) for l in (e/label/'pairs.jsonl').read_text().splitlines()]
 summary={}
 for mode in sorted(set(x['mode'] for x in r)):
  items=[x for x in r if x['mode']==mode]
  for x in items:assert x['A']['hash']==x['B']['hash']
  assert len(items)==6
  summary[mode]={}
  for name in ['wait_us','submit_us','fence_us','p99','driver_us','front_us','work_us','calls','local2','shared2','wall_ms']:
   u,v=[median(x[k][name] for x in items) for k in 'AB']
   summary[mode][name]=[u,v,sum(x['B'][name]<x['A'][name] for x in items)]
  print(mode,*(str(summary[mode][key]) for key in ('wait_us','submit_us','p99','work_us','local2','shared2')))
 dump(label+'-result.json',summary)
def mem():
 r=collections.defaultdict(list)
 for l in log('mem25'):
  if l.startswith('CASE '):arm=fields(l)|dict(rep=int(l.split()[1]))
  if l.startswith('TEX '):fmt=fields(l)['fmt']
  if l.split(' ')[0] in ['TEX','TEX_RETURN','GEOM_PACK','TILE_SPARE','GEOM','MIX']:
   info=arm|fields(l)
   if l.startswith('TEX_RETURN'):info.update(fmt=fmt)
   r[l.split()[0]].append(info)
 assert len(r['GEOM'])==48 and len(r['TEX'])==24
 assert all(x['verified']==80<<20 and x['va_same']=='true' for x in r['GEOM'])
 out={}
 for stage,keys,cols in [('TEX','arm fmt','local0 local1 placement_us copy_readback_us'),('TEX_RETURN','arm fmt','local reserved_peak reserved_tail total_us'),('GEOM_PACK','packed','reserved local total_us placement_us'),('TILE_SPARE','adaptive','take_us total_us local'),('MIX','card tile move chunk','cap local shared allocation_us elapsed_us move_us'),('GEOM','card tile move chunk','before after moved us')]:
  print(stage,cols)
  out[stage]=group(r[stage],keys.split(),cols.split())
 dump('memory-ab.json',out)
def scratch():
 r=[fields(l) for l in log('hint25') if l.startswith('SCRATCH ')]
 if len(r)==72:
  out=group(r,['enabled','cycle'],['reserved','local','allocated','record_us','fence_us','verified'])
  dump('scratch-ab.json',out)
def recurrence():
 def names(path):return {k.parent.name+k.name for k in (path/'blobs').glob('*/*')}
 base=names(store)
 assert len(base)==3736
 prior={k:names(next((ab.parent/'sessoes').glob('20261212-'+k+'-*'))/'cache/pipelines')-base for k in ['000346','001033','001613']}
 obs=[p for p in json.loads((e/'observations09.json').read_text()) if 2518<=p['start_frame']<=7755 and p['elapsed_us']>=100000]
 for p in obs:p['also_new']=[k for k,v in prior.items() if p['blob'] in v]
 dump('recurrence.json',obs)
 print('Prior unique new blobs',list(map(len,prior.values())),collections.Counter((p['source'],len(p['also_new'])) for p in obs))
if __name__=='__main__':
 cpu('suites25')
 pso('psos1')
 mem()
 recurrence()
 scratch()
 if (e/'hints1/pairs.jsonl').exists():pso('hints1')
