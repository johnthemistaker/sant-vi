"""
Snapshot immutable read-only replay inputs into 02-pso-r2/data and record
exact SHA-256 provenance of every source file (including files read from the
live C: installation) in 02-pso-r2/evidence/input_provenance.json.
Also unpacks the 177 shader-replace files from baseline-0175fa2/controle-01.zip
into 02-pso-r2/src/target/shader-replace.
"""
import datetime
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso-r2")
BASE = Path("S:/Sant-VI-dev/engenharia/baseline-0175fa2")
AUDIT32 = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
FASE32 = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
PSO52 = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813/pso-52.csv")
LIVE_CACHE = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
PRIOR_DATA = Path("S:/Sant-VI-dev/engenharia/02-pso/data")


def sha256_file(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def meta(p: Path, origin_class: str, note: str = "") -> dict:
    st = p.stat()
    return dict(
        path=p.as_posix(),
        origin_class=origin_class,
        size_bytes=st.st_size,
        mtime_utc=datetime.datetime.fromtimestamp(st.st_mtime, tz=datetime.timezone.utc).isoformat(),
        sha256=sha256_file(p),
        note=note,
    )


def main():
    # 1. Extract 177 shader-replace files into 02-pso-r2/src/target/shader-replace
    sh_dst = W / "src/target/shader-replace"
    sh_dst.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(BASE / "controle-01.zip") as z:
        prefix = "Jogar/bin/shader-replace/"
        count = 0
        for name in z.namelist():
            if name.startswith(prefix) and not name.endswith("/"):
                rel = name[len(prefix):]
                out = sh_dst / rel
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(z.read(name))
                count += 1
    assert count == 177, f"expected 177 shader-replace files, got {count}"

    # 2. Freeze local snapshots of live-installation text inputs + pre-dumped TSV catalogs into 02-pso-r2/data/
    data_dir = W / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    live_drawn_dst = data_dir / "seed32-drawn-pipelines.txt"
    live_quad_dst = data_dir / "seed32-quad-pipelines.txt"
    shutil.copy2(LIVE_CACHE / "drawn-pipelines.txt", live_drawn_dst)
    shutil.copy2(LIVE_CACHE / "quad-pipelines.txt", live_quad_dst)
    shutil.copy2(PRIOR_DATA / "catalog_seed_88588.tsv", data_dir / "catalog_seed_88588.tsv")
    shutil.copy2(PRIOR_DATA / "catalog_31.tsv", data_dir / "catalog_31.tsv")

    prov = dict(
        captured_utc=datetime.datetime.now(tz=datetime.timezone.utc).isoformat(),
        caveat=(
            "seed32 created-pipelines.bin, drawn-pipelines.txt and quad-pipelines.txt were read "
            "read-only from C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines (a live installation "
            "on C:). Exact SHA-256 and mtime are recorded here and drawn/quad text inputs are snapshotted "
            "into 02-pso-r2/data/ for frozen reproducibility. fase32-20261212/offline-plan and "
            "auditoria-32-20261212 are frozen archives on S:."
        ),
        live_c_inputs={
            "created-pipelines.bin": meta(LIVE_CACHE / "created-pipelines.bin", "live_c_readonly", "source of catalog_seed_88588.tsv (88,588 records)"),
            "created-shaders.bin": meta(LIVE_CACHE / "created-shaders.bin", "live_c_readonly", "source of 19,060 shader containers for seed32"),
            "drawn-pipelines.txt": meta(LIVE_CACHE / "drawn-pipelines.txt", "live_c_readonly", "snapshotted to data/seed32-drawn-pipelines.txt"),
            "quad-pipelines.txt": meta(LIVE_CACHE / "quad-pipelines.txt", "live_c_readonly", "snapshotted to data/seed32-quad-pipelines.txt"),
        },
        frozen_snapshots_in_r2={
            "seed32-drawn-pipelines.txt": meta(live_drawn_dst, "r2_snapshot"),
            "seed32-quad-pipelines.txt": meta(live_quad_dst, "r2_snapshot"),
            "catalog_seed_88588.tsv": meta(data_dir / "catalog_seed_88588.tsv", "r2_snapshot", "copied from 02-pso/data/catalog_seed_88588.tsv"),
            "catalog_31.tsv": meta(data_dir / "catalog_31.tsv", "r2_snapshot", "copied from 02-pso/data/catalog_31.tsv"),
        },
        frozen_archives_s={
            "offline-plan/created-pipelines.bin": meta(FASE32 / "created-pipelines.bin", "frozen_archive_s"),
            "offline-plan/resident.s3": meta(FASE32 / "resident.s3", "frozen_archive_s"),
            "offline-plan/drawn-pipelines.txt": meta(FASE32 / "drawn-pipelines.txt", "frozen_archive_s"),
            "offline-plan/quad-pipelines.txt": meta(FASE32 / "quad-pipelines.txt", "frozen_archive_s"),
            "auditoria-32/resident.s3": meta(AUDIT32 / "resident.s3", "frozen_archive_s"),
            "auditoria-32/slow-psos.csv": meta(AUDIT32 / "slow-psos.csv", "frozen_archive_s"),
            "auditoria-32/parsed.json": meta(AUDIT32 / "parsed.json", "frozen_archive_s"),
            "auditoria-32/blocos.csv": meta(AUDIT32 / "blocos.csv", "frozen_archive_s"),
            "train-31/pso-52.csv": meta(PSO52, "frozen_archive_s", "Fase 3.1 cold compile durations for prospective calibration"),
        },
    )
    assert prov["live_c_inputs"]["drawn-pipelines.txt"]["sha256"] == prov["frozen_snapshots_in_r2"]["seed32-drawn-pipelines.txt"]["sha256"]
    assert prov["live_c_inputs"]["quad-pipelines.txt"]["sha256"] == prov["frozen_snapshots_in_r2"]["seed32-quad-pipelines.txt"]["sha256"]
    (W / "evidence/input_provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print("Provenance & 177 shader-replace ready.")


if __name__ == "__main__":
    main()
