"""Confere uma cópia arquivo por arquivo: mesmo tamanho e mesmo SHA-256.

Uso: python -I conferir_copia.py <origem> <destino> <relatorio.tsv> [pasta_excluida ...]

A origem é lida normalmente e o destino é lido sem o cache do Windows
(FILE_FLAG_NO_BUFFERING). Assim, o que se compara é o que foi de fato gravado
no disco de destino, e não a cópia que ficou na memória. Pastas com os nomes
excluídos (em qualquer nível; aceita curingas como target*) e junções são ignoradas, como no robocopy /XD /XJ.
Sai com código 0 só se todos os arquivos conferirem.
"""
import ctypes
import fnmatch
import hashlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leitura_direta import sha256_direto  # noqa: E402

try:
    k32 = ctypes.windll.kernel32
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00100000)
except Exception:
    pass

src, dst, out = sys.argv[1], sys.argv[2], sys.argv[3]
excl = {x.lower() for x in sys.argv[4:]}
REPARSE = 0x400


def sha256_normal(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            b = fh.read(8 << 20)
            if not b:
                return h.hexdigest()
            h.update(b)


ok = bad = 0
total = 0
with open(out, "w", encoding="utf-8") as rep:
    rep.write("relativo\tbytes\tsha256\tresultado\n")
    for dirpath, dirnames, filenames in os.walk(src):
        keep = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            st = os.stat(full, follow_symlinks=False)
            if any(fnmatch.fnmatch(d.lower(), e) for e in excl) or getattr(st, "st_file_attributes", 0) & REPARSE:
                continue
            keep.append(d)
        dirnames[:] = keep
        for f in filenames:
            s = os.path.join(dirpath, f)
            st = os.stat(s, follow_symlinks=False)
            if getattr(st, "st_file_attributes", 0) & REPARSE:
                continue
            rel = os.path.relpath(s, src)
            d = os.path.join(dst, rel)
            res = "ok"
            h1 = ""
            try:
                if not os.path.exists(d):
                    res = "FALTA"
                elif os.path.getsize(d) != st.st_size:
                    res = "TAMANHO"
                else:
                    h1 = sha256_normal(s)
                    h2 = sha256_direto(d, st.st_size) if st.st_size else hashlib.sha256().hexdigest()
                    if h1 != h2:
                        res = "HASH"
            except OSError as e:
                res = "ERRO:" + str(e)[:80]
            if res == "ok":
                ok += 1
                total += st.st_size
            else:
                bad += 1
            rep.write(f"{rel}\t{st.st_size}\t{h1}\t{res}\n")
print(f"conferidos {ok} ok, {bad} com problema, {total / 2**30:.3f} GiB")
sys.exit(0 if bad == 0 else 1)
