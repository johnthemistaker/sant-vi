"""Build the sealed, stand-alone support files without any stored shaders or driver payload."""
import shutil,sys,json,gzip,hashlib,os,stat
from pathlib import Path
from training import root,ab as ref,sha,table
from learn import epoch
ssd=Path('C:/Sant-VI-dev/fase25-20261212')
base=ssd/'AB'
schema='55aa18cbcdf523cfb15571d6884953c7bdd6e209c1ce8823cf7db1c30e9509f8'
def check(p):
 for d in list(p.parents)+[p]:
  if os.path.lexists(d):assert not d.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,d
def write(path,data):
 check(path)
 path.parent.mkdir(exist_ok=True,parents=True)
 if isinstance(data,str):data=data.encode('utf8')
 if path.exists():assert path.read_bytes()==data,path
 else:
  with path.open('xb') as f:f.write(data)
def support():
 check(ssd)
 (ssd/'sessoes').mkdir(exist_ok=True)
 assert epoch()==schema
 for name in ['consultar-perfil.py','estado.json']:
  write(base/name,(ref/name).read_bytes())
 write(base/'estado.py',(ref/'estado.py').read_text(encoding='utf8').replace('fase2-20261212/sessoes','fase25-20261212/sessoes'))
 kit=base/'aprendizado'
 for name in ['__init__.py','blake3.cp312-win_amd64.pyd']:
  write(kit/'blake3'/name,(root.parent/'auditoria-upstreams-20261212-0022Z/deps/blake3'/name).read_bytes())
 write(kit/'catalog.json.gz',gzip.compress(json.dumps(table(),separators=(',',':')).encode(),mtime=0))
 write(kit/'evidence/selection.json',(root/'evidence/selection.json').read_bytes())
 lib=(root/'training.py').read_text(encoding='utf8')
 helpers=lib[lib.index('def recipe('):lib.index('def ts(')]
 code="""import sys,hashlib,json,gzip
from pathlib import Path
from blake3 import blake3
root=Path(__file__).resolve().parent
ab=root.parent
store=None
def digest(b):return blake3(b).hexdigest()
def identity(key,q):return digest((key+' quad mask').encode())[:32] if q else key
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table():
    index=json.loads(gzip.decompress((root/'catalog.json.gz').read_bytes()))
    assert len(index)==83510
    return index
"""
 write(kit/'training.py',code+helpers)
 script=(root/'learn.py').read_text(encoding='utf8').replace('from training import','sys.path.insert(0,str(Path(__file__).resolve().parent))\nfrom training import')
 write(kit/'learn.py',script)
 print('metadata',sha(kit/'catalog.json.gz'),schema)
if __name__=='__main__':support()
