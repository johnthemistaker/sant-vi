from pathlib import Path
import hashlib
import subprocess
import sys


def sha(p: Path) -> str:
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


package = Path("SHA256SUMS.txt")
expected_head = "56af84187a818d7c148da0d73bf6ad839ad669a9"

if "--check" not in sys.argv:
    files = [p for p in Path(".").iterdir() if p.is_file() and p.suffix in (".md", ".ps1", ".py")]
    for root in ["evidence", "logs", "patches", "bin", "scripts", "data", "bench-34/src", "src/target/shader-replace"]:
        rp = Path(root)
        if rp.exists():
            files.extend(p for p in rp.rglob("*") if p.is_file())
    for extra in [Path("bench-34/Cargo.toml")]:
        if extra.is_file():
            files.append(extra)
    files.extend(Path("target/release/deps").glob("larp_gpu-*.exe"))
    files = sorted({p.as_posix(): p for p in files}.values(), key=lambda p: p.as_posix())
    package.write_text("".join(f"{sha(p)}  {p.as_posix()}\n" for p in files), "utf-8")

lines = package.read_text("utf-8").splitlines()
for line in lines:
    h, p = line.split("  ", 1)
    assert sha(Path(p)) == h, f"SHA mismatch: {p}"

head = subprocess.check_output(["git", "-C", "src", "rev-parse", "HEAD"]).decode().strip()
assert head == expected_head, f"HEAD mismatch: {head}"
assert not subprocess.check_output(["git", "-C", "src", "status", "--porcelain"]).decode().strip()
print(len(lines), "files verified", sha(package))
