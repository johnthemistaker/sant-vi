"""Check the linked PSOs and only a bounded partial segment, never use it as a seed."""
from verify_seed import *
from routes import score
from readgame import plain as text,ts,analyze
def proof(name='s3-confirm40',strict=True):
 x=ssd/'sessoes'/name;cfg=read(x/'logs/config.json')
 check(cfg['sha256']==read(lab/'evidence/audit.json')['sha256'],'binary')
 route=Path(cfg['env']['LARP_S3_PLAN']).parent.name=='ee54fe9-route'
 active=read(lab/'evidence'/('plan-route.json' if route else 'final-plan.json'))
 check(sha(Path(cfg['env']['LARP_S3_PLAN']))==active['sha256'],'plan')
 end=read(x/'logs/exit.json')
 check(end['before']==end['after']==w.drs() and end['reason']=='close','drs')
 events=text(x/'logs/events.log')
 lines=text(x/'logs/play.err')
 menu=next(l for l in lines if 'the title gets its input' in l)
 doc=read(lab/'evidence/final-plan.json')
 keys=doc['verify']+list(read(lab/'evidence/runtime-proof.json')['workshop'])
 check(len(set(keys))==8,'keys')
 if route:keys+=active['verify']
 rows={}
 for k in keys:
  hits=[l for l in lines if 'S3 create key='+k in l]
  waits=[l for l in lines if 'S3 wait key='+k in l and ts(l)>ts(menu)]
  check((len(hits)==1 or not strict and not hits) and all(ts(l)<ts(menu) and 'ready=true' in l and 'rejected=0' in l and 'ahead=true' in l for l in hits),k)
  rows[k]=dict(create=hits,wait=waits)
 return dict(name=name,menu=menu,keys=rows,full_trace=cfg['env'].get('LARP_TIMELINE_V2')=='1',complete=any(x.endswith('sample_end') for x in events))
if __name__=='__main__':
 guard()
 x=ssd/'sessoes/s3-confirm40'
 try:seed_ok(x)
 except RuntimeError as ex:check(str(ex)=='incomplete',ex)
 else:raise AssertionError('incomplete should be rejected')
 p=proof()
 check(not p['complete'] and p['full_trace'],'status')
 events=text(x/'logs/events.log')
 assert any(l.endswith('street_limit') for l in events)
 r=score(x.name,52,92,'parcial')
 lines=text(x/'logs/play.err')
 ev=[l for l in events if ' capture ' in l]
 lo=ts(ev[51]);hi=ts(ev[91])
 p['partial']=r
 p['waits']=[l for l in lines if 'S3 wait key=' in l and lo<=ts(l)<=hi]
 p['clock']=[l for l in lines if 'frame interval: asked' in l]
 p['menu_s']=ts(p['menu'])-next(ts(l) for l in events if ' pid=' in l)
 p['tail_excluded_from']=93
 p['start_snapshot']=sha(x/'inicio.json')
 p['accepted_seed']=False
 for k,v in p['keys'].items():print(k, re.search(r'\bus=(\d+)',v['create'][0])[1],len(v['wait']))
 print('PARTIAL',*(r[k] for k in ('frames','seconds','fps','p95','p99','worst','gt100','local_median','local_peak','margin','samples','streamed_texture_range')),len(p['waits']),p['menu_s'])
 (lab/'evidence/confirm40-partial.json').write_text(json.dumps(p,indent=2))

