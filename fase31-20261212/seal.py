from replay import *
import os,subprocess as sp,shutil,struct
src=s/'p0';rev='97d2813b38e83783ab881efd0e60b31ac5276c5d';short=rev[:7]
base='eab701c519f6dc429ec7e5ef2e75bb7615fa4dd9'
build=w/'bin'/short;kit=w/'Validar';prev=s/'experimento/eab701c'
ev=w/'evidence'
def sha(p):
 with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def git(*args,env=None):return sp.check_output(['git','-C',src,*args],env=env)
def seal():
 assert __debug__ and git('rev-parse','HEAD').decode().strip()==rev and not git('status','--porcelain')
 git('diff','--check',base,rev)
 changed=git('diff','--name-only',base,rev).decode().splitlines()
 assert all(k.startswith('crates/larp-gpu/src/')for k in changed)
 assert not git('diff','--name-only',base,rev,'--','crates/larp-shader','Cargo.lock','shaders',*[f'crates/larp-gpu/src/{x}' for x in ['shader_cache.rs','cardmem.rs','nvprofile.rs','dlss*','rt*','host/table_page.rs','pipeline/blobs.rs']])
 patch=w/'patches'
 patch.mkdir(exist_ok=True)
 delta=patch/'changes.patch'
 delta.write_bytes(git('diff','--binary',base,rev))
 (patch/'series.mbox').write_bytes(git('format-patch','--stdout','--binary','--no-signature',base+'..'+rev))
 (patch/'commits.txt').write_bytes(git('log','--reverse','--format=%H %s',base+'..'+rev))
 git('apply','--check','--reverse',str(delta))
 env=os.environ|dict(GIT_INDEX_FILE=str(w/'temp/patch.index'))
 git('read-tree',base,env=env)
 git('apply','--cached',str(delta),env=env)
 assert git('write-tree',env=env)==git('rev-parse',rev+'^{tree}')
 git('apply','--cached','--reverse',str(delta),env=env)
 assert git('write-tree',env=env)==git('rev-parse',base+'^{tree}')
 old={k:h for h,k in [line.split('  ',1) for line in (s/'evidence/offline-eab701c.sha256').read_text().splitlines()]}
 assert len(old)==194
 for k,h in old.items():
  assert sha(prev/k)==h,k
  if not (k.startswith('bin/') or k in ('resident.s3','suporte/LICENSE')):continue
  for arm in ['A','B']:
   dst=kit/arm/k;dst.parent.mkdir(parents=True,exist_ok=True)
   from_file=prev/k
   if arm=='B':
    if k=='bin/vodka.exe':from_file=build/'vodka.exe'
    if k.startswith('bin/shader-replace/'):
     from_file=build/'shader-replace'/dst.name
     assert sha(from_file)==h,k
   if not dst.exists():shutil.copyfile(from_file,dst)
   assert sha(dst)==sha(from_file)
 b=kit/'B'
 readers=json.load(open(s/'evidence/audit.json'))['readers']
 for shader,(dxbc,h) in readers.items():
  f=b/'bin/shader-replace'/(shader+'.compute.dxil')
  assert sha(f)==h and int.from_bytes(f.read_bytes()[4:20],'little')==int(dxbc,16)
 exe=(b/'bin/vodka.exe').read_bytes()
 assert exe[:2]==b'MZ' and exe[struct.unpack_from('<I',exe,60)[0]:][:6]==b'PE\0\0d\x86'
 assert ('VODKA-BUILD-ID:sant-31-'+rev+';').encode() in exe
 options=['LARP_S31_'+k for k in ('REFILL','PASSES','FIT','FIRST_USE','SUBMIT_US','COPY_ISLANDS','WATCH_BATCH')]
 for k in options+['LARP_S3_COST_EPOCH','LARP_S3_COPY_ORDER','LARP_S3_WATCH_SWEEP','LARP_TABLE_PAGES','LARP_RT_INDEXED','LARP_ALIAS_TILED','Sant-VI 3: driver profile writes unavailable']:
  assert k.encode()in exe,k
 for k in ['NvAPI_DRS_SetSetting','NvAPI_DRS_SaveSettings','S31_CATALOG','s31_copy_bench','s31_budget','SANT_S3_FIXTURE','S31_PROGRAMS','s31_fit_replay']:
  assert k.encode()not in exe,k
 for k in ['heaps/fit.rs','host/submit_probe.rs','watch/batch.rs','feedback/refill.rs']:
  assert k in (build/'vodka.d').read_text().replace('\\','/'),k
 assert sha(b/'resident.s3')==sha(a/'resident.s3')
 drs=[sha(Path('C:/ProgramData/NVIDIA Corporation/Drs')/f'nvdrsdb{i}.bin') for i in (0,1)]
 assert drs==json.load(open(a/'logs/exit.json'))['after']
 report=dict(revision=rev,base=base,exe=sha(b/'bin/vodka.exe'),runner=sha(build/'runner.exe'),files=len([p for p in b.rglob('*') if p.is_file()]),readers=len(readers),shaders=len(list((b/'bin/shader-replace').glob('*'))),options=options,paths=changed,drs=drs,patch=sha(delta),plan=sha(b/'resident.s3'),tests=sha(w/'logs'/f'checks-{short}.log'))
 print(report,flush=True)
 (ev/'audit.json').write_text(json.dumps(report,indent=2))
def freeze():
 result={}
 for p in sorted(kit.rglob('*')):
  if not p.is_file() or p==kit/'integridade.json':continue
  assert not p.is_symlink() and p.stat().st_nlink==1
  result[p.relative_to(kit).as_posix()]=sha(p)
 (kit/'integridade.json').write_text(json.dumps(result,indent=1))
 print('kit',len(result),sha(kit/'integridade.json'))
if __name__=='__main__':
 seal()
 if '--freeze' in sys.argv:freeze()
