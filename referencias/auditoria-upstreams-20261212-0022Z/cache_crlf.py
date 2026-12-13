import sys,os
from pathlib import Path
sys.path[:0]=[str(Path(__file__).parent),str(Path(__file__).parent/'deps')]
from audit import *
from blake3 import blake3 as hash3
import struct,csv
from functools import lru_cache
P=C/'partida/cache';B=P/'pipelines/blobs';V=P/'shaders'
def hash_blob(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def normalized(b):
 n=bytearray();i=0;dep=0;q=0;ws=True
 while i<len(b):
    ch=b[i];pair=b[i:i+2]
    if dep:
        if pair==b'/*':dep+=1;i+=2
        elif pair==b'*/':
            dep-=1;i+=2
            if not dep and not ws:n.append(32);ws=True
        else:i+=1
        continue
    if q:
        n.append(ch);i+=1
        if ch==92 and i<len(b):n.append(b[i]);i+=1;continue
        if ch==q:q=0
        ws=False;continue
    if pair==b'//':
        i=b.find(b'\n',i)
        if i<0:break
        continue
    if pair==b'/*':dep+=1;i+=2;continue
    if ch in (9,10,12,13,32):
        if not ws:n.append(32);ws=True
        i+=1;continue
    if ch==34 or (ch==39 and i+2<len(b) and (b[i+1]==92 or b[i+2]==39)):q=ch
    n.append(ch);ws=False;i+=1
 return bytes(n).rstrip(b' ')
def word(v):return struct.pack('<I',v)
def u64(v):return struct.pack('<Q',v)
def calc(tag):
 a=Path(tag)/'crates/larp-shader/src'
 lib=text(a/'lib.rs')
 paths=re.findall(r'include_str!\("([^"]+)"\)',lib.partition('pub fn sources()')[2].partition('\n}')[0])
 assert len(paths)>30
 h=hash3();d={}
 for loc in [a/n for n in paths]+[Path(tag)/'crates/larp-gpu/src/shader_cache.rs']:
    b=normalized(loc.read_bytes().replace(b'\r\n',b'\n').replace(b'\n',b'\r\n'))
    d[loc.relative_to(tag).as_posix()]=hash3(b).hexdigest();h.update(u64(len(b)));h.update(b)
 hh=h.hexdigest()
 h.update(word(1<<20)+word(999999)+word(606782)+b'\x01'+word(32)+word(0)+b'\x01')
 for name in re.findall(r'"(LARP_\w+)"',lib.partition('pub const SWITCHES:')[2].partition('];')[0]):h.update(name.encode()+b'=\x00')
 h.update(word(16383))
 return dict(inputs=d,source=hh,host=h.hexdigest())
def lookup(builds):
    files={p.parent.name+p.name for p in V.glob('??/*') if len(p.name)==62}
    data=(B.parent/'created-shaders.bin').read_bytes();i=8;cont={}
    while i<len(data):
        n=struct.unpack_from('<I',data,i)[0];i+=4
        b=data[i:i+n];i+=n;cont[hash3(b).hexdigest()[:16]]=b
    ids=json.loads(text('compute-ids.json'))
    by={}
    for tag,build in builds.items():
        h=hash3(b'shader.dxil'+bytes(1)+word(2)+bytes.fromhex(build['host'])+bytes([1,0])+bytes(32))
        by[tag]={}
        for sh,b in cont.items():
            k=h.copy().update(b).hexdigest()
            if k in files:by[tag][sh]=k
        print(tag,build['source'],build['host'],len(by[tag]),len(by[tag].keys()&ids.keys()))
    save('by-crlf.json',by)
if __name__=='__main__':
    builds={tag:calc(tag) for tag in ('sant','v55','v60')}
    save('builds-crlf.json',builds);lookup(builds)
