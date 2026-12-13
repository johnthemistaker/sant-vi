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
    b=normalized(loc.read_bytes().replace(b'\r\n',b'\n'))
    d[loc.relative_to(tag).as_posix()]=hash3(b).hexdigest();h.update(u64(len(b)));h.update(b)
 hh=h.hexdigest()
 h.update(word(1<<20)+word(999999)+word(606782)+b'\x01'+word(32)+word(0)+b'\x01')
 for name in re.findall(r'"(LARP_\w+)"',lib.partition('pub const SWITCHES:')[2].partition('];')[0]):h.update(name.encode()+b'=\x00')
 h.update(word(16383))
 return dict(inputs=d,source=hh,host=h.hexdigest())
def audit():
 snaps=json.loads(text(A/'inventario-cache.json'));before={k:t for t,k in snaps['blobs']}
 now={};sz=0;problems=[];content=collections.defaultdict(list);heads=collections.Counter()
 for folder in sorted(B.iterdir()):
    if not re.fullmatch('[0-9a-f]{2}',folder.name):continue
    for p in sorted(folder.iterdir()):
        k=p.parent.name+p.name
        if not re.fullmatch('[0-9a-f]{32}',k):continue
        data=p.read_bytes();now[k]=p.stat().st_mtime_ns//1000;sz+=len(data)
        if data[:8]!=b'VICBLOB1' or data[8:16]!=u64(len(data)-32) or data[16:32]!=hash3(data[32:]).digest()[:16]:problems.append(k)
        content[data[16:32]].append(k);heads[data[32:48].hex()]+=1
 sha=hashlib.sha256(''.join('%s %d\n'%(k,now[k]) for k in sorted(now)).encode('ascii')).hexdigest()
 counts=dict(total=len(now),bytes=sz,invalid=problems,unique_payloads=len(content),hdr=heads.most_common(5),delta=len(now.keys()-before.keys()),prior_changed=sum(t!=now.get(k) for k,t in before.items()),metadata_sha256=sha)
 print(counts,flush=True)
 save('cache-check.json',counts)
 builds={}
 for tag in ['sant','base','v55','v60']:
    builds[tag]=calc(tag)
    print(tag,builds[tag]['source'],builds[tag]['host'],[k for k,v in builds[tag]['inputs'].items() if builds['sant']['inputs'].get(k)!=v],flush=True)
 save('build-check.json',builds)
 files={p.parent.name+p.name:p for p in V.glob('??/*') if len(p.name)==62}
 vcount=collections.Counter()
 for k,p in files.items():
    with p.open('rb') as f:hdr=f.read(12)
    if hdr[:4]==b'VSH1': vcount[str(struct.unpack_from('<I',hdr,4)[0])]+=1
 print('translations',len(files),vcount)
 data=(B.parent/'created-shaders.bin').read_bytes();assert data[:8]==b'VICPSHD1';i=8;containers={}
 while i<len(data):
    n=struct.unpack_from('<I',data,i)[0];i+=4
    b=data[i:i+n];i+=n;assert len(b)==n
    containers[hash3(b).hexdigest()[:16]]=b
 ids={};hist=text(B.parent/'first-use-v1.txt').splitlines()[1:]
 seed=text(C/'candidata/first-use-seed.txt').splitlines()[1:]
 for line in text(S.parent/'pso-20261211/metadata/catalog.tsv').splitlines():
    k,kind,sh=line.split()
    if kind=='C':
        assert hash3(b'compute'+sh.encode()).hexdigest()[:32]==k
        ids[sh]=k
 print('containers',len(containers),'compute',len(ids),'missing',len(ids.keys()-containers.keys()))
 index={}
 for tag in ['sant','v55','v60']:
    h=hash3(b'shader.dxil\0'+word(2)+bytes.fromhex(builds[tag]['host'])+b'\x01\x00'+bytes(32))
    index[tag]={}
    for sh,b in containers.items():
        k=h.copy().update(b).hexdigest()
        if k in files:index[tag][sh]=k
    print('zero-rules',tag,len(index[tag]),len(index[tag].keys()&ids.keys()))
 save('shader-ids.json',index)
 save('compute-ids.json',{sh:dict(key=k,inHist=hist.index(k)+1 if k in hist else 0,seed=seed.index(k)+1 if k in seed else 0) for sh,k in ids.items()})
if __name__=='__main__':audit()

