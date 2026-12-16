from verify import *
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
def fingerprint(root):
 assert root.is_dir()
 start=hashlib.sha256()
 files=sorted(f for f in root.rglob('*') if f.is_file())
 with ThreadPoolExecutor(6) as pool:
  for f,h in zip(files,pool.map(sha,files)):
   start.update(f'{f.relative_to(root)}|{h}\n'.encode())
 return [len(files),sum(f.stat().st_size for f in files),start.hexdigest()]
def measure():
 save_dir=Path(read(work/'pre-plans.json')['series-s']['plan']['save'])
 settings=Path(read(work/'pre-plans.json')['series-s']['plan']['settings'])
 out={n:fingerprint(app/n) for n in ['mods-trainer','biblioteca-mods','partida/data/7952987A/saves']}
 out['active_save']=fingerprint(save_dir)
 out['active_settings']=sha(settings)
 out['dlssnr']=sha(app/'bin/dlss/nvngx_dlssnr.dll')
 out['bindings']=sha(bindings)
 out['profile']=sha(profile)
 out['settings']=sha(ini)
 return out
if __name__=='__main__':
 out=measure()
 print(out)
 dest=work/'preserved-before.json'
 if dest.exists():
  save(work/'preserved-after.json',out)
  assert read(dest)==out
 else:save(dest,out)
