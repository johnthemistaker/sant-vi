"""One-time installation. Never starts a game, never writes to a shader cache or settings file."""
from pathlib import Path
import hashlib, json, os, subprocess, tempfile

work = Path(__file__).resolve().parent
logs = work / "logs"
source = work.parent / "src"
backup = work / "backup-ea02f1b6"
root = Path("C:/Sant-VI-dev/Sant-VI-Next")
launcher = Path("C:/Users/joaop/Projetos/Lancador")
binary = root / "bin/SantVi.exe"
original = root / "bin/vodka.exe"
built = root.parent / "Next-build/target/release/SantVi.exe"
script = launcher / "jogar-sant-vi-next.ps1"
catalog = launcher / "versoes.json"
matrix = launcher / "capacidades-builds.json"
starter = root / "suporte/iniciar.py"
build = root / "suporte/build.json"
admin = root / "Configurar Shader Heap NVIDIA (Admin).cmd"
old = "ea02f1b65628728b73da058d0586321804bf81a0"

def sha(data):
    return hashlib.sha256(data).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))

def dump(value, compact=False):
    text = json.dumps(value, indent=None if compact else 2, ensure_ascii=False,
                      separators=(',', ':') if compact else None)
    return (text+"\n").encode()

def git(*args):
    return subprocess.check_output(["git",*args], cwd=source, text=True).strip()

def idle():
    subprocess.run(["pwsh","-NoProfile","-Command",
        "if (Get-Process 'Sant Launcher',Vereda,lancador,vodka,SantVi,game_scarlett_master -ErrorAction Ignore){exit 1}"],check=True)

def atomic(path,data):
    assert path.parent.resolve(strict=True)==path.parent
    if path.exists():
        assert path.resolve(strict=True)==path and path.stat().st_nlink==1
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
        tmp.write(data)
        tmp.flush()
        os.fsync(tmp.fileno())
    os.replace(tmp.name,path)

def dry(command):
    raw = subprocess.check_output(["pwsh","-NoProfile","-File",*command,"-Seco"],cwd=launcher).decode('utf-8-sig')
    return json.loads(raw[raw.index('{'):])

def check_package(meta):
    for name,digest in meta["files"].items():
        assert sha((root/name).read_bytes())==digest,name

assert __debug__
idle()
index=read(backup/"index.json")
for name,digest in index.items():
    assert sha((backup/name).read_bytes())==digest,name
for name,digest in read(backup/"extra.json").items():
    assert sha((backup/name).read_bytes())==digest,name
new=git("rev-parse","HEAD")
assert git("status","--porcelain")=="" and git("rev-parse","HEAD^")==old
assert not git("diff","--name-only",old,new,"--","crates/larp-shader","shaders","crates/larp-formats",
               "crates/larp-gpu/src/shader_replace.rs","crates/larp-gpu/src/pipeline/host.rs")
assert (logs/"build-id.txt").read_text().strip()=="sant-next-"+new
assert "Finished " in (logs/"release.log").read_text()
assert "Matched 94511 entries" in (logs/"before-proof.log").read_text()
assert not binary.exists() and not admin.exists()
previous=read(logs/"planned.json")
settings=Path(previous["settings"])
assert sha(settings.read_bytes())==index["settings.ini"]
assert sha(original.read_bytes())==index["bin/vodka.exe"]
assert sha(build.read_bytes())==index["suporte/build.json"]
assert sha(catalog.read_bytes())==index["launcher/versoes.json"]
assert sha(matrix.read_bytes())==index["launcher/capacidades-builds.json"]
assert starter.read_bytes()==(backup/"installation/suporte/iniciar.py").read_bytes()
payload=built.read_bytes()
assert ("VODKA-BUILD-ID:sant-next-"+new+";").encode() in payload
new_sha=sha(payload)
meta=read(build)
check_package(meta)
assert meta["commit"]==old
del meta["files"]["bin/vodka.exe"]
meta["files"]["bin/SantVi.exe"]=new_sha
meta["commit"]=new
assert meta["shaderCacheCommit"].startswith("bafb5076")
start_data=starter.read_bytes().replace(b'"vodka.exe"',b'"SantVi.exe"')
compile(start_data,str(starter),'exec')
meta["files"]["suporte/iniciar.py"]=sha(start_data)
script_data=script.read_bytes().replace(b"vodka.exe",b"SantVi.exe")
assert script_data.count(b"SantVi.exe")==2
rows=read(catalog)
entry,=[e for e in rows if e["id"]=="sant-vi-next"]
assert entry["commit"]==old and entry["exe"]==str(original)
entry.update(exe=str(binary),commit=new,sha256=new_sha.upper(),base="Sant-VI Next · F9 e F10")
caps=read(matrix)
caps["installed"]["sant-vi-next"]["commit"]=new
caps["builds"][new]=read(logs/"caps.json")
expected=previous.copy()
expected["build"]=new
expected["play"][0]=str(binary)
updates={binary:payload,starter:start_data,build:dump(meta),script:script_data,
    matrix:dump(caps,True),catalog:dump(rows),admin:(work/"admin.cmd").read_bytes()}
originals={file:file.read_bytes() if file.exists() else None for file in updates}
touched=[]
try:
    for file,data in updates.items():
        idle()
        assert (file.read_bytes() if file.exists() else None)==originals[file]
        atomic(file,data)
        touched.append(file)
        assert file.read_bytes()==data
    check_package(meta)
    for name,cmd in [("launcher",["jogar-versao.ps1","-Versao","sant-vi-next"]),
                     ("direct",["jogar-sant-vi-next.ps1","-Config",str(build)])]:
        plan=dry(cmd)
        (logs/(name+".json")).write_bytes(dump(plan))
        assert plan==expected,[key for key in plan if plan[key]!=expected.get(key)]
    idle()
    assert original.resolve()==original and original.stat().st_nlink==1
    assert original.read_bytes()==(backup/"bin/vodka.exe").read_bytes()
    original.unlink()
    standalone=json.loads(subprocess.check_output([str(root/"Jogar Sant-VI Next.cmd"),"--dry-run"],cwd=root))
    assert standalone["build"]==new and not standalone["cold"] and standalone["play"][0]==str(binary)
    (logs/"standalone.json").write_bytes(dump(standalone))
    assert sha(settings.read_bytes())==index["settings.ini"]
    assert not original.exists()
    receipt=dict(commit=new,previous=old,sha256=new_sha,profile=index["settings.ini"],dry=True)
    (logs/"installed.json").write_bytes(dump(receipt))
    print(receipt)
except BaseException:
    idle()
    if not original.exists():
        atomic(original,(backup/"bin/vodka.exe").read_bytes())
    for file in reversed(touched):
        if file.read_bytes()==updates[file]:
            if originals[file] is None:
                file.unlink()
            else:
                atomic(file,originals[file])
    raise
