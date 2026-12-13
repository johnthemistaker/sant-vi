from pathlib import Path
import hashlib,os,sys,subprocess
root=Path(__file__).resolve().parent
os.chdir(root)
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
sums=Path('SHA256SUMS.txt')
if '--check' not in sys.argv:
    files=[p for p in root.iterdir() if p.suffix in ('.py','.md','.ps1','.rs') and p.is_file()]
    for folder in ('logs','patches','bin','evidence','src/target/shader-replace'):
        files.extend(p for p in (root/folder).rglob('*') if p.is_file())
    files.extend(root/'target'/p for p in ['production-tests.exe','probe-tests.exe','red-tests.exe','entry-tests.exe','ring.exe','identity.exe'])
    files=sorted(set(p.relative_to(root).as_posix() for p in files))
    sums.write_text(''.join(f'{sha(p)}  {p}\n' for p in files),encoding='utf8')
seen=set()
for line in sums.read_text('utf8').splitlines():
    h,p=line.split('  ',1)
    assert Path(p).resolve().is_relative_to(root) and p not in seen and sha(p)==h,p
    seen.add(p)
assert not subprocess.check_output(['git','-C','src','status','--porcelain'])
assert subprocess.check_output(['git','-C','src','rev-parse','HEAD']).decode().strip()=='f8ebe4b10568ef4ad8cfb099609ac57785c6717d'
print(len(seen),sha(sums))
