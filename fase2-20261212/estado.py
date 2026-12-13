"""Imagem privada por passagem. Nunca escreve na referência. Sem hardlinks ou reparse points."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import os,sys,hashlib,json,shutil,stat,re
source=Path('C:/Sant-VI-dev/runtime-20261211/partida')
sessions=Path('C:/Sant-VI-dev/fase2-20261212/sessoes')
def check(ok,x):
    if not ok: raise RuntimeError(str(x))
def direct(p):
    if p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:raise RuntimeError(p)
def chain(p):
    for d in [*reversed(p.parents),p]:direct(d)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def dump(p,d):
    with p.open('x',encoding='utf8',newline='\n') as f:json.dump(d,f,sort_keys=True,ensure_ascii=False)
def tree(root):
    chain(root)
    result={}
    def fail(e):raise e
    for sub in ('data','cache'):
        direct(root/sub)
        for base,dirs,files in os.walk(root/sub,onerror=fail):
            for name in dirs+files:direct(Path(base)/name)
            for name in files:
                p=Path(base)/name
                st=p.stat()
                check(stat.S_ISREG(st.st_mode),p)
                if root!=source:check(st.st_nlink==1,p)
                result[p.relative_to(root).as_posix()]=st.st_size
    return result
def inventory(root):
    sizes=tree(root)
    def row(rel):return (rel,[sizes[rel],sha(root/rel)])
    with ThreadPoolExecutor(4) as ex:return dict(ex.map(row,sizes))
def inspect(pin,full=False):
    chain(source)
    check(len([k for k in pin if k.startswith('cache/pipelines/blobs/')])==3736,'blobs')
    check(any(k.startswith('data/7952987A/saves/') and k.endswith('/manifest') for k in pin),'save')
    for rel in ('cache/pipelines/created-pipelines.bin','cache/pipelines/created-shaders.bin','cache/pipelines/first-use-v1.txt','cache/pipelines/quad-pipelines.txt'):
        p=source/rel
        chain(p)
        check([p.stat().st_size,sha(p)]==pin[rel],p)
    if full:check(inventory(source)==pin,'A referência mudou.')
    size=sum(v[0] for v in pin.values())
    check(shutil.disk_usage(sessions.parent).free>size+4096*len(pin)+3*2**30,'Pouco espaço no SSD para mais uma passagem')
    return size
def clone(pin,run):
    check(tree(source)=={k:v[0] for k,v in pin.items()},'A referência mudou.')
    run.mkdir()
    for sub in ('data','cache','temp','logs'):(run/sub).mkdir()
    def one(rel):
        a,b=source/rel,run/rel
        b.parent.mkdir(exist_ok=True,parents=True)
        h=hashlib.sha256()
        with a.open('rb') as r,b.open('xb') as w:
            while buf:=r.read(1024*1024):
                h.update(buf)
                w.write(buf)
        check(not a.samefile(b) and [b.stat().st_size,h.hexdigest()]==pin[rel],rel)
        shutil.copystat(a,b)
    with ThreadPoolExecutor(4) as ex:list(ex.map(one,pin))
    before=inventory(run)
    check(before==pin,'Cópia incompleta ou divergente')
    dump(run/'inicio.json',before)
if __name__=='__main__':
    check(len(sys.argv)==3 and sys.argv[1] in ('seco','copiar','fim'),'modo')
    mode,key=sys.argv[1:]
    check(re.fullmatch(r'[0-9]{8}-[0-9]{6}-[a-f0-9]{12}',key),key)
    pin=json.loads(Path(__file__).with_name('estado.json').read_text(encoding='utf8'))
    chain(sessions)
    run=sessions/key
    if mode=='fim':
        after=inventory(run)
        dump(run/'fim.json',after)
        print(json.dumps({'files':len(after),'changed':sum(after.get(k)!=pin.get(k) for k in pin.keys()|after.keys())}))
    else:
        check(not os.path.lexists(run),run)
        size=inspect(pin)
        if mode=='copiar':clone(pin,run)
        print(json.dumps({'files':len(pin),'bytes':size,'blobs':3736,'mode':mode}))
