from pathlib import Path
import subprocess as sp
v=Path(__file__).parent;src=v.parent/'src'
for h in 'df5c08d2 f903b8d7 0149d095 04766f2a cfb21b3f 05231d08 50eb1f7a 4434c3fc da609f05 7ee4935f 8ae3a244 a9bd0495'.split():
 patch=sp.check_output(['git','-C',str(v/'clancy'),'show','--format=','-U3',h,'--','crates/clancy-gpu/src','crates/clancy-gpu/d3d12ma']).replace(b'crates/clancy-gpu',b'crates/larp-gpu')
 (v/(h+'.patch')).write_bytes(patch)
 print(h,len(patch),[l.split(b'/')[-1].decode()for l in patch.splitlines() if l.startswith(b'+++')])
 for f in [l[6:].decode()for l in patch.splitlines() if l.startswith(b'+++ b/')]:
  r=sp.run(['git','-C',str(src),'apply','--check','--ignore-space-change','--include='+f,str(v/(h+'.patch'))],capture_output=True)
  if r.returncode==0:print(' clean',f)