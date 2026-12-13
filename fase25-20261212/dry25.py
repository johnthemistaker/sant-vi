"""Every cmd must take two independent dry paths. No launch, session or cache creation."""
from audit25 import *
def dry(m):
 inputs=sorted((ssd/'sessoes').iterdir())
 assert len(list(base.glob('*.cmd')))==4 and len(m['profiles'])==len(m['shortcuts'])
 assert 'if($seco)' in (base/'partida.ps1').read_text(encoding='utf8')
 result={}
 for rel,tag in m['shortcuts'].items():
  p=base/rel;check(p)
  assert 'SANT_SOMENTE_CONFERIR' in p.read_text(encoding='ascii') and 'verificar' in p.read_text(encoding='ascii')
  env=dict(os.environ,SANT_SOMENTE_CONFERIR='1',LARP_FRAME_RATE='17',LARP_TABLE_PAGES='0',LARP_FRAME_GENERATION='on',LARP_XESS_FG='1')
  a=sp.run([str(p),'verificar'],cwd=base,env=env,stdout=sp.PIPE,stderr=sp.PIPE,timeout=120,creationflags=sp.CREATE_NO_WINDOW)
  assert a.returncode==0,(p,a.stdout[-600:],a.stderr[-600:])
  r=json.loads(a.stdout.decode('utf-8-sig'))
  arm=m['profiles'][tag]['arm'];folder=base/arm;wd=Path(r['cwd'])
  assert r['dry'] and r['profile']==tag and r['revision']==m['revisions'][arm]
  assert arm==('controle' if tag=='A30' else 'candidata') and r['driver']==m['policy']['driver']
  assert r['image']==m['support']['estado.json'] and r['state']==dict(mode='seco',files=m['seed']['files'],bytes=m['seed']['bytes'],blobs=3736)
  assert wd.parent==ssd/'sessoes' and not wd.exists() and Path(r['exe'])==folder/'bin/vodka.exe'
  assert r['arguments']==['run',m['title']['file'],'--execute','--console','series-x','--stream-budget','2800']
  assert 'in_larp= True' in r['nv'] and r['nv'].endswith('value= 0x40000000')
  d=r['environment']
  assert all(d[k]=='1' for k in ['LARP_LAZY_PIPELINES','LARP_WAIT_PIPELINES','LARP_QUAD_VARIANT_WAIT','LARP_NVPROFILE_READONLY','LARP_RT_INDEXED','LARP_RT_GUARDS'])
  assert d['LARP_TABLE_PAGES']=='staged' and d['LARP_TEX_BLOCK_MB']=='32'
  assert d['LARP_UPSCALER']=='dlss' and d['LARP_DLSS_PRESET']=='K' and d['LARP_UPSCALER_SCALE']=='0.6666666666666666'
  assert d['LARP_FRAME_GENERATION']==d['LARP_RR']=='off' and d['LARP_XESS_FG']=='0'
  assert d['LARP_RESOLUTION']=='1920x1080' and d['LARP_FRAME_RATE']==dict(B40='40',B60='60').get(tag,'30')
  assert Path(d['LARP_CACHE_DIR'])==wd/'cache' and Path(d['LARP_DATA_DIR'])==wd/'data'
  assert Path(d['TEMP'])==Path(d['TMP'])==wd/'temp'
  assert Path(d['LARP_GAME_DIR'])==Path(m['title']['file']).parent
  if tag=='B-trace':assert Path(d['LARP_TIMELINE_PATH'])==wd/'logs/timeline.tsv' and d['LARP_CPU_SUBMIT_TRACE']==d['LARP_F2_TRACE']==d['LARP_TIMELINE_V2']=='1'
  else:assert 'LARP_TIMELINE_PATH' not in d and d['LARP_F2_TRACE']=='0'
  if tag not in ('A30','B-cpu'):assert Path(d['LARP_PSO_OBSERVATIONS'])==wd/'logs/costs.s25' and d['LARP_PSO_EPOCH']==schema
  if tag=='B-train':assert Path(d['LARP_PSO_CATALOG'])==wd/'logs/trained.f2'
  else:assert Path(d['LARP_PSO_CATALOG'])==folder/('priority.f2' if tag in ('A30','B-cpu') else 'adaptive.f2')
  mapped={k:v.replace(str(wd),'{run}').replace(str(folder),'{base}').replace('\\','/') for k,v in d.items() if k not in ['LARP_GAME_DIR','LARP_CACHE_DIR','LARP_DATA_DIR','TEMP','TMP']}
  expected={k:v.replace('\\','/') for k,v in (m['common']|m[arm]|m['profiles'][tag]['env']).items() if v is not None}
  assert mapped==expected,(tag,set(mapped.items())^set(expected.items()))
  if tag in ('B30','B40','B-trace'):
   assert d['LARP_HELD_FIT']=='1' and d['LARP_CARD_HEAPS']=='ends128'
   assert all(d[k]=='1' for k in ['LARP_SUBMIT_RANGE_INDEX','LARP_SUBMIT_FLIGHT_RANGES','LARP_PSO_ADAPTIVE','LARP_PSO_BIND_HINT','LARP_EVENT_CAP'])
   assert all(d[k]=='0' for k in ['LARP_GEOMETRY_MOVE','LARP_SUBMIT_AHEAD','LARP_TEX_COMPACT','LARP_THIN_DEMAND','LARP_SCRATCH_FIT'])
  result[tag]=r
  print('DRY',tag,arm,r['revision'][:7],r['state']['files'],flush=True)
 assert len(set(r['cwd'] for r in result.values()))==len(result)
 assert inputs==sorted((ssd/'sessoes').iterdir())
 return result
def audit(qa):
 assert __debug__
 m=load(base/'candidata/manifest.json')
 assert m['revision']==rev and m['revisions']['controle']==control
 assert sha(base/'candidata/manifest.json') in (base/'partida.ps1').read_text(encoding='utf8')
 assert m['texture']=='Full' and m['privateOnly']
 old=load(ref/'candidata/manifest.json')
 assert m['common']==old['common'] and m['controle']==old['candidata'] and m['controlFiles']==old['files']
 for arm,rows in [('candidata',m['files']),('controle',m['controlFiles'])]:
  for row in rows:
   p=base/arm/row['name'];assert info(p,base/arm)==row,p
 for name,h in m['support'].items():assert sha(base/name)==h,name
 before=tree(base)
 assert len(before)==len(m['support'])+len(m['files'])+len(m['controlFiles'])+len(m['shortcuts'])+2
 proofs=dict(source=source(),release=executable(m,qa),readers=shaders(m,qa),reference=reference())
 print('source, shaders, image and binary OK',flush=True)
 runs=dry(m)
 assert tree(base)==before and proofs['reference']['drs']==drs()
 write(ev/'AB.sha256',sums(before))
 proofs.update(total=len(before),file_list=sha(ev/'AB.sha256'),manifest=sha(base/'candidata/manifest.json'),shortcuts=list(runs))
 path=ev/'dry.json'
 if not path.exists():write(path,json.dumps(runs,ensure_ascii=False,indent=2))
 write(ev/'audit.json',json.dumps(proofs,ensure_ascii=False,indent=2,sort_keys=True))
 print('AUDIT OK',len(before),len(runs),len(proofs['readers']),proofs['release']['exe'],proofs['file_list'])
if __name__=='__main__':audit(ssd/(sys.argv[1]+'.exe'))
