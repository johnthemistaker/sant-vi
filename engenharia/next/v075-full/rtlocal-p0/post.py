from cache import *
from concurrent.futures import ThreadPoolExecutor
from audit import main
from verify import idle
root=app/'partida/cache'
def file_record(path):
 s=os.stat(path)
 digest=sha(path)
 t=os.stat(path)
 assert (s.st_size,s.st_mtime_ns)==(t.st_size,t.st_mtime_ns)
 return s.st_size,f'{os.path.basename(path)}|{s.st_size}|{s.st_mtime_ns}|{digest}\n'.encode()
def post():
 idle()
 count=size=0
 h=hashlib.sha256()
 with ThreadPoolExecutor(max_workers=8) as pool:
  for folder,dirs,files in os.walk(root,onerror=lambda e: (_ for _ in ()).throw(e)):
   dirs.sort()
   h.update((os.path.relpath(folder,root)+'\n').encode())
   for length,s in pool.map(file_record,(os.path.join(folder,f) for f in sorted(files))):
    h.update(s)
    count+=1
    size+=length
 data=dict(count=count,bytes=size,tree_sha256=h.hexdigest(),settings=sha(app/'partida/data/7952987A/settings.ini'),bindings=sha(app/'bin/bindings.ini'),profile=sha(app/'suporte/perfil.json'))
 print(data,flush=True)
 (work/'after.json').write_text(json.dumps(data,indent=2))
 main()
if __name__=='__main__': post()
