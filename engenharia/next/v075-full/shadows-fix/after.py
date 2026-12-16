from cache import *
from concurrent.futures import ThreadPoolExecutor
root=app/'partida/cache'
def item(pair):
 folder,name=pair
 full=os.path.join(folder,name)
 s=os.stat(full)
 return s.st_size,f'{name}|{s.st_size}|{s.st_mtime_ns}|{sha(full)}\n'.encode()
count=size=0
h=hashlib.sha256()
with ThreadPoolExecutor(8) as pool:
 for folder,dirs,files in os.walk(root,onerror=lambda e: (_ for _ in ()).throw(e)):
  dirs.sort()
  h.update((os.path.relpath(folder,root)+'\n').encode())
  for length,record in pool.map(item,((folder,name) for name in sorted(files)),buffersize=128) if sys.version_info>=(3,14) else pool.map(item,((folder,name) for name in sorted(files))):
   h.update(record)
   count+=1
   size+=length
d=dict(count=count,bytes=size,tree_sha256=h.hexdigest(),settings=sha(app/'partida/data/7952987A/settings.ini'),bindings=sha(app/'bin/bindings.ini'),profile=sha(app/'suporte/perfil.json'))
print(d)
(work/'after.json').write_text(json.dumps(d,indent=2))
assert d==json.loads((work/'before.json').read_bytes())
