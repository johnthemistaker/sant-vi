from pathlib import Path
import ctypes, json, os, shutil, subprocess, sys
import arquivo_f3 as a

kernel=ctypes.WinDLL('kernel32',use_last_error=True)
create=kernel.CreateFileW
create.argtypes=[ctypes.c_wchar_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p,ctypes.c_uint32,ctypes.c_uint32,ctypes.c_void_p]
create.restype=ctypes.c_void_p
close=kernel.CloseHandle
close.argtypes=[ctypes.c_void_p]
BAD=ctypes.c_void_p(-1).value
report={'removidas':[], 'puladas':[], 'erros':[]}
out=a.BASE/'relatorio-limpeza.json'
def save(): out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
def game_closed():
    r=subprocess.run(['pwsh','-NoProfile','-Command',"if (Get-Process -Name leonida,larp,'sant-vi-ng*',vereda,clancy,vodka -ErrorAction SilentlyContinue) { exit 1 }"],capture_output=True)
    if r.returncode: raise RuntimeError('jogo, runtime ou lancador em execucao')
def inspect_files(root):
    return list(a.walk(root))
def lock_no_writers(files):
    handles=[]
    try:
        for p in files:
            # Share reads and deletion, but refuse existing or future write handles.
            h=create(str(p),0x80000000,0x1|0x4,None,3,0x80,None)
            if h==BAD: raise OSError(ctypes.get_last_error(),'arquivo ocupado ou inacessivel',str(p))
            handles.append(h)
        return handles
    except Exception:
        for h in handles: close(h)
        raise
def main():
    manifest=json.loads((a.BASE/'manifesto-sha256.json').read_text(encoding='utf-8'))
    if manifest.get('estado')!='copia_global_verificada': raise RuntimeError('copia global nao verificada')
    game_closed()
    candidates=[]
    # Global preflight: all eleven sessions, all three exact subtrees, no links.
    for group, ids in a.GROUPS.items():
        for ident in ids:
            src=a.clean(Path('C:/Sant-VI-dev')/('fase2-20261212' if group=='fase2' else 'fase25-20261212')/'sessoes'/ident)
            fim=json.loads((src/'fim.json').read_text(encoding='utf-8'))
            ex=json.loads((src/'logs'/'exit.json').read_text(encoding='utf-8'))
            if not isinstance(fim,dict) or not isinstance(ex,dict) or not ex.get('end') or 'exit' not in ex: raise RuntimeError('sessao sem encerramento: '+str(src))
            for part in ('cache','data','temp'):
                p=src/part; a.clean(p)
                if not p.exists():
                    report['puladas'].append({'pasta':str(p),'motivo':'ausente'}); continue
                files=inspect_files(p)
                candidates.append((group,ident,src,p,files))
    # Data and phase25 pipeline snapshots must still equal the verified archive.
    for rec in manifest['arquivos']:
        group,ident=rec['sessao'].split('/')
        rel=Path(rec['caminho'])
        if rel.parts[0].lower()!='data' and not (group=='fase25' and len(rel.parts)>1 and rel.parts[0].lower()=='cache' and rel.parts[1].lower()=='pipelines'): continue
        src=Path('C:/Sant-VI-dev')/('fase2-20261212' if group=='fase2' else 'fase25-20261212')/'sessoes'/ident/rel
        dst=a.BASE/group/ident/rel
        if a.digest(src)!=rec['sha256'] or a.digest(dst)!=rec['sha256']: raise RuntimeError('copia alterada: '+str(src))
    indexed={(r['sessao'],r['caminho'].lower()) for r in manifest['arquivos']}
    for group,ident,src,p,files in candidates:
        for f in files:
            rel=f.relative_to(src); parts=rel.parts
            if parts[0].lower()=='data' or (group=='fase25' and len(parts)>1 and parts[0].lower()=='cache' and parts[1].lower()=='pipelines'):
                if (group+'/'+ident,str(rel).lower()) not in indexed: raise RuntimeError('arquivo novo apos copia: '+str(f))
    before=shutil.disk_usage('C:/').free
    for group,ident,src,p,files in candidates:
        try:
            game_closed()
            # Rescan for links, additions and changes immediately before removal.
            now=inspect_files(p)
            if set(now)!=set(files): raise RuntimeError('conteudo mudou apos preflight')
            handles=lock_no_writers(now)
            try:
                # File handles exclude writers while individual files are unlinked.
                sizes=sum(x.stat().st_size for x in now)
                for f in now: f.unlink()
            finally:
                for h in handles: close(h)
            # Directories are removed only after file handles have closed.
            for d, dirs, fs in os.walk(p,topdown=False,followlinks=False):
                if fs: raise RuntimeError('arquivos novos durante remocao: '+d)
                for sub in dirs:
                    q=Path(d)/sub; a.clean(q); q.rmdir()
            p.rmdir()
            report['removidas'].append({'pasta':str(p),'arquivos':len(now),'bytes_logicos':sizes})
        except Exception as e:
            report['puladas'].append({'pasta':str(p),'motivo':repr(e)})
        save()
    report['livre_C_antes_bytes']=before
    report['livre_C_depois_bytes']=shutil.disk_usage('C:/').free
    report['saldo_C_bytes']=report['livre_C_depois_bytes']-before
    report['livre_S_bytes']=shutil.disk_usage('S:/').free
    save()
    print(json.dumps(report,ensure_ascii=False,indent=2),flush=True)
if __name__=='__main__':
    try: main()
    except Exception as e:
        report['erros'].append(repr(e)); save(); print('ERRO: '+repr(e),flush=True); sys.exit(1)
