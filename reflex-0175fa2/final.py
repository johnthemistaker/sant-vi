"""Closed package checks. No invocation of the launchers or the game."""
from install import *
from collections import Counter
def ident(path):return path.read_text(encoding='utf-8-sig')
def must(p):check(p.is_file(),str(p));return p
def parse_gpu(path,module):
 raw=ident(path); expected=module.resolve()
 check('1 passed; 0 failed' in raw and 'GPU NVIDIA GeForce RTX 5060 Ti' in raw,'RTX')
 check('available: Some(1), old: Some(0), init: Some(1)' in raw, 'NGX')
 mods=re.findall('^MODULE (.*)$',raw,re.M)
 check(len(mods)==5 and all(Path(x).resolve()==expected for x in mods),mods)
 shots=[]
 for l in raw.splitlines():
  if not l.startswith('ROT '):continue
  _,dim,*parts=l.split()
  r=dict(i.split('=')for i in parts)
  check(r['hud']=='ff0000ff' and r['near']==r['far'] and (float(r['x'])-float(r['near']))*float(r['yaw'])>1,l)
  shots.append(dict(size=dim,**r))
 check([x['size']for x in shots]==['512x256','1920x1080','1920x1080','768x384','512x256'],shots)
 return dict(rows=shots,module=str(expected),sha256=sha(module),log=sha(path))
def verify():
 rev=git('rev-parse','--short','HEAD');commit=git('rev-parse','HEAD')
 check(rev=='a1f94ef' and not git('status','--porcelain'),'tree')
 check(sp.check_output(['git','-C',src,'diff','--binary','0175fa2','HEAD'])==(work/'reflex.patch').read_bytes(),'patch')
 built=work/'bin'/rev
 exe=dest/'Jogar/bin/vodka.exe';q=read(work/'evidence/verified.json')
 check(q['revision']==commit and sha(exe)==q['sha256']==sha(built/'vodka.exe'),'release')
 image=exe.read_bytes()
 markers=['VODKA-BUILD-ID:sant-reflex-'+commit+';','LARP_FRAME_WARP_DLL_BLAKE3','LARP_FRAME_WARP','Sant Reflex 2 composition','Sant Reflex 2 module verified','Latewarp.Available','Latewarp.FeatureInitResult','Reflex 2 Frame Warp','Latewarp.WorldToViewMatrix']
 for x in markers:check(x.encode() in image,x)
 test=(built/'runner.exe').read_bytes()
 for x in ['framewarp::smoke::hardware','framewarp_full_panel_reserves_status_and_metrics','capability_fails_closed','evaluation_is_not_presentation','reflex_resize_retains_inflight_lease']:
  check(x.encode() not in image and x.encode() in test,x)
 deps=ident(built/'vodka.d').replace(chr(92),'/')
 for p in ['larp-gpu/src/framewarp.rs','framewarp/gate.rs','overlay/sant/hud.rs','larp-hle/src/settings/menu.rs','larp-game/src/settings.rs']:
  check(p in deps,p)
 check('framewarp/smoke.rs' not in deps and not (dest/'Jogar/bin/reflex-offline-qa.exe').exists(),'testing footprint')
 check('25 passed; 0 failed' in ident(work/f'logs/cpu-{rev}.log'),'CPU')
 panels=next((work/'logs').glob('reflex-panel-*.log'))
 check(ident(panels).count('distinct_status_rasters=20')==3,'F10')
 a=parse_gpu(work/f'logs/gpu-{rev}.out',built/'latewarp/nvngx_latewarp.dll')
 b=parse_gpu(work/f'logs/gpu-local-{rev}.out',dest/'Jogar/bin/latewarp/nvngx_latewarp.dll')
 check(a['rows']==b['rows'] and a['sha256']==b['sha256']==official,'HW')
 v=read(work.parent/'variantes-5c6e86d/evidence/verified.json')
 ep=dest.parent/'experimentos-32'
 for k,h in v['package'].items():check(sha(ep/k)==h,k)
 check(len(v['package'])==204 and len(q['package'])==202,'counts')
 for k,h in q['package'].items():check(sha(dest/k)==h,k)
 check(q['drs']==drs()==read(cfg/'exit.json')['after'],'DRS')
 controls={}
 for arm in profiles:
  d=read(work/f'evidence/dry-{arm}.json')
  e=d['env']
  check(e['LARP_FRAME_WARP']==str(int(arm)-1) and e['LARP_REFLEX']=='boost' and e['LARP_XESS_FG']=='0' and e['LARP_FRAME_GENERATION']=='off' and e['LARP_RR']=='off' and e['LARP_FRAME_RATE']=='40' and e['LARP_DLSS_PRESET']=='K' and e['LARP_UPSCALER']=='dlss' and e['LARP_UPSCALER_SCALE']=='0.6666666666666666','environment')
  check(all(e[x]=='0' for x in ['LARP_S32_UMAD','LARP_S32_ISSUE','LARP_S31_WATCH_BATCH']),'mix')
  check(not list((dest/'perfis'/arm/'sessoes').iterdir()),'unexpected session')
  controls[arm]=dict(cmd=q['profiles'][arm]['command'],warp=e['LARP_FRAME_WARP'],samples=d['probe']['samples'],frames=d['synthetic_block']['frames'],epoch=e['LARP_S3_COST_EPOCH'],journal=d['journal_rows'])
 check(len({x['seed_sha256'] for x in q['profiles'].values()})==1,'seed')
 data=dict(revision=commit,base=git('rev-parse','0175fa2'),exe=q['sha256'],patch=sha(work/'reflex.patch'),test=sha(built/'runner.exe'),package=len(q['package']),variants_verified=len(v['package']),original=q['original_verified'],private=q['private_files'],common=q['common'],local=b,stage=a,controls=controls,free=shutil.disk_usage(dest).free,drs=drs(),test_markers_absent=True)
 out=work/'evidence/final.json';store(out,data)
 print('OK',commit,controls,q['common'],q['sha256'])
if __name__=='__main__':verify()
