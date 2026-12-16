"""One installed build, one profile. --dry-run never creates a runtime process."""
import ctypes
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BIN = ROOT / "bin"
EXE = BIN / "vodka.exe"
DATA = ROOT / "partida/data"
CACHE = ROOT / "partida/cache"
LOGS = ROOT / "logs"


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def private(path):
    require(path.resolve() == path and path.is_relative_to(ROOT), f"Caminho inválido em {path}")
    require(not path.lstat().st_file_attributes & 1024, f"Link em {path}")


def digest(path):
    with path.open("rb") as fp:
        return hashlib.file_digest(fp, "sha256").hexdigest()


def configuration():
    require(ROOT.drive.upper() == "C:", "Instale no SSD C")
    for directory in (ROOT, BIN, ROOT / "partida", DATA, CACHE, LOGS, ROOT / "temporarios"):
        private(directory)
        require(directory.is_dir(), f"Pasta ausente {directory}")
    meta = json.loads((ROOT / "suporte/build.json").read_text("utf8"))
    profile = ROOT / "suporte/perfil.json"
    for key, expected in meta["files"].items():
        file = ROOT / key
        private(file)
        require(file.is_file() and digest(file) == expected, f"Arquivo da versão alterado ou ausente {file}")
    require(not (BIN / "mods").exists(), "A pasta mods não pertence à versão verificada")
    require({f.relative_to(ROOT).as_posix() for f in BIN.rglob("*") if f.is_file()} ==
            {k for k in meta["files"] if k.startswith("bin/")}, "Conteúdo de bin divergente")
    target = Path(meta["title"])
    require(target.is_file() and target.drive.upper() == "C:" and target.resolve() == target, "Jogo ausente")
    require(target.name == "game_scarlett_master.exe", "Executável do título inválido")
    for path in DATA.rglob("*"):
        private(path)
        require(path.is_dir() or path.stat().st_nlink == 1, "Os dados devem ser privados")
    settings = DATA / "7952987A/settings.ini"
    raw = settings.read_text("utf-8-sig")
    for key, val in (("texture_detail", "full"), ("lighting_quality", "high"),
                     ("reflection_quality", "medium"), ("upscaler_mode", "quality")):
        require(re.search(rf"(?im)^{key}\s*=\s*{val}\s*$", raw), f"Confira {key} no INI privado")
    require(any((settings.parent / "saves").rglob("manifest")), "Save privado ausente")
    require(shutil.disk_usage(ROOT).free > 4 * 2**30, "Espaço insuficiente no SSD")
    opts = json.loads(profile.read_text("utf8"))
    require(opts["LARP_FRAME_GENERATION"] == opts["LARP_RR"] == "off", "Geração ou RR")
    require(opts["LARP_CARD_TIMES"] == opts["LARP_S32_FRONTIER"] == "0", "Sondas ativas")
    opts.update(LARP_GAME_DIR=str(target.parent), LARP_S3_PLAN=str(ROOT / "resident.s3"),
                LARP_DLSS_PATH=str(BIN / "dlss"), LARP_STREAMLINE_DIR=str(BIN / "streamline"),
                LARP_SHADER_REPLACE=str(BIN / "shader-replace"), LARP_DATA_DIR=str(DATA),
                LARP_CACHE_DIR=str(CACHE), TMP=str(ROOT / "temporarios"), TEMP=str(ROOT / "temporarios"),
                LARP_S3_COST_EPOCH=meta["epoch"])
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("LARP_", "CLANCY_", "DARNER_", "SANT_", "VKD3D_", "F3_"))}
    env.update(opts)
    archive = target.with_name("shaders.rpf")
    require(archive.is_file(), "Pacote de shaders ausente")
    warm = [str(EXE), "prepare-shaders", str(archive), "--jobs", "5"]
    play = [str(EXE), "run", str(target), "--execute", "--console", "series-x", "--stream-budget", "2800"]
    stamp = CACHE / ("preparado-" + meta["epoch"])
    cold = not (stamp.is_file() and (CACHE / "shaders").is_dir() and any((CACHE / "shaders").iterdir()))
    return dict(build=meta["commit"], options=opts, warm=warm, play=play, cold=cold), env, stamp


def main():
    require(sys.argv[1:] in ([], ["--dry-run"]), "Argumentos inválidos")
    settings, env, stamp = configuration()
    if sys.argv[1:] == ["--dry-run"]:
        print(json.dumps(settings, ensure_ascii=True))
        return 0
    mutex = ctypes.WinDLL("kernel32", use_last_error=True)
    mutex.CreateMutexW.restype = ctypes.c_void_p
    mutex.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    handle = mutex.CreateMutexW(None, False, r"Local\SantVINextManual")
    require(handle and ctypes.get_last_error() != 183, "Sant-VI Next já está aberto")
    folder = LOGS / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir()
    (folder / "config.json").write_text(json.dumps(settings, indent=2), encoding="utf8")
    if settings["cold"]:
        print("Primeira abertura. Preparando os shaders no SSD. Aguarde nesta janela.", flush=True)
        with (folder / "shaders.log").open("xb") as errors:
            result = subprocess.run(settings["warm"], cwd=ROOT / "partida", env=env, stderr=errors)
        require(result.returncode == 0, f"Falha ao preparar shaders. Consulte {folder}")
        require((CACHE / "shaders").is_dir() and any((CACHE / "shaders").iterdir()), "Cache não criado")
        stamp.write_text(settings["build"], encoding="ascii")
    print("Sant-VI Next   |   Series X   |   1080p   |   DLSS Qualidade K   |   RT   |   FG desligado", flush=True)
    print("Carregando. Na primeira partida a compilação dos pipelines pode demorar.", flush=True)
    with (folder / "play.log").open("xb") as out, (folder / "play.err").open("xb") as err:
        result = subprocess.run(settings["play"], cwd=ROOT / "partida", env=env, stdout=out, stderr=err)
    return result.returncode


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, RuntimeError, ValueError, KeyError) as exc:
        print(f"Sant-VI Next — {exc}", file=sys.stderr)
        sys.exit(1)
