from verify import *
from compile import inventory,installed,names,target
def git(*args):
 return sp.check_output(['git',*args],text=True).strip()
def check_shaders(profile_dir):
 orig=read(work/'original.json')
 new=read(work/'new.json')
 assert inventory(installed)==orig and len(new)==5
 built=inventory(profile_dir)
 assert built==orig|new, [n for n in built if built[n]!=(orig|new)[n]]
 assert inventory(__import__('pathlib').Path('target/shader-replace').resolve())==built
 print('Verified 196 shader files including 191 unchanged in',profile_dir,flush=True)
 return built
def entry(rows):
 x,=[x for x in rows if x['id']=='sant-vi-next']
 return x
def replacement(raw, before,after):
 a=before.encode()
 assert raw.count(a)==1, before
 return raw.replace(a,after.encode())
def identity(raw,head,indent):
 token=f'"commit": "{old}",'
 return replacement(raw,token,f'"commit": "{head}",\n{indent}"buildId": "sant-next-{head}",')
def tmp(dest,body):
 with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False,prefix='.shadowfix-',suffix='.tmp') as f:
  f.write(body)
  f.flush()
  os.fsync(f.fileno())
  q=type(dest)(f.name)
 assert q.read_bytes()==body
 return q
def main():
 import copy
 idle()
 head=git('rev-parse','HEAD')
 assert git('branch','--show-current')=='sant/v075-full' and git('rev-parse','HEAD~1')==old and not git('status','--porcelain')
 d=target/'release'
 binary=d/'SantVi.exe'
 newsha=sha(binary)
 marker=f'VODKA-BUILD-ID:sant-next-{head};'
 assert marker.encode() in binary.read_bytes()
 assert sha(exe)==oldsha and f'VODKA-BUILD-ID:sant-next-{old};'.encode() in exe.read_bytes()
 assert sha(bindings)==oldbind==read(work/'before.json')['bindings']
 assert sha(ini)==read(work/'before.json')['settings']
 assert sha(profile)==read(work/'before.json')['profile']
 built=check_shaders(d/'shader-replace')
 meta=read(build)
 rows=read(catalog)
 e=entry(rows)
 assert e['commit']==meta['commit']==old and e['sha256'].lower()==meta['files']['bin/SantVi.exe']==oldsha
 assert [k for k,v in meta['files'].items() if sha(app/k)!=v]==['bin/bindings.ini']
 assert len([k for k in meta['files'] if k.startswith('bin/shader-replace/')])==196
 files={exe:'bin/SantVi.exe',**{installed/n:'bin/shader-replace/'+n for n in names},build:'suporte/build.json',profile:'suporte/perfil.json',catalog:'launcher/versoes.json'}
 assert len(files)==9
 for p in files: assert p.resolve()==p and not p.lstat().st_file_attributes&1024
 originals={p:p.read_bytes() for p in files}
 idx={n:hashlib.sha256(originals[p]).hexdigest() for p,n in files.items()}
 backup=work.parent/'backup-130a8771'
 if not backup.exists():
  backup.mkdir()
  for p,n in files.items():
   dest=backup/n
   dest.parent.mkdir(parents=True,exist_ok=True)
   with dest.open('xb') as f: f.write(originals[p])
  (backup/'index.sha256').write_bytes(''.join(f'{v} *./{n}\n' for n,v in idx.items()).encode())
 index={n:h for h,n in (line.split(' *./') for line in (backup/'index.sha256').read_text().splitlines())}
 assert index==idx and all(sha(backup/n)==h for n,h in idx.items())
 print('Backup verified',backup,flush=True)
 meta2=copy.deepcopy(meta)
 rows2=copy.deepcopy(rows)
 entry(rows2).update(commit=head,sha256=newsha.upper(),buildId='sant-next-'+head)
 meta2.update(commit=head,buildId='sant-next-'+head)
 meta2['files']['bin/SantVi.exe']=newsha
 versions=replacement(identity(originals[catalog],head,'    '),oldsha.upper(),newsha.upper())
 manifest=replacement(identity(originals[build],head,'  '),oldsha,newsha)
 for n in names:
  k='bin/shader-replace/'+n
  manifest=replacement(manifest,meta['files'][k],built[n])
  meta2['files'][k]=built[n]
 assert json.loads(versions)==rows2 and json.loads(manifest)==meta2
 changes={**{installed/n:(d/'shader-replace'/n).read_bytes() for n in names},exe:binary.read_bytes(),build:manifest,catalog:versions}
 temps={}
 changed=[]
 try:
  for p,b in changes.items(): temps[p]=tmp(p,b)
  idle()
  assert all(p.read_bytes()==body for p,body in originals.items())
  for p,q in temps.items():
   assert p.read_bytes()==originals[p]
   os.replace(q,p)
   changed.append(p)
   assert sha(p)==hashlib.sha256(changes[p]).hexdigest()
  idle()
  assert inventory(installed)==built and read(build)==meta2 and read(catalog)==rows2
  assert sha(exe)==newsha and marker.encode() in exe.read_bytes()
  assert [k for k,v in meta2['files'].items() if sha(app/k)!=v]==['bin/bindings.ini']
  after=plans('post',head)
  before=read(work/'pre-plans.json')
  for key in ['launcher','direct']: before[key]['plan']['build']=head
  assert after==before
  assert sha(ini)==read(work/'before.json')['settings'] and sha(bindings)==oldbind and profile.read_bytes()==originals[profile]
  idle()
  save(work/'installed.json',dict(commit=head,sha256=newsha,marker=marker,backup=str(backup),original=idx,new=read(work/'new.json'),files=len(built),env=len(e['ambiente']),epoch=meta['epoch'],shaderCacheCommit=meta['shaderCacheCommit']))
  print(head,newsha)
 except BaseException:
  for p in reversed(changed):
   if p.read_bytes()==changes[p]:
    os.replace(tmp(p,originals[p]),p)
    assert sha(p)==idx[files[p]]
   else: print('Concurrent change, rollback conflict',p,file=sys.stderr)
  raise
 finally:
  for q in temps.values(): q.unlink(missing_ok=True)
if __name__=='__main__': main()
