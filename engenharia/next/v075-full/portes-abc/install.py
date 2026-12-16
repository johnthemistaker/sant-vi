from verify import *
from compile import inventory,installed,names,target,control,validate_shaders
import copy
caps=launch/'capacidades-builds.json'
backup=work.parent/'backup-d0f1dc52'
def git(*args): return sp.check_output(['git',*args],text=True).strip()
def entry(rows):
 e,=[i for i in rows if i['id']=='sant-vi-next']
 return e
def tmp(dest,body):
 with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,prefix='.portes-abc-',suffix='.tmp') as f:
  f.write(body)
  f.flush()
  os.fsync(f.fileno())
  q=type(dest)(f.name)
 assert q.read_bytes()==body
 return q
def replace(raw,a,b,count=1):
 assert raw.count(a.encode())==count,a
 return raw.replace(a.encode(),b.encode())
def capbytes(obj):
 return (json.dumps(obj,ensure_ascii=False,separators=(',',':'))+'\n').replace('\n','\r\n').encode()
def main():
 idle()
 head=git('rev-parse','HEAD')
 assert git('branch','--show-current')=='sant/v075-full' and git('rev-parse','HEAD~1')==old and not git('status','--porcelain')
 assert (work/'commit.txt').read_text().strip()==head
 d=target/'release'
 binary=d/'SantVi.exe'
 newsha=sha(binary)
 marker=f'VODKA-BUILD-ID:sant-next-{head};'
 assert marker.encode() in binary.read_bytes()
 assert sha(exe)==oldsha and f'VODKA-BUILD-ID:sant-next-{old};'.encode() in exe.read_bytes()
 before=read(work/'before.json')
 assert sha(ini)==before['settings'] and sha(bindings)==before['bindings'] and sha(profile)==before['profile']
 orig=read(work/'original.json')
 dx=read(work/'new.json')
 assert inventory(installed)==orig and sorted(dx)==names and len(dx)==2
 validate_shaders(d/'shader-replace',fresh=True)
 built=inventory(d/'shader-replace')
 assert built==orig|dx,[k for k in built if built[k]!=(orig|dx)[k]]
 assert inventory(type(exe)('target/shader-replace').resolve())==built
 assert sum(v==orig[k] for k,v in built.items())==194 and built[control]==orig[control]
 print('Verified 196 shader files, 194 unchanged',flush=True)
 paths={exe:'bin/SantVi.exe',**{installed/n:'bin/shader-replace/'+n for n in names},build:'suporte/build.json',catalog:'launcher/versoes.json',caps:'launcher/capacidades-builds.json'}
 assert len(paths)==6
 for f in paths: assert f.resolve()==f and not f.lstat().st_file_attributes&1024
 originals={p:p.read_bytes() for p in paths}
 meta,rows,cap=[json.loads(originals[p]) for p in [build,catalog,caps]]
 e=entry(rows)
 ci=cap['installed']['sant-vi-next']
 assert e['commit']==meta['commit']==ci['commit']==old and head not in cap['builds']
 assert e['buildId']==meta['buildId']=='sant-next-'+old
 assert e['sha256'].lower()==meta['files']['bin/SantVi.exe']==oldsha
 assert [k for k,v in meta['files'].items() if sha(app/k)!=v]==['bin/bindings.ini']
 assert {k.removeprefix('bin/shader-replace/'):v for k,v in meta['files'].items() if k.startswith('bin/shader-replace/')}==orig
 idx={n:hashlib.sha256(originals[p]).hexdigest() for p,n in paths.items()}
 if not backup.exists():
  backup.mkdir()
  for p,n in paths.items():
   dest=backup/n
   dest.parent.mkdir(parents=True,exist_ok=True)
   with dest.open('xb') as f:
    f.write(originals[p])
    f.flush()
    os.fsync(f.fileno())
  (backup/'index.sha256').write_bytes(''.join(f'{v} *./{n}\n' for n,v in idx.items()).encode())
 index={n:h for h,n in (line.split(' *./') for line in (backup/'index.sha256').read_text().splitlines())}
 assert index==idx and all(sha(backup/n)==h for n,h in idx.items())
 print('Backup verified',backup,flush=True)
 assert capbytes(cap)==originals[caps]
 assert meta['files']['bin/dlss/nvngx_dlssnr.dll']==sha(app/'bin/dlss/nvngx_dlssnr.dll')
 assert meta['epoch']=='a018883b3991082352b04d5beb92725f7c089198646656e80aa538b79aa22ead'
 assert meta['shaderCacheCommit']=='05cb7953e258c3d22bae8370c31145a79117e7b8'
 for key in ['LARP_NVPROFILE_READONLY','LARP_S32_FRONTIER','LARP_S3_PLAN','LARP_S3_COST_EPOCH']:
  assert key in e['ambiente']
 ci['commit']=head
 cap['builds'][head]=copy.deepcopy(cap['builds'][old])
 e.update(commit=head,sha256=newsha.upper(),buildId='sant-next-'+head)
 meta.update(commit=head,buildId='sant-next-'+head)
 meta['files']['bin/SantVi.exe']=newsha
 versions=replace(replace(originals[catalog],old,head,2),oldsha.upper(),newsha.upper())
 manifest=replace(replace(originals[build],old,head,2),oldsha,newsha)
 for n,h in dx.items():
  manifest=replace(manifest,orig[n],h)
  meta['files']['bin/shader-replace/'+n]=h
 assert json.loads(versions)==rows and json.loads(manifest)==meta and json.loads(capbytes(cap))==cap
 changes={**{installed/n:(d/'shader-replace'/n).read_bytes() for n in names},exe:binary.read_bytes(),build:manifest,caps:capbytes(cap),catalog:versions}
 temps={}
 changed=[]
 try:
  for p,b in changes.items(): temps[p]=tmp(p,b)
  assert all(p.read_bytes()==body for p,body in originals.items())
  idle()
  for p,q in temps.items():
   assert p.read_bytes()==originals[p]
   os.replace(q,p)
   changed.append(p)
   assert sha(p)==hashlib.sha256(changes[p]).hexdigest()
  idle()
  assert inventory(installed)==built and read(build)==meta and read(catalog)==rows and read(caps)==cap
  assert sha(exe)==newsha and marker.encode() in exe.read_bytes()
  assert [k for k,v in meta['files'].items() if sha(app/k)!=v]==['bin/bindings.ini']
  after=plans('post',head)
  plans0=read(work/'pre-plans.json')
  for k in ['series-s','series-x']: plans0[k]['plan']['build']=head
  assert after==plans0
  assert all(x['plan']['manifestoAnteriorEncontrado'] and not x['plan']['cacheShadersPreparado'] for x in after.values())
  assert read(caps)['builds'][head]==read(caps)['builds'][old]
  save(work/'after-shaders.json',inventory(installed))
  assert sha(ini)==before['settings'] and sha(bindings)==before['bindings'] and sha(profile)==before['profile']
  idle()
  save(work/'installed.json',dict(commit=head,sha256=newsha,marker=marker,backup=str(backup),original=idx,new=dx,files=len(built),env=len(e['ambiente']),epoch=meta['epoch'],shaderCacheCommit=meta['shaderCacheCommit'],metadata={p.name:sha(p) for p in [build,catalog,caps]}))
  print(head,newsha)
 except BaseException:
  for p in reversed(changed):
   if p.read_bytes()==changes[p]:
    os.replace(tmp(p,originals[p]),p)
    assert sha(p)==idx[paths[p]]
   else: print('Rollback conflict',p,file=sys.stderr)
  raise
 finally:
  for q in temps.values(): q.unlink(missing_ok=True)
if __name__=='__main__': main()
