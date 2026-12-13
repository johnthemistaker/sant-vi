from replay import *
import struct
src={p.read_bytes():p.stem for p in (w/'profile-dxil').glob('*.dxil')}
found={}
with zipfile.ZipFile(s/'arquivo-bancada/s3-replay08.zip')as z:
 for f in z.infolist():
  if not f.filename.startswith('cache/shaders/') or not any(n+12<=f.file_size<n+65536 for n in map(len,src)):continue
  with z.open(f) as fd:
   h=fd.read(12)
   if h[:4]!=b'VSH1':continue
   _,stage,n=struct.unpack('<4sII',h)
   if not any(n==len(x)for x in src):continue
   dx=fd.read(n)
   for b,k in src.items():
    if n==len(b) and dx[20:]==b[20:]:found.setdefault(k,[]).append([f.filename,stage,n,dx[:20].hex()])
print(found)
(w/'evidence/vsh1-04.json').write_text(json.dumps(found,indent=2))


