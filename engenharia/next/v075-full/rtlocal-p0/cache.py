import os,hashlib,json,pathlib as p,sys
work=p.Path(__file__).parent
app=p.Path('C:/Sant-VI-dev/Sant-VI-Next')
def sha(path):
 with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def snapshot():
 root=app/'partida/cache'
 count=size=0
 h=hashlib.sha256()
 for folder,dirs,files in os.walk(root,onerror=lambda e: (_ for _ in ()).throw(e)):
  dirs.sort()
  h.update((os.path.relpath(folder,root)+'\n').encode())
  for name in sorted(files):
   path=os.path.join(folder,name)
   s=os.stat(path)
   h.update(f'{name}|{s.st_size}|{s.st_mtime_ns}|{sha(path)}\n'.encode())
   count+=1
   size+=s.st_size
 return dict(count=count,bytes=size,tree_sha256=h.hexdigest(),settings=sha(app/'partida/data/7952987A/settings.ini'),bindings=sha(app/'bin/bindings.ini'),profile=sha(app/'suporte/perfil.json'))
if __name__=='__main__':
 d=snapshot()
 print(d)
 (work/f'{sys.argv[1]}.json').write_text(json.dumps(d,indent=2))
