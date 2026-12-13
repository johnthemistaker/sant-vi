from pathlib import Path
import hashlib,shutil,re
def sha(f):
 with f.open('rb')as x:return hashlib.file_digest(x,'sha256').hexdigest()
def archive(folder):
 root=Path('C:/Sant-VI-dev/Fluxo-01/sessoes')
 target=Path(__file__).resolve().parent.parent/'fluxo/resultados'/folder.name
 assert folder.parent==root and folder.resolve()==folder and target.resolve()==target
 assert re.fullmatch(r'\d{8}-\d{6}-\d{6}-[WBDF]',folder.name) and (folder/'logs/exit.json').is_file() and sha(folder/'logs/exit.json')==sha(target/'exit.json')
 for file in (folder/'cache/dstorage/data.bin',folder/'cache/dstorage/index.bin'):
  if not file.exists():continue
  assert file.resolve()==file and file.stat().st_nlink==1
  out=target/'cache-dstorage'/file.name
  out.parent.mkdir(exist_ok=True)
  assert out.resolve()==out
  if not out.exists():shutil.copy2(file,out)
  assert sha(file)==sha(out)
  file.unlink()

