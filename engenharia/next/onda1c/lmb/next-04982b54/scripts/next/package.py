"""Package an offline release into a fresh directory on the game SSD."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def copy(src, dst):
    require(src.is_file() and not src.lstat().st_file_attributes & 1024, src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with src.open("rb") as a, dst.open("xb") as b:
        shutil.copyfileobj(a, b)
    require(not src.samefile(dst) and digest(src) == digest(dst), dst)


def tree(src, dst, accept=lambda _: True):
    require(src.is_dir() and src.resolve() == src, src)
    for p in src.rglob("*"):
        require(not p.lstat().st_file_attributes & 1024, p)
        if p.is_file() and accept(p):
            copy(p, dst / p.relative_to(src))


def main():
    ap = argparse.ArgumentParser()
    for key in ("control", "data", "title", "release", "out"):
        ap.add_argument("--" + key, required=True, type=Path)
    opt = ap.parse_args()
    root = opt.out
    require(root.drive.upper() == "C:" and root.parent.resolve() == root.parent and
            not os.path.lexists(root), "Use uma pasta inédita no SSD C")
    require(opt.title.is_file() and opt.title.name == "game_scarlett_master.exe", opt.title)
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=SRC, text=True).strip()
    exe = opt.release / "vodka.exe"
    require(("sant-next-" + commit).encode() in exe.read_bytes(), "Build ID divergente")
    replacements = SRC / "target/shader-replace"
    require({p.name for p in replacements.glob("*.dxil")} ==
            {p.name for p in (opt.control / "bin/shader-replace").glob("*.dxil")} != set(), "Replacement set")
    root.mkdir()
    for d in ("partida/cache", "temporarios", "logs", "suporte"):
        (root / d).mkdir(parents=True)
    copy(exe, root / "bin/vodka.exe")
    for folder in ("D3D12", "streamline", "dlss"):
        tree(opt.control / "bin" / folder, root / "bin" / folder, lambda p: p.suffix == ".dll")
    copy(opt.control / "bin/bindings.ini", root / "bin/bindings.ini")
    tree(replacements, root / "bin/shader-replace", lambda p: p.suffix in {".dxil", ".views", ".interface"})
    copy(opt.control / "resident.s3", root / "resident.s3")
    for f in ("iniciar.py", "perfil.json"):
        copy(HERE / f, root / "suporte" / f)
    for f in ("LICENSE", "NOTICE"):
        copy(SRC / f, root / "suporte" / f)
    tree(opt.data, root / "partida/data")
    require(not any((root / "partida/cache").iterdir()), "Cache inicial contaminado")
    files = {f.relative_to(root).as_posix(): digest(f) for f in sorted(root.rglob("*"))
             if f.is_file() and "partida" not in f.relative_to(root).parts}
    epoch = hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
    meta = dict(commit=commit, files=files, epoch=epoch, title=str(opt.title))
    (root / "suporte/build.json").write_text(json.dumps(meta, indent=2), "utf8")
    cmd = "Jogar Sant-VI Next.cmd"
    copy(HERE / cmd, root / cmd)
    print(root / cmd, commit, len(files))


if __name__ == "__main__":
    main()
