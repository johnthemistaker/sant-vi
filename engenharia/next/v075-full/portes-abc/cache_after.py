import os,hashlib,json,pathlib as p,sys
work=p.Path(__file__).parent
app=p.Path('C:/Sant-VI-dev/Sant-VI-Next')
def sha(path):
 with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
from concurrent.futures import ThreadPoolExecutor
def part(path):
 s=os.stat(path)
 return (s.st_size,s.st_mtime_ns,sha(path))
def snapshot():
 with ThreadPoolExecutor(12) as pool:
  return snapshot_using(pool)
def snapshot_using(pool):
 root=app/'partida/cache'
 count=size=0
 h=hashlib.sha256()
 for folder,dirs,files in os.walk(root,onerror=lambda e: (_ for _ in ()).throw(e)):
  dirs.sort()
  h.update((os.path.relpath(folder,root)+'\n').encode())
  names=sorted(files)
  for name,(n,t,digest) in zip(names,pool.map(part,[os.path.join(folder,name) for name in names])):
   h.update(f'{name}|{n}|{t}|{digest}\n'.encode())
   count+=1
   size+=n
 return dict(count=count,bytes=size,tree_sha256=h.hexdigest(),settings=sha(app/'partida/data/7952987A/settings.ini'),bindings=sha(app/'bin/bindings.ini'),profile=sha(app/'suporte/perfil.json'))
if __name__=='__main__':
 d=snapshot()
 print(d)
 (work/f'{sys.argv[1]}.json').write_text(json.dumps(d,indent=2))
 assert d==json.loads((work/'before.json').read_bytes())
