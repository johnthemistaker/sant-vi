"""Mapa de uma ou mais raízes, numa passada só, em prioridade de segundo plano.

Uso: python -I mapa_discos.py <prefixo_saida> <espelho.git> <raiz>[=prof][+m] ...

Gera:
  <prefixo>-pastas.tsv   pastas até a profundidade pedida (padrão 2), mais todo
                         target de Rust, repositório git e pasta de cache achados
                         em qualquer profundidade: bytes, arquivos, marcas, git.
  <prefixo>-juncoes.tsv  toda junção/link achado: caminho, destino, destino existe.
  <prefixo>-arquivos.tsv só para raízes com +m: caminho relativo, bytes, mtime.
Só lê. Não segue junções nem links.
"""
import ctypes
import os
import re
import subprocess
import sys

REPARSE = 0x400
CACHE_NAMES = {"temp", "tmp", "diff-cache", "cargo-home", ".cargo-home", "lab-target",
               "cache", "caches", "__pycache__", "node_modules", ".venv"}

try:  # modo de segundo plano: CPU e E/S com prioridade baixa
    k32 = ctypes.windll.kernel32
    k32.SetPriorityClass(k32.GetCurrentProcess(), 0x00100000)
except Exception:
    pass

prefix, mirror = sys.argv[1], sys.argv[2]
roots = []
for arg in sys.argv[3:]:
    manifest = arg.endswith("+m")
    if manifest:
        arg = arg[:-2]
    path, sep, depth = arg.rpartition("=")
    if not sep:
        path, depth = arg, "2"
    roots.append((path, int(depth), manifest))

rows, junctions, gitdirs = [], [], []
mf = None


def reparse(entry):
    try:
        st = entry.stat(follow_symlinks=False)
    except OSError:
        return True
    return bool(getattr(st, "st_file_attributes", 0) & REPARSE) or entry.is_symlink()


def marks(path, names):
    m = []
    base = os.path.basename(path).lower()
    if "CACHEDIR.TAG" in names or ".rustc_info.json" in names:
        m.append("target")
    elif base.startswith("target") and ("release" in names or "debug" in names):
        m.append("target")
    if base in CACHE_NAMES:
        m.append("cache")
    if ".git" in names or (base.endswith(".git") and "HEAD" in names and "objects" in names):
        m.append("git")
    return m


def scan(path, depth, maxd, root, want_manifest):
    total = files = 0
    try:
        entries = list(os.scandir(path))
    except OSError as e:
        rows.append((path, depth, 0, 0, "erro:" + e.__class__.__name__))
        return 0, 0
    names = {e.name for e in entries}
    m = marks(path, names)
    for e in entries:
        if reparse(e):
            try:
                tgt = os.readlink(e.path)
            except (OSError, ValueError):
                tgt = "?"
            if tgt.startswith("\\\\?\\"):
                tgt = tgt[4:]
            junctions.append((e.path, tgt, os.path.exists(tgt) if tgt != "?" else False))
            continue
        if e.is_dir(follow_symlinks=False):
            if "target" in m:  # dentro de target: só soma
                s, f = scan_sum(e.path)
            else:
                s, f = scan(e.path, depth + 1, maxd, root, want_manifest)
            total += s
            files += f
        else:
            try:
                st = e.stat(follow_symlinks=False)
            except OSError:
                continue
            total += st.st_size
            files += 1
            if want_manifest:
                mf.write(f"{os.path.relpath(e.path, root)}\t{st.st_size}\t{int(st.st_mtime)}\n")
    if depth <= maxd or m:
        rows.append((path, depth, total, files, ",".join(m)))
        if "git" in m:
            gitdirs.append(path)
    return total, files


def scan_sum(path):
    total = files = 0
    stack = [path]
    while stack:
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for e in it:
                    if reparse(e):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
                    else:
                        try:
                            total += e.stat(follow_symlinks=False).st_size
                            files += 1
                        except OSError:
                            pass
        except OSError:
            pass
    return total, files


def git(args, cwd):
    r = subprocess.run(["git", "--no-optional-locks", "-C", cwd] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    return r.returncode, r.stdout.strip()


def git_info(path):
    code, refs = git(["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"], path)
    if code != 0:
        return "git:erro"
    missing = []
    for line in refs.splitlines():
        if not line:
            continue
        sha, name = line.split(" ", 1)
        if git(["cat-file", "-e", sha + "^{commit}"], mirror)[0] == 0:
            continue
        c2, ahead = git(["rev-list", "--max-count=1", sha, "--not", "--remotes"], path)
        if c2 == 0 and not ahead:
            continue
        missing.append(name)
    info = "git:ok" if not missing else f"git:SO-LOCAL({len(missing)}):" + ",".join(missing[:6])
    if not path.lower().endswith(".git"):
        c, st = git(["status", "--porcelain"], path)
        if c == 0 and st:
            lines = st.splitlines()
            tracked = sum(1 for l in lines if not l.startswith("??"))
            info += f";mudancas={tracked};novos={len(lines) - tracked}"
    _, remote = git(["config", "--get", "remote.origin.url"], path)
    if remote:
        info += f";origin={remote}"
    return info


for root, maxd, want in roots:
    if not os.path.isdir(root):
        print("não existe:", root)
        continue
    if want:
        nome = re.sub(r"[^A-Za-z0-9]+", "_", root).strip("_")
        mf = open(f"{prefix}-arq-{nome}.tsv", "w", encoding="utf-8")
        mf.write(f"# raiz\t{root}\n")
    scan(root, 0, maxd, root, want)
    if want:
        mf.close()
        mf = None

gi = {p: git_info(p) for p in gitdirs}
with open(prefix + "-pastas.tsv", "w", encoding="utf-8") as fh:
    fh.write("caminho\tnivel\tGiB\tarquivos\tmarcas\tgit\n")
    for path, depth, size, files, m in sorted(rows):
        fh.write(f"{path}\t{depth}\t{size / 2**30:.3f}\t{files}\t{m}\t{gi.get(path, '')}\n")
with open(prefix + "-juncoes.tsv", "w", encoding="utf-8") as fh:
    fh.write("caminho\tdestino\tdestino_existe\n")
    for p, t, ok in sorted(junctions):
        fh.write(f"{p}\t{t}\t{int(ok)}\n")
print(f"{len(rows)} pastas, {len(junctions)} junções, {len(gitdirs)} repositórios")
