from pathlib import Path
import json,subprocess,os,hashlib,sys,re,collections
W=Path(__file__).resolve().parent
S=Path('S:/Sant-VI-dev/runtime-20261211'); SRC=S/'src'
A=S/'analise-runs-1952-1959'
C=Path('C:/Sant-VI-dev/runtime-20261211')
os.chdir(W)
sys.stdout.reconfigure(encoding='utf8')
def git(repo,*args,ok=(0,),raw=False,env=None):
    p=subprocess.run(['git','--no-pager','--no-optional-locks','-C',str(repo),*args],capture_output=True,env=env)
    if p.returncode not in ok: raise ValueError((repo,args,p.returncode,p.stderr.decode('utf8','replace')[:300]))
    return p.stdout if raw else p.stdout.decode('utf8','replace')
def text(path):return Path(path).read_text(encoding='utf-8-sig',errors='replace')
def write(path,body):
    path=Path(path).resolve()
    assert path.is_relative_to(W)
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(body,encoding='utf8')
def save(p,d):write(p,json.dumps(d,ensure_ascii=False,indent=2))
def snap(label,repo,ref):
    dest=W/label
    sha=git(repo,'rev-parse',ref+'^{commit}').strip()
    listing=git(repo,'ls-tree','-r','-z',sha).split('\0')
    seen=set();todo=[]
    for item in listing:
        if not item:continue
        meta,name=item.split('\t',1);mode,typ,obj=meta.split()
        if typ!='blob' or mode not in ['100644','100755']:continue
        if Path(name).suffix.lower() not in ('.rs','.hlsl','.hlsli','.h','.cpp','.c','.toml','.md','.txt','.json','.cmake','.lock','.inl','.glsl','.wgsl','.ps1','.ts','.py','.in','.ini','.yml','.asm','.def') and not name in ['NOTICE','VERSION','LICENSE']:continue
        if any(k in name for k in ['\\',':','..','\n','\r']) or not (dest/name).resolve().is_relative_to(dest):continue
        if name.lower() in seen:continue
        seen.add(name.lower());todo.append((obj,name))
    info=git(repo,'log','-1','--format=%H %cI %s',sha).strip()
    p=subprocess.Popen(['git','-C',str(repo),'cat-file','--batch'],stdin=subprocess.PIPE,stdout=subprocess.PIPE)
    for obj,name in todo:
        p.stdin.write(obj.encode()+b'\n');p.stdin.flush()
        header=p.stdout.readline().split();n=int(header[2]);data=p.stdout.read(n);assert p.stdout.read(1)==b'\n'
        assert hashlib.sha1(b'blob '+str(n).encode()+b'\0'+data).hexdigest()==obj
        target=dest/name;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(data)
    p.stdin.close();assert p.wait()==0
    print(label,info,len(todo),flush=True)
    write('trees/'+label+'.txt',info+'\n'+''.join(o+' '+n+'\n' for o,n in todo))
def trees():
    for tag,repo,commit in [('base','vodka.git','9ce1d887'),('sant',SRC,'3ebf188'),('v55','vodka.git','8c65543e'),('v60','vodka.git','88d765f7'),('c77','clancy.git','6bc28caf'),('lr','larp.git','01a59134'),('lm','larp.git','12419e16')]:
        snap(tag,repo,commit)
def merge():
    env=os.environ.copy()
    env['GIT_ALTERNATE_OBJECT_DIRECTORIES']=git(SRC,'rev-parse','--path-format=absolute','--git-path','objects').strip()
    for ref in ['9ce1d887','79a6612','901ec6c','8c65543e','ec760fe','505b2e6','3fa131b','c0014e1','05788f5','a446760','7240810','3db3d95','88d765f7']:
        b=git('vodka.git','merge-base',ref,'3ebf188',env=env).strip()
        out=git('vodka.git','merge-tree','--write-tree','--name-only','3ebf188',ref,ok=(0,1),env=env)
        write(f'merge/{ref}.txt',out)
        print(ref,b[:8],out.splitlines()[0][:10],out.partition('\n')[2].split('\n\n')[0][:850].replace('crates/larp-gpu/src/','').replace('\n',', '))
if __name__=='__main__':
    for op in sys.argv[1:]:
        if op=='trees':trees()
        if op=='merge':merge()

