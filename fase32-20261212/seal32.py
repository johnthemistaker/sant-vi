"""Verify isolated CPU artifacts. Checksums pin all dependencies. No title launch."""
from package32 import *
def bench():
 log=(w/'logs'/f'checks-{short}.log').read_text(encoding='utf8')
 assert log.count('ok. 84 passed; 0 failed')==2
 assert log.count('ok. 1 passed; 0 failed')==2
 assert log.count('S32 SELECT ')==18 and 'FAILED' not in log
 perf={}
 for m,rep,on,ns,pins,calls in re.findall(r'S32_PIN (\d+) (\d+) (true|false) (\d+) (\d+) (\d+)',log):
  assert int(calls)==97797
  perf.setdefault(m,{}).setdefault(int(rep),{})[on]=dict(ns=int(ns),pins=int(pins),calls=int(calls))
 import statistics as st
 summary={}
 for m,v in perf.items():
  assert len(v)==10 and all(len(x)==2 for x in v.values())
  sel=lambda k,col:[x[k][col]for x in v.values()]
  a,b=[st.median(sel(k,'ns')) for k in ('false','true')]
  summary[m]=dict(median_us=[a/1e3,b/1e3],pct=100*(b/a-1),wins=sum(y<x for x,y in zip(sel('false','ns'),sel('true','ns'))),pins=[st.median(sel(k,'pins')) for k in ('false','true')],calls=97797)
 assert len(perf)==4
 write(ev/'pin-replay.json',json.dumps(dict(summary=summary,pairs=perf),indent=1))
 print('CPU',summary)
def verify_seed():
 files=read(kit/'suporte/seed.json')
 zpath=kit/'seed/cache.zip'
 import zipfile
 assert sha(zpath)==files['archive_sha256']
 seen=set()
 with zipfile.ZipFile(zpath) as zip:
  for i in zip.infolist():
   k=i.filename
   assert k not in seen and k in files['files'] and k.startswith('cache/') and '..' not in k and ':' not in k,k
   with zip.open(i) as f:assert hashlib.file_digest(f,'sha256').hexdigest()==files['files'][k],k
   seen.add(k)
 for k,h in files['files'].items():
  if k in seen:continue
  assert sha(kit/'seed'/k)==h,k
  seen.add(k)
 assert len(seen)==30903
 print('seed',len(seen),files['archive_sha256'])
 return len(seen)
def seal():
 changed,patch=prepare()
 bench()
 a=kit/'A';b=kit/'B'
 assert ref()['B/bin/vodka.exe']==read(prev/'evidence/audit.json')['exe']
 for name,h in ref().items():
  if not name.startswith('B/'):continue
  key=name[2:]
  assert sha(a/key)==h,key
  path=a/key
  if key=='bin/vodka.exe':
   path=build/'vodka.exe';h=sha(path)
  elif key.startswith('bin/shader-replace/'):
   path=build/'shader-replace'/path.name
   assert sha(path)==h,key
  cp(path,b/key,h)
 exe=(b/'bin/vodka.exe').read_bytes()
 assert exe[:2]==b'MZ' and exe[struct.unpack_from('<I',exe,60)[0]:][:6]==b'PE\0\0d\x86'
 assert ('VODKA-BUILD-ID:sant-32-'+rev+';').encode() in exe
 required=read(prev/'evidence/audit.json')['options']+['LARP_S32_PIN_CACHE','LARP_S32_FRONTIER','LARP_S32_EMPTY_BLOCK','LARP_RT_INDEXED','LARP_TABLE_PAGES','LARP_S3_PLAN','LARP_ALIAS_TILED','S32 unseen-state preloads','Sant-VI 3: driver profile writes unavailable','PSOs','Consolas','Editar']
 for word in required:assert word.encode() in exe or word.encode('utf-16le') in exe,word
 qa=(build/'runner.exe').read_bytes()
 for k in ('s32_catalog','s32_no_repromotion_or_guessed_quad','S32_FIXTURE','S32_CHUNKS','s32_cache_retirement_simulation','s32_pin_replay','s32_cross_chunk_pins_end_with_the_recording'):
  assert k.encode() not in exe and k.encode() in qa,k
 for k in ('NvAPI_DRS_SetSetting','NvAPI_DRS_SaveSettings','SANT_S3_FIXTURE','S31_PROGRAMS','LARP_S32_ISSUE','LARP_S32_UMAD','S32_DXIL','offline-tests','s32_mesh_corpus','s31_fit_replay','S31_CATALOG'):
  assert k.encode() not in exe,k
 deps=(build/'vodka.d').read_text(encoding='utf8').replace('\\','/')
 for k in ('overlay/sant/menu.rs','overlay/sant/hud.rs','overlay/sant/typeface.rs','settings/menu/view.rs','mips/empty.rs','pipeline/make/frontier.rs','list/thin.rs','host/table_page.rs'):
  assert k in deps,k
 assert 'overlay/sant/coast.rs' not in deps and 'larp-gpu/src/rt/gpu_test.rs' not in deps
 audit=read(src.parent/'evidence/audit.json')
 for k,(header,h) in audit['readers'].items():
  f=b/f'bin/shader-replace/{k}.compute.dxil'
  assert sha(f)==h and int.from_bytes(f.read_bytes()[4:20],'little')==int(header,16)
 assert len(audit['readers'])==6
 assert len(list((b/'bin/shader-replace').glob('*')))==177
 assert sha(b/'resident.s3')==sha(a/'resident.s3')==sha(w/'offline-plan/resident.s3')
 harness()
 drs=[sha(Path('C:/ProgramData/NVIDIA Corporation/Drs')/f'nvdrsdb{i}.bin') for i in [0,1]]
 assert drs==read(prev/'evidence/audit.json')['drs']
 assert '12 passed; 0 failed' in (w/'menu-v3/testes.txt').read_text(encoding='utf8')
 num=verify_seed()
 files={}
 for p in sorted(kit.rglob('*')):
  plain(p)
  if p.is_file() and p!=kit/'integridade.json':
   assert p.stat().st_nlink==1,p
   files[p.relative_to(kit).as_posix()]=sha(p)
 write(kit/'integridade.json',json.dumps(files,indent=1))
 report=dict(revision=rev,base=base,exe=sha(b/'bin/vodka.exe'),control=sha(a/'bin/vodka.exe'),size=len(exe),shaders=177,readers=6,paths=changed,patch=patch,plan=sha(b/'resident.s3'),runner=sha(build/'runner.exe'),tests=sha(w/'logs'/f'checks-{short}.log'),seed=num,drs=drs,kit_files=len(files)+1,manifest=sha(kit/'integridade.json'),files_B=len([k for k in files if k.startswith('B/')]),status='offline')
 write(ev/'audit.json',json.dumps(report,indent=2))
 print('OK',rev,report['exe'],report['kit_files'],report['files_B'],report['manifest'])
if __name__=='__main__':
 assert __debug__
 if '--cpu' in sys.argv:bench()
 elif '--seed' in sys.argv:verify_seed()
 else:seal()
