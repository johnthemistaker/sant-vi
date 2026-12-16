from verify import *
from compile import inventory,installed,target,names,p,validate_shaders
from pathlib import Path
caps=launch/'capacidades-builds.json'
meta,rows,cap=map(read,[build,catalog,caps])
e,=[i for i in rows if i['id']=='sant-vi-next']
print('commits',meta['commit'],e['commit'],cap['installed']['sant-vi-next']['commit'],old in cap['builds'])
print('counts',[(f.name,f.read_bytes().count(old.encode()), f.read_bytes().count(oldsha.encode()),f.read_bytes().count(oldsha.upper().encode()),f.read_bytes()[:20]) for f in [build,catalog,caps]])
print('metadata',[(k,v) for k,v in meta.items() if k not in ['files','ambiente'] and len(str(v))<100])
print('diffs',[(k,sha(app/k),v) for k,v in meta['files'].items() if sha(app/k).lower()!=v.lower()])
print('catalog',e['buildId'],e['sha256'],len(e['ambiente']))
print('cap keys',list(cap),cap['installed']['sant-vi-next'].keys(),len(cap['builds']))
print('preserve',sha(ini),sha(bindings),sha(profile),sha(app/'bin/dlss/nvngx_dlssnr.dll'))
for name in ['4e816e1ef600ddcf.compute.dxil','6871d6e4b3ac9a10.compute.dxil']:
 print(name,sha(target/name))
print('preparing inventory')
path=Path('target/shader-replace').resolve()
before=read(work/'original.json')
after=before|read(work/'new.json')
got=inventory(path)
assert got==before or got==after
if got==before:
 for n in names:
  tmp=path/(n+'.abc')
  with tmp.open('xb') as f:f.write((target/n).read_bytes())
  os.replace(tmp,path/n)
validate_shaders(path,fresh=True)
assert inventory(path)==after
print('all staged')

