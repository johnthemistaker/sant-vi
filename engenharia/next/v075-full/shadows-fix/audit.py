import re,struct
from verify import *
from pathlib import Path
src=Path('apps/larp/src/subrender.rs').read_text()
pe=Path(read(build)['title'])
with pe.open('rb') as f:
 def fetch(off,n):
  f.seek(off)
  return f.read(n)
 start=struct.unpack('<I',fetch(0x3c,4))[0]
 assert fetch(start,4)==b'PE\x00\x00'
 sections=struct.unpack('<H',fetch(start+6,2))[0]
 soff=start+24+struct.unpack('<H',fetch(start+20,2))[0]
 mapping=[struct.unpack('<4I',fetch(soff+i*40+8,16)) for i in range(sections)]
 def read_rva(rva,n):
  off,=[raw+rva-base for size,base,rawsize,raw in mapping if base<=rva and rva+n<=base+rawsize]
  return fetch(off,n)
 checks=src[src.index('const SITE_P11_58:'):src.index('/// Subrender worker-queue scheduling mode')]
 entries=re.findall(r'name:\s*"([^"]+)",\s*rva:\s*(0x[\dA-Fa-f_]+),\s*expected:\s*&?\[([^\]]+)\]',checks)
 assert len(entries)==9
 for name,addr,values in entries:
  expected=bytes(int(x,16) for x in re.findall(r'0x[0-9a-fA-F]{2}',values))
  assert read_rva(int(addr,16),len(expected))==expected,name
  print(name,addr,len(expected),'OK')
for diff in work.glob('*.diff'):
 for name,blob in re.findall(r'diff --git a/(\S+) b/\S+\nindex \w+\.\.(\w+)',diff.read_text()):
  if name in ('apps/larp/src/subrender.rs','crates/larp-shader/tests/shadow_atlas.rs','crates/larp-gpu/tests/v072_cache_compat.rs','crates/larp-gpu/src/pieces.rs','README.md','docs/visual-regression.md','crates/larp-gpu/src/pipeline/host.rs'): continue
  b=Path(name).read_bytes().replace(b'\r\n',b'\n')
  actual=hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
  assert actual.startswith(blob),(actual,blob)
  print(name,blob,'OK')
before=sp.check_output(['git','show',old+':crates/larp-gpu/src/pieces.rs']).decode()
after=Path('crates/larp-gpu/src/pieces.rs').read_text()
def wave(s):
 return s[s.index('pub(crate) struct LivePiece'):s.index('pub(crate) fn report(')]
assert wave(before)==wave(after)
print('LivePiece and read protection unchanged')
