"""Arquiva uma pasta do C: no D: com conferência, e só então (se pedido) alivia ou remove a origem.

Uso:
  python -I -X utf8 arquivar.py ORIGEM DESTINO --modo copia|zip --registro MOVIMENTACOES.tsv
         [--remover-origem] [--aliviar-mb N] [--nota TEXTO]

  copia  DESTINO é uma pasta: cada arquivo é copiado (SHA-256 calculado na leitura), gravado como .parcial, fsync,
         renomeado; depois tudo é relido do DESTINO e comparado. Datas preservadas.
  zip    DESTINO é um .zip (sem compressão, ZIP64): cada membro com o SHA-256 da origem; depois o zip é reaberto e
         cada membro relido e comparado. Melhor para pastas com dezenas de milhares de arquivos pequenos.

  Em ambos, DESTINO + '.manifesto.tsv' lista tipo, caminho, bytes, data, sha256 (e o alvo das junções, que não são
  seguidas nem copiadas: ficam só registradas).

  --remover-origem  só depois da conferência completa: apaga a pasta de origem (junções internas são desfeitas sem
                    tocar no alvo).
  --aliviar-mb N    em vez de remover tudo: apaga da origem só os arquivos maiores que N MiB e deixa ARQUIVADO-NO-D.txt
                    com o destino e a lista do que saiu (os resumos pequenos continuam nos dois discos).
Qualquer erro de leitura ou gravação para o processo antes de remover qualquer coisa.
"""
import argparse
import datetime as dt
import hashlib
import os
import shutil
import stat
import sys
import time
import zipfile

CHUNK = 8 * 2**20


def walk(root, skip=()):
    """(tipo, relativo, caminho, stat ou alvo) sem seguir junções nem links; pula os relativos em skip."""
    skip = {x.lower().strip(os.sep) for x in skip}
    stack = ['']
    while stack:
        rel = stack.pop()
        with os.scandir(os.path.join(root, rel) if rel else root) as it:
            for e in it:
                r = os.path.join(rel, e.name) if rel else e.name
                if r.lower() in skip:
                    continue
                if e.is_junction() or e.is_symlink():
                    try:
                        target = os.readlink(e.path)
                    except OSError:
                        target = '?'
                    yield 'juncao', r, e.path, target
                elif e.is_dir(follow_symlinks=False):
                    yield 'pasta', r, e.path, None
                    stack.append(r)
                else:
                    yield 'arquivo', r, e.path, e.stat(follow_symlinks=False)


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb', buffering=0) as f:
        while True:
            b = f.read(CHUNK)
            if not b:
                return h.hexdigest()
            h.update(b)


def log(reg, acao, origem, destino, nbytes, verif):
    new = not os.path.exists(reg)
    with open(reg, 'a', encoding='utf-8') as f:
        if new:
            f.write('data\tacao\torigem\tdestino\tbytes\tverificacao\n')
        f.write(f'{dt.datetime.now().isoformat(timespec="seconds")}\t{acao}\t{origem}\t{destino}\t{nbytes}\t{verif}\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('origem')
    ap.add_argument('destino')
    ap.add_argument('--modo', choices=('copia', 'zip'), required=True)
    ap.add_argument('--registro', required=True)
    ap.add_argument('--remover-origem', action='store_true')
    ap.add_argument('--aliviar-mb', type=float)
    ap.add_argument('--nota', default='')
    ap.add_argument('--excluir', action='append', default=[], help='caminho relativo à origem que fica de fora')
    a = ap.parse_args()
    src, dst = os.path.abspath(a.origem), os.path.abspath(a.destino)
    if not os.path.isdir(src):
        sys.exit(f'origem não é pasta: {src}')
    if os.path.exists(dst) and (a.modo == 'zip' or os.listdir(dst)):
        sys.exit(f'destino já existe e não está vazio: {dst} (não sobrescrevo)')
    t0 = time.time()
    if a.excluir and (a.remover_origem or a.aliviar_mb is not None):
        sys.exit('--excluir só vale para cópia sem remoção')
    entries = list(walk(src, [x.replace('/', os.sep) for x in a.excluir]))
    files = [x for x in entries if x[0] == 'arquivo']
    total = sum(x[3].st_size for x in files)
    print(f'{src}: {len(files)} arquivos, {total / 2**30:.2f} GiB, {sum(1 for x in entries if x[0] == "juncao")} junções', flush=True)
    manifest = []
    done = 0
    if a.modo == 'copia':
        os.makedirs(dst, exist_ok=True)
        for kind, rel, path, info in entries:
            if kind == 'pasta':
                os.makedirs(os.path.join(dst, rel), exist_ok=True)
            elif kind == 'juncao':
                manifest.append(('juncao', rel, '', '', '', info))
        for kind, rel, path, st in files:
            out = os.path.join(dst, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            h = hashlib.sha256()
            with open(path, 'rb', buffering=0) as fi, open(out + '.parcial', 'wb', buffering=0) as fo:
                while True:
                    b = fi.read(CHUNK)
                    if not b:
                        break
                    h.update(b)
                    fo.write(b)
                fo.flush()
                os.fsync(fo.fileno())
            os.replace(out + '.parcial', out)
            os.utime(out, ns=(st.st_atime_ns, st.st_mtime_ns))
            manifest.append(('arquivo', rel, st.st_size, st.st_mtime_ns, h.hexdigest(), ''))
            done += st.st_size
            if len(manifest) % 2000 == 0:
                print(f'  copiado {done / 2**30:.2f}/{total / 2**30:.2f} GiB ({time.time() - t0:.0f} s)', flush=True)
        bad = []
        for m in manifest:
            if m[0] != 'arquivo':
                continue
            p = os.path.join(dst, m[1])
            if not os.path.exists(p) or os.path.getsize(p) != m[2] or sha_file(p) != m[4]:
                bad.append(m[1])
    else:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with zipfile.ZipFile(dst + '.parcial', 'w', zipfile.ZIP_STORED, allowZip64=True) as z:
            for kind, rel, path, info in entries:
                if kind == 'juncao':
                    manifest.append(('juncao', rel, '', '', '', info))
                elif kind == 'pasta':
                    zi = zipfile.ZipInfo(rel.replace(os.sep, '/') + '/')
                    z.writestr(zi, b'')
            for kind, rel, path, st in files:
                zi = zipfile.ZipInfo(rel.replace(os.sep, '/'),
                                     max(time.localtime(st.st_mtime)[:6], (1980, 1, 1, 0, 0, 0)))
                zi.compress_type = zipfile.ZIP_STORED
                zi.file_size = st.st_size
                h = hashlib.sha256()
                with open(path, 'rb', buffering=0) as fi, z.open(zi, 'w', force_zip64=True) as fo:
                    while True:
                        b = fi.read(CHUNK)
                        if not b:
                            break
                        h.update(b)
                        fo.write(b)
                manifest.append(('arquivo', rel, st.st_size, st.st_mtime_ns, h.hexdigest(), ''))
                done += st.st_size
                if len(manifest) % 5000 == 0:
                    print(f'  no zip {done / 2**30:.2f}/{total / 2**30:.2f} GiB ({time.time() - t0:.0f} s)', flush=True)
        with open(dst + '.parcial', 'rb+') as f:
            os.fsync(f.fileno())
        os.replace(dst + '.parcial', dst)
        bad = []
        want = {m[1].replace(os.sep, '/'): m for m in manifest if m[0] == 'arquivo'}
        with zipfile.ZipFile(dst) as z:
            names = set()
            for zi in z.infolist():
                if zi.is_dir():
                    continue
                names.add(zi.filename)
                m = want.get(zi.filename)
                h = hashlib.sha256()
                with z.open(zi) as f:
                    while True:
                        b = f.read(CHUNK)
                        if not b:
                            break
                        h.update(b)
                if not m or h.hexdigest() != m[4] or zi.file_size != m[2]:
                    bad.append(zi.filename)
            bad += [n for n in want if n not in names]
    with open(dst + '.manifesto.tsv', 'w', encoding='utf-8') as f:
        f.write(f'# origem\t{src}\n# destino\t{dst}\n# modo\t{a.modo}\n# quando\t{dt.datetime.now().isoformat(timespec="seconds")}\n')
        if a.nota:
            f.write(f'# nota\t{a.nota}\n')
        f.write('tipo\tcaminho\tbytes\tmtime_ns\tsha256\talvo\n')
        for m in manifest:
            f.write('\t'.join(str(x) for x in m) + '\n')
    secs = time.time() - t0
    if bad:
        log(a.registro, f'arquivar-{a.modo}', src, dst, total, f'FALHOU: {len(bad)} divergentes; origem intacta')
        print(f'CONFERÊNCIA FALHOU em {len(bad)} arquivos (ex.: {bad[:5]}); a origem ficou intacta.')
        sys.exit(2)
    verif = f'{len(files)} arquivos conferidos por SHA-256 no destino ({secs:.0f} s)'
    print(verif, flush=True)
    if a.remover_origem:
        def onerror(func, path, exc):
            os.chmod(path, stat.S_IWRITE)
            func(path)
        shutil.rmtree(src, onexc=onerror)
        log(a.registro, f'mover-{a.modo}', src, dst, total, verif + ('; origem removida' if not os.path.exists(src) else '; ORIGEM AINDA EXISTE'))
        print('origem removida' if not os.path.exists(src) else 'ATENÇÃO: a origem ainda existe')
    elif a.aliviar_mb is not None:
        lim = a.aliviar_mb * 2**20
        gone = [m for m in manifest if m[0] == 'arquivo' and m[2] > lim]
        for m in gone:
            os.remove(os.path.join(src, m[1]))
        freed = sum(m[2] for m in gone)
        with open(os.path.join(src, 'ARQUIVADO-NO-D.txt'), 'w', encoding='utf-8') as f:
            f.write(f'Cópia completa e conferida (SHA-256) em {dst} ({dt.date.today()}).\n')
            f.write(f'Saíram daqui só os arquivos maiores que {a.aliviar_mb:g} MiB; os demais continuam nos dois discos.\n')
            f.write('caminho\tbytes\tsha256\n')
            for m in gone:
                f.write(f'{m[1]}\t{m[2]}\t{m[4]}\n')
        log(a.registro, f'aliviar-{a.modo}', src, dst, freed, verif + f'; {len(gone)} arquivos > {a.aliviar_mb:g} MiB removidos da origem')
        print(f'aliviado: {len(gone)} arquivos, {freed / 2**30:.2f} GiB')
    else:
        log(a.registro, f'copiar-{a.modo}', src, dst, total, verif + '; origem mantida (cópia independente)')


if __name__ == '__main__':
    main()
