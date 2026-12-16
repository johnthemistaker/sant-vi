from common import *
s=read(work.parent/'rtlocal-p0/install.py')
s=s.replace('backup-102ef1b7','backup-d0f1dc52').replace('.rtlocal-','.portes-abc-').replace('len(dx)==4','len(dx)==2').replace('==192 and sha(target/control)==built[control]','==194 and built[control]==orig[control]').replace('192 unchanged','194 unchanged').replace('len(paths)==8','len(paths)==6')
s=s.replace("for k in ['launcher','direct']", "for k in ['series-s','series-x']")
s=s.replace("json.dumps(obj,ensure_ascii=False,indent=2)", "json.dumps(obj,ensure_ascii=False,separators=(',',':'))")
s=s.replace(' assert capbytes(cap)==originals[caps]', ''' assert capbytes(cap)==originals[caps]
 assert meta['files']['bin/dlss/nvngx_dlssnr.dll']==sha(app/'bin/dlss/nvngx_dlssnr.dll')
 assert meta['epoch']=='a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead'
 assert meta['shaderCacheCommit']=='05cb7953e258c3d22bae8370c31145a79117e7b8'
 for key in ['LARP_NVPROFILE_READONLY','LARP_S32_FRONTIER','LARP_S3_PLAN','LARP_S3_COST_EPOCH']:
  assert key in e['ambiente']''')
s=s.replace('  assert after==plans0','''  assert after==plans0
  assert all(x['plan']['manifestoAnteriorEncontrado'] and not x['plan']['cacheShadersPreparado'] for x in after.values())
  assert read(caps)['builds'][head]==read(caps)['builds'][old]
  save(work/'after-shaders.json',inventory(installed))''')
s=s.replace('from compile import inventory,installed,names,target,control','from compile import inventory,installed,names,target,control,validate_shaders')
s=s.replace(" built=inventory(d/'shader-replace')"," validate_shaders(d/'shader-replace',fresh=True)\n built=inventory(d/'shader-replace')")
s=s.replace(' for p in paths: assert f.resolve()==f',' for p in paths: assert f.resolve()==f')
save(work/'install.py',s)

