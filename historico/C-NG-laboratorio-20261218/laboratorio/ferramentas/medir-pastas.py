"""Mede pastas sem seguir junções nem links (só o que está fisicamente no volume da pasta).

Uso: medir-pastas.py <saida.tsv> <pasta> [<pasta> ...] [--filhos]
Com --filhos, mede cada subpasta direta de cada pasta dada. Grava caminho, bytes, arquivos,
junções encontradas (não seguidas) e o alvo de cada junção de 1º nível.
"""
import os
import sys


def walk(root):
    total = 0
    files = 0
    links = 0
    stack = [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    try:
                        if e.is_symlink() or (e.is_dir(follow_symlinks=False) and e.is_junction()):
                            links += 1
                            continue
                        if e.is_dir(follow_symlinks=False):
                            stack.append(e.path)
                        elif e.is_file(follow_symlinks=False):
                            total += e.stat(follow_symlinks=False).st_size
                            files += 1
                    except OSError:
                        pass
        except OSError:
            pass
    return total, files, links


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    out = argv[0]
    kids = "--filhos" in argv
    roots = [a for a in argv[1:] if a != "--filhos"]
    rows = []
    for r in roots:
        targets = []
        if kids:
            try:
                with os.scandir(r) as it:
                    for e in it:
                        if e.is_dir(follow_symlinks=False):
                            targets.append(e)
            except OSError:
                continue
        else:
            targets = [r]
        for t in targets:
            path = t.path if hasattr(t, "path") else t
            is_link = hasattr(t, "is_junction") and (t.is_junction() or t.is_symlink())
            if is_link:
                try:
                    tgt = os.readlink(path)
                except OSError:
                    tgt = "?"
                rows.append((path, 0, 0, 0, f"JUNÇÃO -> {tgt}"))
                continue
            b, f, l = walk(path)
            rows.append((path, b, f, l, ""))
            print(f"{b / 2**30:8.2f} GB {f:9d} arq {path}", flush=True)
    rows.sort(key=lambda x: -x[1])
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("caminho\tbytes\tarquivos\tjuncoes_internas\tnota\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")


if __name__ == "__main__":
    main(sys.argv[1:])
