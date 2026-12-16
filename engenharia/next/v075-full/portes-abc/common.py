from pathlib import Path
import sys,os
m,d=map(Path,sys.argv[1:3])
g=Path('crates/larp-gpu/src')
h=Path('crates/larp-hle/src')
ld=Path('crates/larp-loader/src')
app=Path('apps/larp/src')
work=Path(__file__).parent
target=Path(os.environ['CARGO_TARGET_DIR'])
def read(f):return Path(f).read_text(encoding='utf8')
def save(f,s):
 f=Path(f)
 e='\r\n' if f.exists() and b'\r\n' in f.read_bytes() else '\n'
 f.write_bytes(s.replace('\n',e).encode())
def sub(f,a,b,n=1):
 s=read(f)
 assert s.count(a)==n,(f,a,s.count(a))
 save(f,s.replace(a,b))
def lines(f,start,end):
 return ''.join(read(f).splitlines(True)[start-1:end])
