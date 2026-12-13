import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from shutil import copyfile

W = Path(__file__).resolve().parent
os.chdir(W)

base = Path("../baseline-0175fa2")
b = json.loads((base / "BASELINE.json").read_text("utf-8-sig"))
initial = b["commit"]
assert initial == "0175fa27aa00da84991a54cf769c4db64be707a0"

r2_dir = Path("../01-cpu-r2")
r1_dir = Path("../01-cpu")
r2_head = "ed6e32966383067ad6b8753065082a1a40dc76cf"
r2_tree = "e4fc81593fdb9236e58c235c6fd9900c891f9195"
ui_commit = "2a56c7d"
expected_f02_commits = [
    "c4f33e6acfa157337e885f1d2c84e0be17bd94e4",
    "3338bf8911c881169ba5714a39f49bd47d69ed00",
    "61a3278f05c58593989ca51dc06f119d8e2204ea",
]
expected_head = expected_f02_commits[-1]


def git(*args, env=None, repo="src"):
    return subprocess.check_output(["git", "-C", repo, *args], env=env).decode().strip()


def sha(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def digest(data):
    return hashlib.sha256(data).hexdigest()


# 1. Clean working tree & exact ancestry
assert not git("status", "--porcelain"), "02-pso/src is dirty"
head = git("rev-parse", "HEAD")
branch = git("branch", "--show-current")
assert head == expected_head, f"unexpected HEAD: {head}"
assert branch == "sant/02-base", f"unexpected branch: {branch}"
assert git("merge-base", head, initial) == initial
assert git("merge-base", head, r2_head) == r2_head
assert git("rev-parse", initial + "^{tree}") == b["tree"]
assert git("rev-parse", r2_head + "^{tree}") == r2_tree

# Ensure forbidden commits are NOT in HEAD ancestry
for forbidden in ("e45eed76d986e9ba9c02b23d265d07e1f5ff79c6", "16f9076"):
    rc = subprocess.run(
        ["git", "-C", "src", "merge-base", "--is-ancestor", forbidden, "HEAD"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode
    assert rc != 0, f"forbidden commit {forbidden} is in HEAD ancestry!"

commits_all = git("rev-list", "--reverse", initial + ".." + head).splitlines()
commits_f02 = git("rev-list", "--reverse", r2_head + ".." + head).splitlines()
assert commits_f02 == expected_f02_commits, f"f02 commits mismatch: {commits_f02}"
assert len(commits_all) == 5, f"expected 5 commits from 0175fa2, got {len(commits_all)}"

# 2. Scope audit: only approved Frente 02 pipeline files changed since ed6e329
f02_files = sorted(git("diff", "--name-only", r2_head, head).splitlines())
expected_f02_files = sorted(
    [
        "crates/larp-gpu/src/draw.rs",
        "crates/larp-gpu/src/pipeline.rs",
        "crates/larp-gpu/src/pipeline/created.rs",
        "crates/larp-gpu/src/pipeline/host.rs",
        "crates/larp-gpu/src/pipeline/make.rs",
        "crates/larp-gpu/src/pipeline/make/feedback/refill.rs",
        "crates/larp-gpu/src/pipeline/make/frontier.rs",
        "crates/larp-gpu/src/pipeline/make/prewarm.rs",
        "crates/larp-gpu/src/pipeline/make/resident.rs",
        "crates/larp-gpu/src/pipeline/manifest.rs",
    ]
)
assert f02_files == expected_f02_files, f"unexpected modified files: {f02_files}"

# Confirm critical non-PSO subsystems untouched since ed6e329
untouched = {}
for name in [
    "queue",
    "list/thin",
    "descriptor",
    "descriptor/stage",
    "descriptor/host",
    "renderopt",
    "cardzones",
    "host",
    "lib",
    "heapfeed",
]:
    path = f"crates/larp-gpu/src/{name}.rs"
    assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{r2_head}:{path}"), path
    untouched[name] = digest(subprocess.check_output(["git", "-C", "src", "show", f"{head}:{path}"]))

# 3. Verify controls & prior fronts untouched (01-cpu-r2, 01-cpu, baseline-0175fa2)
assert git("rev-parse", "HEAD", repo=str(r2_dir / "src")) == r2_head
assert not git("status", "--porcelain", repo=str(r2_dir / "src"))
for name, checksum in b["artifacts"].items():
    assert sha(base / name) == checksum, name

r2_sums = r2_dir / "SHA256SUMS.txt"
r2_lines = r2_sums.read_text("utf-8").splitlines()
for line in r2_lines:
    h, f = line.split("  ", 1)
    assert sha(r2_dir / f) == h, f"01-cpu-r2 modified: {f}"

r1_sums = r1_dir / "SHA256SUMS.txt"
assert sha(r1_sums) == "a5bf05b3b28b33a0f06cc780019ff1c1f3cc5f87c734c62bcfa27e2d4876c89e"
r1_lines = r1_sums.read_text("utf-8").splitlines()
assert len(r1_lines) == 330
for line in r1_lines:
    h, f = line.split("  ", 1)
    assert sha(r1_dir / f) == h, f"01-cpu modified: {f}"

print(f"controls verified: baseline-0175fa2 ok, 01-cpu ({len(r1_lines)} files) ok, 01-cpu-r2 ({len(r2_lines)} files) ok", flush=True)

# 4. Export patches and prove exact reversible rollback to ed6e329 AND to 0175fa2 in private index
patches = Path("patches")
patches.mkdir(exist_ok=True)
proof = []
with tempfile.TemporaryDirectory(dir=W / "temp") as tmp:
    env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"), GIT_OPTIONAL_LOCKS="0", TEMP=tmp, TMP=tmp)
    git("read-tree", head, env=env)
    for rev in commits_all:
        p = patches / f"{rev}.patch"
        p.write_bytes(subprocess.check_output(["git", "-C", "src", "diff", "--binary", f"{rev}^", rev]))
    for back in (True, False):
        for rev in (reversed(commits_all) if back else commits_all):
            patch_path = str((patches / f"{rev}.patch").resolve())
            git(
                "apply",
                "--cached",
                "--whitespace=nowarn",
                *(["--reverse"] if back else []),
                patch_path,
                env=env,
            )
            tree = git("write-tree", env=env)
            target_ref = f"{rev}^" if back else rev
            expected_t = git("rev-parse", f"{target_ref}^{{tree}}")
            assert tree == expected_t, f"rollback mismatch on {rev} back={back}: {tree} != {expected_t}"
            proof.append(
                dict(
                    commit=rev,
                    reverse=back,
                    target=git("rev-parse", target_ref),
                    tree=tree,
                    patch=sha(patches / f"{rev}.patch"),
                )
            )

# Check intermediate ed6e329 tree (index 2 of reverse) and final 0175fa2 tree (index 4 of reverse)
assert proof[2]["target"] == r2_head and proof[2]["tree"] == r2_tree
assert proof[4]["target"] == initial and proof[4]["tree"] == b["tree"]
assert proof[-1]["target"] == head and proof[-1]["tree"] == git("rev-parse", "HEAD^{tree}")
Path("evidence/rollback.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
print("rollback verified: HEAD -> ed6e329 -> 0175fa2 -> HEAD exact trees", flush=True)

if "--rollback" in sys.argv:
    sys.exit(0)

# 5. Verify release binary vodka.exe, shader-replace (177 files), resident.s3, and offline-plan (21 files)
exe = Path("target/release/vodka.exe")
assert exe.is_file(), "vodka.exe missing"
image = exe.read_bytes()
assert f"sant-02-{head}".encode() in image, "VODKA_BUILD_ID missing from vodka.exe"
for token in (b"LARP_S01_FEED", b"LARP_S01_SLOT_BITS", b"fold64", b"S01R2 gap", b"S01 graphics gap"):
    assert token not in image, f"forbidden token in vodka.exe: {token}"

with zipfile.ZipFile(base / "controle-01.zip") as z:
    assert len(z.namelist()) == b["control_files"]
    assert digest(z.read("Jogar/bin/vodka.exe")) == b["exe"]
    assert json.loads(z.read("Jogar/manifesto.json"))["perfis"]["01"] == b["profile"]
    prefix = "Jogar/bin/shader-replace/"
    originals = {n[len(prefix) :]: digest(z.read(n)) for n in z.namelist() if n.startswith(prefix)}
    plan_hash = digest(z.read("Jogar/resident.s3"))
    dest = Path("bin") / head[:7]
    dest.mkdir(exist_ok=True, parents=True)
    (dest / "resident.s3").write_bytes(z.read("Jogar/resident.s3"))

assert len(originals) == 177
r_sh = Path("src/target/shader-replace")
current_sh = {p.relative_to(r_sh).as_posix(): sha(p) for p in r_sh.rglob("*") if p.is_file()}
assert originals == current_sh, "shader-replace mismatch"

assert sha("temp/offline-plan/resident.s3") == plan_hash
expected_sel_dir = Path("../../fase32-20261212/offline-plan")
sel = {p.name: sha(p) for p in Path("temp/offline-plan").glob("selected-*.txt")}
assert len(sel) == 21 and sel == {p.name: sha(p) for p in expected_sel_dir.glob("selected-*.txt")}

copyfile(exe, dest / "vodka.exe")
assert sha(exe) == sha(dest / "vodka.exe")

# 6. Verify test logs (Frente 02 + inherited R2 + ignored replays)
def read_log(p: Path) -> str:
    raw = p.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


logs = {}
for log in sorted(Path("logs").glob("checks-*.log")):
    s = read_log(log)
    m = re.search(r"test result: ok\. (\d+) passed; 0 failed", s)
    assert m and int(m[1]) > 0, f"failed or empty log: {log}"
    logs[log.name] = int(m[1])

expected_f02_logs = [
    f"checks-f02-b{b_}-p{p_}-t{t_}.log"
    for b_ in ("1", "0")
    for p_ in ("0", "preworld")
    for t_ in ("0", "20000")
]
for name in expected_f02_logs:
    assert name in logs, f"missing log: {name}"
    s = read_log(Path("logs") / name)
    for test in (
        "s02_make_with_panic_publishes_terminal_none_and_wakes_waiter",
        "s02_boost_maker_raises_active_worker_once_and_ignores_finished_or_reassigned",
        "s02_bind_trace_disabled_by_default_and_classifies_concurrent_first",
        "s02_prewarm_default_off_and_clamped",
        "s02_prewarm_expected_delay_ranking_and_guards",
        "s02_prewarm_queue_accounting_promotion_and_cancellation",
        "s02_runtime_only_vars_do_not_affect_blob_identity",
    ):
        assert test in s, f"missing test {test} in {name}"

for bits in ("0", "1"):
    for mode in ("0", "1", "fold64"):
        for feed in ("0", "1"):
            name = f"checks-r2-{mode}-{feed}-bits{bits}.log"
            assert name in logs, f"missing inherited R2 log: {name}"
            s = read_log(Path("logs") / name)
            for test in ("s01_old_srv", "s32_cross_chunk", "rejects_a_cut", "range_filter_seqcst"):
                assert test in s, f"missing R2 test {test} in {name}"

for special in (
    "checks-pins.log",
    "checks-catalog-default.log",
    "checks-catalog-f02flags.log",
    "checks-mesh-0-0.log",
    "checks-mesh-0-1.log",
    "checks-mesh-1-0.log",
    "checks-mesh-1-1.log",
):
    assert logs.get(special) == 1, f"special check {special}: {logs.get(special)}"

result = dict(
    branch=branch,
    head=head,
    tree=git("rev-parse", "HEAD^{tree}"),
    entry_r2=r2_head,
    entry_r2_tree=r2_tree,
    baseline_commit=initial,
    baseline_tree=b["tree"],
    commits_from_baseline=commits_all,
    commits_f02=commits_f02,
    files_changed_f02=f02_files,
    untouched_subsystems=untouched,
    controls_verified=dict(
        baseline_0175fa2=True,
        r1_01_cpu_files=len(r1_lines),
        r2_01_cpu_r2_files=len(r2_lines),
    ),
    exe=sha(exe),
    exe_copy=str((dest / "vodka.exe").as_posix()),
    plan_hash=plan_hash,
    shaders_count=len(current_sh),
    selected_21=sel,
    tests=logs,
)
Path("evidence/verified.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
print("VERIFIED OK:", "head=", head[:7], "exe=", result["exe"][:16], "logs=", len(logs), "shaders=", len(current_sh))
