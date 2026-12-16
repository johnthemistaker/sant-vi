"""Installs the DLSS / DLSS-G / RR quality build over 7cb5b2d9.

Never starts the game or the launcher, never writes to a shader cache, a
settings file or `Sant Launcher.exe`. Every file it replaces is backed up in
backup-7cb5b2d9 (index.sha256) and put back if any step fails.
"""
from pathlib import Path
import hashlib, json, os, subprocess, tempfile

work = Path(__file__).resolve().parent
logs = work / "logs"
source = work.parent / "src"
backup = work / "backup-7cb5b2d9"
root = Path("C:/Sant-VI-dev/Sant-VI-Next")
launcher = Path("C:/Users/joaop/Projetos/Lancador")
binary = root / "bin/SantVi.exe"
built = root.parent / "Next-build/target/release/SantVi.exe"
build = root / "suporte/build.json"
catalog = launcher / "versoes.json"
matrix = launcher / "capacidades-builds.json"
old = "7cb5b2d90ce41f95784d81a84898d3ce90ef4e5f"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def dump(value, compact=False):
    text = json.dumps(value, indent=None if compact else 2, ensure_ascii=False,
                      separators=(",", ":") if compact else None)
    return (text + "\n").encode()


def git(*args):
    return subprocess.check_output(["git", *args], cwd=source, text=True).strip()


def idle():
    # The launcher may stay open (it is not touched); the game and its
    # executables must not run.
    subprocess.run(["pwsh", "-NoProfile", "-Command",
                    "if (Get-Process vodka,SantVi,game_scarlett_master -ErrorAction Ignore){exit 1}"], check=True)


def atomic(path, data):
    assert path.parent.resolve(strict=True) == path.parent
    if path.exists():
        assert path.resolve(strict=True) == path and path.stat().st_nlink == 1
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name, path)


def dry(command):
    raw = subprocess.check_output(["pwsh", "-NoProfile", "-File", *command], cwd=launcher).decode("utf-8-sig")
    return json.loads(raw[raw.index("{"):])


# Edited live by the player (F10 -> Controls); the launcher leaves it out of
# its checks too. Never touched here.
USER_FILES = {"bin/bindings.ini"}


def check_package(meta):
    for name, digest in meta["files"].items():
        if name in USER_FILES:
            continue
        assert sha((root / name).read_bytes()) == digest, name


assert __debug__
idle()
index = {}
for line in (backup / "index.sha256").read_text().splitlines():
    digest, name = line.split(" *./", 1)
    index[name] = digest
    assert sha((backup / name).read_bytes()) == digest, name
new = git("rev-parse", "HEAD")
assert git("status", "--porcelain") == ""
assert git("merge-base", "--is-ancestor", old, new) is not None
# Cache safety: no change to translation, shader replacement or pipeline description.
changed = git("diff", "--name-only", old, new, "--", "crates/larp-shader", "shaders", "crates/larp-formats",
              "crates/larp-gpu/src/shader_replace.rs", "crates/larp-gpu/src/pipeline/host.rs")
assert not changed, changed
assert (logs / "build-id.txt").read_text().strip() == "sant-next-" + new
assert "Finished " in (logs / "release.log").read_text(encoding="utf-8", errors="replace")
assert "Matched 94566 entries" in (logs / "proof-before.log").read_text(encoding="utf-8", errors="replace")
assert sha(binary.read_bytes()) == index["bin/SantVi.exe"]
assert sha(build.read_bytes()) == index["suporte/build.json"]
assert sha(catalog.read_bytes()) == index["launcher/versoes.json"]
assert sha((root / "Configurar Shader Heap NVIDIA (Admin).cmd").read_bytes()) == index["Configurar Shader Heap NVIDIA (Admin).cmd"]
assert sha(matrix.read_bytes()) == index["launcher/capacidades-builds.json"]
settings = Path("C:/Users/joaop/Projetos/Sant-VI/forks/sant-vi-next/data/7952987A/settings.ini")
assert sha(settings.read_bytes()) == index["settings.ini"]
payload = built.read_bytes()
assert ("VODKA-BUILD-ID:sant-next-" + new + ";").encode() in payload
new_sha = sha(payload)

meta = read(build)
check_package(meta)
assert meta["commit"] == old
meta["files"]["bin/SantVi.exe"] = new_sha
meta["commit"] = new
assert meta["shaderCacheCommit"].startswith("bafb5076")

rows = read(catalog)
entry, = [e for e in rows if e["id"] == "sant-vi-next"]
assert entry["commit"] == old and entry["exe"] == str(binary).replace("/", "\\")
entry.update(commit=new, sha256=new_sha.upper(),
             base="Sant-VI Next · DLSS-G sem HUD interpolado, RR/SR revisados")

caps = read(matrix)
assert caps["installed"]["sant-vi-next"]["commit"] == old
caps["installed"]["sant-vi-next"]["commit"] = new
# No setting was added or removed: the INI fields of 7cb5b2d9 stand.
caps["builds"][new] = caps["builds"][old]

expected = read(logs / "planned.json")
updates = {binary: payload, build: dump(meta), matrix: dump(caps, True), catalog: dump(rows)}
originals = {file: file.read_bytes() for file in updates}
touched = []
try:
    for file, data in updates.items():
        idle()
        assert file.read_bytes() == originals[file]
        atomic(file, data)
        touched.append(file)
        assert file.read_bytes() == data
    check_package(meta)
    for name, cmd in [("launcher", ["jogar-versao.ps1", "-Versao", "sant-vi-next", "-Seco"]),
                      ("direct", ["jogar-sant-vi-next.ps1", "-Config", str(build), "-Modo", "seco"])]:
        plan = dry(cmd)
        (logs / (name + ".json")).write_bytes(dump(plan))
        expected_now = dict(expected, build=new)
        assert plan == expected_now, [key for key in plan if plan[key] != expected_now.get(key)]
    out = subprocess.run([str(root / "Jogar Sant-VI Next.cmd"), "--dry-run"], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT).stdout.decode("utf-8", "replace")
    if "Arquivo da versão alterado ou ausente" in out and "bindings.ini" in out:
        # Already refused with ea2798cc: the player edited bindings.ini at
        # 20:45 (F10 -> Controls). Left as it is; reported.
        (logs / "standalone.txt").write_text(out, encoding="utf-8")
        standalone_state = "preexisting refusal: bin/bindings.ini edited by the player"
    else:
        standalone = json.loads(out)
        assert standalone["build"] == new and not standalone["cold"] and standalone["play"][0] == str(binary).replace("/", "\\")
        (logs / "standalone.json").write_bytes(dump(standalone))
        standalone_state = "ok"
    assert sha(settings.read_bytes()) == index["settings.ini"]
    receipt = dict(commit=new, previous=old, sha256=new_sha, previous_sha256=index["bin/SantVi.exe"],
                   profile=index["settings.ini"], dry=True, standalone=standalone_state)
    (logs / "installed.json").write_bytes(dump(receipt))
    print(receipt)
except BaseException:
    idle()
    for file in reversed(touched):
        if file.read_bytes() == updates[file]:
            atomic(file, originals[file])
    raise
