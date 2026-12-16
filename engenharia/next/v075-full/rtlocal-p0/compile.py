import pathlib as p,sys,subprocess as sp,os,json,re,hashlib
work=p.Path(__file__).parent
app=p.Path('C:/Sant-VI-dev/Sant-VI-Next')
sys.path.insert(0,'scripts/next')
from package import validate_shaders
target=p.Path(os.environ['CARGO_TARGET_DIR'])
names=sorted([n+'.compute.dxil' for n in '002e93a6cc2aa355 0e64f14fae060d04 96ccb14ef981fd85 dbdbf36298727135'.split()])
control='07c93bfb77fecebb.compute.dxil'
installed=app/'bin/shader-replace'
def sha(path):
 with path.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def inventory(folder):
 _,out=validate_shaders(folder)
 assert len(out)==196 and {q.relative_to(folder) for q in folder.rglob('*') if q.is_file()}==set(out)
 return {q.as_posix():sha(folder/q) for q in sorted(out)}
if __name__=='__main__':
 original=inventory(installed)
 assert all(json.loads((app/'suporte/build.json').read_bytes())['files']['bin/shader-replace/'+n]==v for n,v in original.items())
 (work/'original.json').write_text(json.dumps(original,indent=2))
 dxc=os.environ['DXC']
 version=sp.check_output([dxc,'--version'])
 assert b'1.8.2502.11' in version
 (work/'dxc-version.txt').write_bytes(version)
 dx={}
 for n in names+[control]:
  src=p.Path('shaders/replace')/n.replace('.dxil','.hlsl')
  sp.run([dxc,'-T','cs_6_6','-E','main','-HV','2021','-O3','-Qstrip_reflect',src,'-Fo',target/n],check=True)
  h=sha(target/n)
  print(n,h,flush=True)
  (work/(n+'.txt')).write_bytes(sp.check_output([dxc,'-dumpbin',target/n]))
  if n==control:
   assert h==original[n]=='892295ba195c17b764f8d2c6fbe281fdd094bd9204feaa1b4ead236ee704a9c8'
  else:
   assert h!=original[n]
   dx[n]=h
 (work/'new.json').write_text(json.dumps(dx,indent=2))
 f=p.Path('crates/larp-gpu/tests/v072_cache_compat.rs')
 s=f.read_text()
 for n,h in dx.items():
  assert s.count(original[n])==1
  s=s.replace(original[n],h)
 f.write_text(s)

