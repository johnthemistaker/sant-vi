from pathlib import Path
import hashlib,sys,re,subprocess
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
package=Path('SHA256SUMS.txt')
if '--check' not in sys.argv:
 files=[p for p in Path('.').iterdir() if p.suffix in ('.md','.ps1','.py','.rs','.html')]
 for root in ['evidence','logs','patches','bin','src/target/shader-replace','launcher-test','probe-test']:
  files.extend(p for p in Path(root).rglob('*') if p.is_file())
 for dep in ['larp_gpu','larp_hle']:
  files.extend(Path('target/release/deps').glob(dep+'-*.exe'))
 files.extend(Path('lab-target/debug/deps').glob('larp_gpu-*.exe'))
 files.extend(map(Path,['temp/driver.rs','temp/stride.rs','temp/stride.exe','temp/cross.exe','lab-target/debug/offline-feed-test.exe']))
 for md in Path('.').glob('*.md'):
  for f in re.findall(r'\]\(([^)]+)\)',md.read_text('utf8')):
   assert f==str(package) or Path(f).exists(),(md,f)
 package.write_text(''.join(f'{sha(p)}  {p.as_posix()}\n' for p in sorted(files)),'utf8')
lines=package.read_text('utf8').splitlines()
for line in lines:
 h,p=line.split('  ',1)
 assert sha(Path(p))==h,p
for root,ref in [('src','ed6e32966383067ad6b8753065082a1a40dc76cf'),('lab','e45eed76d986e9ba9c02b23d265d07e1f5ff79c6')]:
 assert subprocess.check_output(['git','-C',root,'rev-parse','HEAD']).decode().strip()==ref
 assert not subprocess.check_output(['git','-C',root,'status','--porcelain'])
print(len(lines),'files verified',sha(package))
