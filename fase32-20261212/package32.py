"""Isolated F3.2 build and lab. Never run either title executable."""
from pathlib import Path
import hashlib,sys,shutil,json,os,stat,subprocess as sp,struct,time,re
w=Path(__file__).resolve().parent
src=w.parent/'fase3-20261212/p0'
prev=w.parent/'fase31-20261212'
base='97d2813b38e83783ab881efd0e60b31ac5276c5d'
old=prev/'Validar'
kit=w/'Validar'
ev=w/'evidence'
def read(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(*args,env=None,repo=src):return sp.check_output(['git','-C',repo,*args],env=env)
rev=git('rev-parse','HEAD').decode().strip()
short=rev[:7]
build=w/'bin'/short
def plain(p):
 for f in [*p.parents,p]:
  if os.path.lexists(f):assert not f.lstat().st_file_attributes&1024,f
def write(p,data):
 plain(p);p.parent.mkdir(exist_ok=True,parents=True)
 if isinstance(data,str):data=data.encode('utf8')
 if p.exists():assert p.read_bytes()==data,p
 else:
  with p.open('xb') as out:out.write(data)
def cp(src,dst,h):
 plain(src);plain(dst);dst.parent.mkdir(exist_ok=True,parents=True)
 if not dst.exists():
  m=hashlib.sha256()
  with src.open('rb')as inp,dst.open('xb')as out:
   while buf:=inp.read(4<<20):
    m.update(buf);out.write(buf)
    if len(buf)>=(4<<20):time.sleep(.02)
  assert m.hexdigest()==h,src
 assert dst.stat().st_nlink==1 and not src.samefile(dst) and sha(dst)==h,dst
def ref():
 p=old/'integridade.json'
 assert sha(p)=='a74b61707e1a49ec81d046b5ad4a5d2c64a28b8be93878c64b099a65e0acb9b1'
 return read(p)
def inputs():
 previous=ref()
 for k,h in previous.items():
  if k.startswith('B/'):cp(old/k,kit/('A/'+k[2:]),h)
  elif k.startswith('seed/') or (k.startswith('suporte/') and k!='suporte/verify.py'):
   cp(old/k,kit/k,h)
 print('offline seed, references and A verified',flush=True)
def harness():
 previous=ref()
 for name in ['suporte/verify.py','Validar.ps1']:assert sha(old/name)==previous[name]
 arms=['A','B0','B','PSO','CPU','Mem','Trace']
 text=(old/'suporte/verify.py').read_text(encoding='utf8')
 text=text[:text.index('def flags(')]+'''def flags(arm):
 check(arm in ['A','B0','B','PSO','CPU','Mem','Trace'],'arm')
 opts=profile['env'].copy()
 opts.update(LARP_S31_REFILL='1',LARP_S31_COPY_ISLANDS='0',LARP_S31_WATCH_BATCH='0',LARP_S31_FIT='0',LARP_S31_FIRST_USE='0',LARP_S31_PASSES='0',LARP_S31_SUBMIT_US='0')
 if arm!='A':
  opts.update(LARP_S32_FRONTIER='640' if arm in ('B','PSO','Trace') else '0',LARP_S32_PIN_CACHE='1' if arm in ('CPU','B','Trace') else '0',LARP_S32_EMPTY_BLOCK='1' if arm=='Mem' else '0')
 if arm=='Trace':opts.update(LARP_S31_FIRST_USE='1',LARP_S31_SUBMIT_US='2000',LARP_S31_PASSES='1',LARP_TIMELINE_V2='1')
 return opts
'''+text[text.index('def verify():'):]
 text=text.replace('Validar-97d2813','Validar-'+short).replace("['A','B0','B','CPU','Trace']",repr(arms))
 text=text.replace(read(prev.parent/'fase3-20261212/evidence/audit-eab701c.json')['exe'],read(prev/'evidence/audit.json')['exe'])
 text=text.replace(" check(profile['env']['LARP_FRAME_RATE']", """ check(expected['B/bin/vodka.exe']=='%s','candidate')
 check(profile['env']['LARP_FRAME_RATE']"""%sha(build/'vodka.exe'))
 text=text.replace("  print('offline ok');return","""  for mode in ['A','B0','B','PSO','CPU','Mem','Trace']:
   e=flags(mode)
   check(e['LARP_RT_INDEXED']=='1' and e['LARP_TEX_BLOCK_MB']=='64' and e['LARP_ALIAS_TILED']=='1' and e['LARP_TABLE_PAGES']=='staged','parity')
   check(e['LARP_UPSCALER']=='dlss' and e['LARP_DLSS_PRESET']=='K' and e['LARP_RR']=='off' and e['LARP_FRAME_GENERATION']=='off' and e['LARP_FRAME_RATE']=='40','profile')
   check(e['LARP_WAIT_PIPELINES']=='1' and e['LARP_QUAD_VARIANT_WAIT']=='1','wait')
   print('OFFLINE',mode,e.get('LARP_S32_FRONTIER','0'),e.get('LARP_S32_PIN_CACHE','0'),e.get('LARP_S32_EMPTY_BLOCK','0'))
  print('offline ok');return""")
 assert "Validar-"+short in text and 'OFFLINE' in text
 write(kit/'suporte/verify.py',text)
 script=(old/'Validar.ps1').read_text('utf-8-sig').replace('Validar-97d2813','Validar-'+short).replace("'A','B0','B','CPU','Trace'",','.join("'"+a+"'" for a in arms)).replace('Sant31-','Sant32-')
 assert 'Sant32-' in script
 write(kit/'Validar.ps1',script)
def prepare():
 assert __debug__
 assert not git('status','--porcelain')
 git('merge-base','--is-ancestor',base,rev)
 git('diff','--check',base,rev)
 changed=git('diff','--name-only',base,rev).decode().splitlines()
 assert all(k.startswith(('crates/larp-gpu/src/','crates/larp-hle/src/settings/menu')) for k in changed)
 assert not git('diff','--name-only',base,rev,'--','crates/larp-shader','Cargo.lock','shaders',*[f'crates/larp-gpu/src/{x}' for x in ['shader_cache.rs','cardmem.rs','nvprofile.rs','dlss*','rt*','host/table_page.rs','pipeline/blobs.rs','pipeline/manifest.rs']])
 patch=w/'patches'
 delta=patch/'changes.patch'
 write(delta,git('diff','--binary',base,rev))
 write(patch/'series.mbox',git('format-patch','--stdout','--binary','--no-signature',base+'..'+rev))
 write(patch/'commits.txt',git('log','--reverse','--format=%H %s',base+'..'+rev))
 git('apply','--check','--reverse',str(delta))
 env=os.environ|dict(GIT_INDEX_FILE=str(w/'temp'/('patch-'+short+'.index')))
 git('read-tree',base,env=env)
 git('apply','--cached',str(delta),env=env)
 assert git('write-tree',env=env)==git('rev-parse',rev+'^{tree}')
 git('apply','--cached','--reverse',str(delta),env=env)
 assert git('write-tree',env=env)==git('rev-parse',base+'^{tree}')
 return changed,sha(delta)
if __name__=='__main__' and '--inputs' in sys.argv:
 print(prepare(),flush=True)
 inputs()
