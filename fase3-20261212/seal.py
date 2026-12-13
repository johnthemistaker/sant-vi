"""Cross-check against the actual manual configuration and bench seed."""
from verify_seed import *
from matrix import capture
from confirm import proof
import subprocess
def verify():
 processcheck()
 release=ssd/'Jogar'
 m=read(release/'manifesto.json')
 name=m['perfil']
 check(re.fullmatch('s3-replay[0-9]{2}',name) and m['semente']=='s3-rua2','profile')
 reference=ssd/'sessoes'/name
 seed_ok(reference)
 valid=read(reference/'logs/route-result.json')
 check(valid['ok'] and [p[0] for p in valid['points']]==['caixa','palmeiras','NW3','pilares','curva'],'landmarks')
 route=read(lab/'evidence'/(name+'-route.json'))
 check(not route['discontinuities'] and route['drops']==0 and route['seconds']>65,'continuous segment')
 r=capture(name)
 period='25000' if r['fps_target']=='40' else '33333'
 check(r['clock']=={period:5} and not r['refused'] and not r['sample']['drops'],'frame check')
 # Separate instrumented evidence from this valid gameplay run.
 # The partial capture provides no game data, blobs or success marker.
 prior=proof()
 check(prior['full_trace'] and not prior['complete'] and not any(v['wait'] for v in prior['keys'].values()),'8 keys')
 check(read(reference/'inicio.json')==read(ssd/'sessoes/s3-confirm40/inicio.json'),'seed of diagnostic')
 state=ssd/'partida'
 manifest=read(release/'manifesto.json')
 check(manifest['revisao']==read(lab/'evidence/audit.json')['head'],'source')
 check({p.relative_to(release).as_posix():sha(p) for p in tree(release)}==read(lab/'evidence/sha256-release.json'),'release files')
 check(read(state/'inicio.json')==read(reference/'inicio.json'),'image differs')
 inv=read(state/'inicio.json')
 check(all(sha(state/k)==v[1] for k,v in inv.items()),'state')
 cfg=read(reference/'logs/config.json')
 result={'validation':r,'files':len(manifest['arquivos'])+1,'image':len(inv),'save':sum(k.startswith('data/')for k in inv),'cache':sum(k.startswith('cache/')for k in inv),'profile':{},'drs':w.drs()}
 for key in ('01','02','03'):
  d=read(lab/f'evidence/dry-{key}.json')
  check(d['args']==cfg['args'] and d['sha256']==cfg['sha256'],'exe args')
  env=d['env'].copy()
  if key=='03':
   check(env.pop('LARP_TIMELINE_V2')=='1' and Path(env.pop('LARP_TIMELINE_PATH')).is_relative_to(state/'sessoes'),'timeline')
  for k in ('LARP_DATA_DIR','LARP_CACHE_DIR','TEMP','TMP'):check(Path(env[k]).is_relative_to(state),'private dirs')
  for k in ('LARP_SHADER_REPLACE','LARP_DLSS_PATH','LARP_STREAMLINE_DIR','LARP_S3_PLAN'):check(Path(env[k]).is_relative_to(release),'package')
  check(sha(Path(env['LARP_S3_PLAN']))==read(lab/'evidence/plan-route.json')['sha256'],'plan')
  common=lambda e:{k:v for k,v in e.items() if k not in ('LARP_TIMELINE_PATH','LARP_TIMELINE_V2','LARP_FRAME_RATE','TEMP','TMP','LARP_CACHE_DIR','LARP_DATA_DIR','LARP_SHADER_REPLACE','LARP_DLSS_PATH','LARP_STREAMLINE_DIR','LARP_S3_PLAN')}
  check(common(env)==common(cfg['env']) and env['LARP_FRAME_RATE']==('40' if key=='02' else '30'),key)
  result['profile'][key]=[d['sha256'],env['LARP_FRAME_RATE'],key=='03']
 validation=proof(name,strict=r['fps_target']=='40')
 check(validation['complete'] and not any(row['wait'] for row in validation['keys'].values()),'repeated waits')
 result.update(route=route,markers=valid,normal=validation,instrumented_partial=prior)
 result['low_disk_bytes']=shutil.disk_usage(ssd).free
 check(result['low_disk_bytes']>5*2**30,'disk')
 check(not subprocess.check_output(['git','-C','src','status','--porcelain']),'git')
 put(lab/'evidence/final-audit.json',result)
 print('AUDIT OK',[(k,v)for k,v in result.items() if k not in ('validation','route','normal','instrumented_partial')])
if __name__=='__main__':verify()
