from pathlib import Path
import hashlib, json, os, shutil, sys, time

BASE = Path('S:/Sant-VI-dev/fase3-20261212/arquivo')
GROUPS = {
 'fase2': ['20261211-234652-c8ad9f56014c','20261211-235418-d7dcd4f0b24d','20261211-235847-7f895956fe61','20261212-000346-6a504ebd1401','20261212-001033-3c69b3798726','20261212-001613-0ef42c3e7cea','20261212-005039-135fbe1ec9c4'],
 'fase25': ['20261212-022452-397efbd180e1','20261212-023215-8c6a36a06e07','20261212-023921-656d0d3c1a46','20261212-025050-eb6bc1ad9945']}
def clean(p):
    p = Path(os.path.abspath(p))
    for x in [*reversed(p.parents), p]:
        if x.exists():
            st = x.lstat()
            if st.st_file_attributes & 0x400 or x.is_symlink():
                raise RuntimeError('ponto de reanalise: '+str(x))
    return p
def digest(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while True:
            b=f.read(1024*1024)
            if not b: break
            h.update(b)
    return h.hexdigest()
def walk(root):
    clean(root)
    if not root.is_dir(): raise RuntimeError('diretorio ausente: '+str(root))
    for d, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: (_ for _ in ()).throw(e)):
        dp=Path(d); clean(dp)
        for name in dirs: clean(dp/name)
        for name in files:
            p=dp/name; clean(p)
            if not p.is_file() or p.stat().st_nlink != 1: raise RuntimeError('arquivo especial ou hardlink: '+str(p))
            yield p
def main():
    records=[]; total=0
    for group, ids in GROUPS.items():
        for ident in ids:
            src=clean(Path('C:/Sant-VI-dev')/('fase2-20261212' if group=='fase2' else 'fase25-20261212')/'sessoes'/ident)
            dest=clean(BASE/group/ident)
            if not src.is_dir(): raise RuntimeError('sessao ausente: '+str(src))
            selected=[src/'inicio.json',src/'fim.json']
            for dirname in ['logs','data'] + (['cache/pipelines'] if group=='fase25' else []):
                root=src/dirname
                files=list(walk(root))
                (dest/dirname).mkdir(parents=True,exist_ok=True)
                for d, dirs, fs in os.walk(root, followlinks=False):
                    for name in dirs: (dest/(Path(d)/name).relative_to(src)).mkdir(parents=True,exist_ok=True)
                selected.extend(files)
            count=0; size=0
            for source in selected:
                clean(source)
                if not source.is_file() or source.stat().st_nlink != 1: raise RuntimeError('arquivo ausente/especial/hardlink: '+str(source))
                target=dest/source.relative_to(src)
                clean(target); target.parent.mkdir(parents=True,exist_ok=True)
                a=source.stat(); h1=digest(source)
                shutil.copy2(source,target)
                h2=digest(target); h3=digest(source); b=source.stat()
                if h1!=h2 or h1!=h3 or a.st_size!=b.st_size or a.st_mtime_ns!=b.st_mtime_ns or target.stat().st_size!=a.st_size:
                    raise RuntimeError('verificacao falhou: '+str(source))
                records.append({'sessao':group+'/'+ident,'caminho':str(source.relative_to(src)), 'bytes':a.st_size,'sha256':h1})
                count+=1; size+=a.st_size
            # Ensure neither source nor destination gained or lost files during copying.
            expected={str(p.relative_to(src)).lower() for p in selected}
            actual=set()
            for sub in ['logs','data'] + (['cache/pipelines'] if group=='fase25' else []):
                actual.update(str(p.relative_to(src)).lower() for p in walk(src/sub))
            actual.update(['inicio.json','fim.json'])
            if actual != expected: raise RuntimeError('conteudo da origem mudou: '+str(src))
            for sub in ['logs','data'] + (['cache/pipelines'] if group=='fase25' else []):
                dset={str(p.relative_to(dest)).lower() for p in walk(dest/sub)}
                sset={str(p.relative_to(src)).lower() for p in walk(src/sub)}
                if dset != sset: raise RuntimeError('contagem/conteudo divergente: '+str(dest/sub))
            total+=size
            print(f'COPIADO {group}/{ident}: {count} arquivos, {size} bytes',flush=True)
    out=BASE/'manifesto-sha256.json'
    out.write_text(json.dumps({'estado':'copia_global_verificada','total_arquivos':len(records),'total_bytes':total,'arquivos':records},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'COPIA GLOBAL VERIFICADA: {len(records)} arquivos, {total} bytes',flush=True)
if __name__=='__main__':
    try: main()
    except Exception as e:
        print('ERRO: '+repr(e),flush=True)
        sys.exit(1)
