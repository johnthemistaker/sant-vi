import pathlib as p,sys,subprocess as sp,os,json,re
from cache import app,sha,work
sys.path.insert(0,'scripts/next')
from package import validate_shaders
target=p.Path(os.environ['CARGO_TARGET_DIR'])
names=sorted([n+'.compute.dxil' for n in '002e93a6cc2aa355 0e64f14fae060d04 96ccb14ef981fd85 dbdbf36298727135 07c93bfb77fecebb'.split()])
installed=app/'bin/shader-replace'
def inventory(folder):
 _,out=validate_shaders(folder)
 assert len(out)==196 and {q.relative_to(folder) for q in folder.rglob('*') if q.is_file()}==set(out)
 return {q.as_posix():sha(folder/q) for q in sorted(out)}
if __name__=='__main__':
 original=inventory(installed)
 assert all(json.loads((app/'suporte/build.json').read_bytes())['files']['bin/shader-replace/'+n]==v for n,v in original.items())
 (work/'original.json').write_text(json.dumps(original,indent=2))
 dx={}
 for n in names:
  src=p.Path('shaders/replace')/n.replace('.dxil','.hlsl')
  sp.run([os.environ['DXC'],'-nologo','-T','cs_6_6','-E','main','-HV','2021','-O3','-Qstrip_reflect',src,'-Fo',target/n],check=True)
  dx[n]=sha(target/n)
  print(n,dx[n])
  assert dx[n]!=original[n]
 (work/'new.json').write_text(json.dumps(dx,indent=2))
 f=p.Path('crates/larp-gpu/tests/v072_cache_compat.rs')
 s=f.read_text()
 for n in names: assert original[n]+'  '+n in s
 s=s.replace('051bc2259ba6bf6cc606f3bbad8df2905b516d62534e83bbc5e7d14d047ce944','de1ed286d085f02992a2f37b5b621bece5bb234eb3b5a1faab2d39b7f06137dd')
 s=s.replace('let expected: BTreeMap<_, _> = SHA256SUMS','let mut expected: BTreeMap<_, _> = SHA256SUMS')
 mark='    assert_eq!(expected.len(), 182);'
 s=s.replace(mark,mark+'''
    // Keep the published baseline intact. Only these local shadow passes
    // changed, compiled with the release DXC 1.8.2502.11 (-O3).
    for (name, digest) in [
'''+''.join(f'        ("{n}", "{v}"),\n' for n,v in dx.items())+'''    ] {
        assert!(expected.insert(name, digest).is_some(), "unknown override: {name}");
    }''')
 s=s.replace("because HostPipeline::new intentionally routes only the two NVIDIA","because by default HostPipeline::new routes only the two NVIDIA")
 f.write_bytes(s.encode())
