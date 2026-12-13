from pathlib import Path
import json,hashlib,os,sys
lab=Path(__file__).resolve().parent
ref=Path("C:/Sant-VI-dev/runtime-20261211")
orig=Path("S:/Sant-VI-dev/runtime-20261211/src")
sys.path.insert(0,"S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z/deps")
from blake3 import blake3
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def files(root):
 for d,ds,fs in os.walk(root):
  for f in ds+fs:
   p=Path(d)/f
   assert not p.lstat().st_file_attributes&1024,p
  for f in fs:yield Path(d)/f
def check():
 c=ref/'partida/cache'
 assert not c.lstat().st_file_attributes&1024
 a={}
 for p in files(c):
  a[p.relative_to(c).as_posix()]=sha(p)
 blobs=sorted((p.stat().st_mtime_ns//1000,p.parent.name+p.name) for p in files(c/'pipelines/blobs'))
 old={k:t for t,k in blobs[:3529]}
 print(len(blobs),len(a),hashlib.sha256(''.join('%s %d\n'%(k,old[k]) for k in sorted(old)).encode()).hexdigest(),flush=True)
 assert hashlib.sha256(''.join('%s %d\n'%(k,old[k]) for k in sorted(old)).encode()).hexdigest()=='59a84566388897637a99a3c1bdf952ddd67ce82a1a8b650085dcece3048cb825'
 for _,k in blobs:
  b=(c/'pipelines/blobs'/k[:2]/k[2:]).read_bytes()
  assert b[:8]==b'VICBLOB1' and len(b)==32+int.from_bytes(b[8:16],'little') and b[16:32]==blake3(b[32:]).digest()[:16]
 for p in list((orig/'crates/larp-shader').rglob('*'))+[orig/'crates/larp-gpu/src/shader_cache.rs']:
  if p.is_file():assert p.read_bytes()==(lab/'src'/p.relative_to(orig)).read_bytes(),p
 manifest=json.loads((ref/'candidata/manifest.json').read_text(encoding='utf-8-sig'))
 for f in manifest['files']:assert sha(ref/'candidata'/f['name'])==f['sha256'].lower()
 a['exe']=sha(ref/'candidata/bin/vodka.exe')
 a['drs']=sha(Path('C:/ProgramData/NVIDIA Corporation/Drs/nvdrsdb0.bin'))
 dst=lab/'evidence/control.json'
 if dst.exists():assert json.loads(dst.read_text())==a
 else: dst.write_text(json.dumps(a,sort_keys=True))
 print("Verified",len(manifest['files']),"package files and translator bytes",sha(dst))
if __name__=='__main__':check()
