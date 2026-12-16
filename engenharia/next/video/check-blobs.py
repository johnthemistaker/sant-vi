import blake3,pathlib,concurrent.futures
from pathlib import Path
root=Path('C:/Sant-VI-dev/Sant-VI-Next/partida/cache/pipelines/blobs')
m=(root/'warm-manifest-v1.bin').read_bytes()
def check(s):
 p=root/s[:2]/s[2:];d=p.read_bytes()
 assert d[:8]==b'VICBLOB1' and int.from_bytes(d[8:16],'little')==len(d)-32 and d[16:32]==blake3.blake3(d[32:]).digest(16),s
 return len(d)-32
names=sorted(set(m[a+16:a+32].hex() for a in range(40,len(m),32)))
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 total=sum(pool.map(check,names))
print(len(names),total,'payloads BLAKE3 OK')
