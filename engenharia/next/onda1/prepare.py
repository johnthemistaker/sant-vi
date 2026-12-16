from pathlib import Path as P
import subprocess as sp, sys
here=P(__file__).parent
base=here.parent/'vram-s'
src=here.parent/'src'
new=sp.check_output(['git','rev-parse','HEAD'],cwd=src).decode().strip()
assert new!='bff2f56059ff8acf1b2131ad4d9c686aecc11186'
def use(f):return (base/f).read_text('utf-8-sig')
def put(f,data):(here/f).write_text(data,'utf8')
put('caps.py',use('caps.py').replace('bff2f56059ff8acf1b2131ad4d9c686aecc11186',new))
put('cache.py',use('cache.py'))
put('verify.ps1',use('verify.ps1').replace("$exe=Join-Path $env:CARGO_TARGET_DIR 'debug\\deps\\larp_gpu-cdd0dc274a543693.exe'", "$exe=(Get-Content -Raw \"$v\\gpu-exe.txt\").Trim()").replace("$env:LARP_TEX_BLOCK_MB='32'","").replace("$env:LARP_COMPACT_TEXTURES='pressure'",""))
s=use('publish.py')
s=s.replace("old='47863b3350f286f562f26d5939e26cf5e8749d3d'\nnew='bff2f56059ff8acf1b2131ad4d9c686aecc11186'","old='bff2f56059ff8acf1b2131ad4d9c686aecc11186'\nnew='"+new+"'").replace('backup-47863b33','backup-bff2f560')
s=s.replace("targets={'bin/vodka.exe'", "targets={'vereda/Vereda.exe':l/'Vereda.exe','bin/vodka.exe'")
s=s[:s.index("change={'LARP_TEX_BLOCK_MB'")]+s[s.index("before['build']=new"):]
s=s.replace("assert before['console']=='series-s' and before['build']==old","assert before['build']==old")
s=s.replace("assert cap==matrix['builds'][old], [k for k in cap if cap[k]!=matrix['builds'][old].get(k)]", """assert set(cap)==set(matrix['builds'][old])
for k,val in cap.items():
 if k!='sources':assert val==matrix['builds'][old][k],k
for k in cap['sources']:
 if cap['sources'][k]!=matrix['builds'][old]['sources'][k]:
  assert k in {'crates/larp-gpu/src/'+f for f in ['dlss.rs','rr.rs','host.rs']},k""")
s=s.replace("meta['files']['suporte/perfil.json']=sha(dump(profile))","").replace("'suporte/perfil.json':dump(profile),","").replace("sant/next-vram-s","sant/next-wave1")
s=s.replace("if not bk.exists():","""assert '0 failed' in (here/'gpu-suite.log').read_text('utf-8-sig')
assert '0 failed' in (here/'hle-suite.log').read_text('utf-8-sig')
sp.run([sys.executable,'-I','-B',str(here/'cache.py')],check=True)
if not bk.exists():""")
s=s.replace("assert ini_hash==sha(ini.read_bytes())","assert ini_hash==sha(ini.read_bytes()) and sha((l/'Vereda.exe').read_bytes())==idx['vereda/Vereda.exe']")
put('publish.py',s)
print('prepared',new)