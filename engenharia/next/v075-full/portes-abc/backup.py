from install import *
idle()
assert not backup.exists()
assert sha(exe)==oldsha and f'VODKA-BUILD-ID:sant-next-{old};'.encode() in exe.read_bytes()
assert read(build)['commit']==entry(read(catalog))['commit']==read(caps)['installed']['sant-vi-next']['commit']==old
assert inventory(installed)==read(work/'original.json')
paths={exe:'bin/SantVi.exe',**{installed/n:'bin/shader-replace/'+n for n in names},build:'suporte/build.json',catalog:'launcher/versoes.json',caps:'launcher/capacidades-builds.json'}
backup.mkdir()
idx={}
for f,n in paths.items():
 assert f.resolve()==f
 dest=backup/n
 dest.parent.mkdir(parents=True,exist_ok=True)
 with dest.open('xb') as out:
  out.write(f.read_bytes())
  out.flush()
  os.fsync(out.fileno())
 idx[n]=sha(dest)
 assert idx[n]==sha(f)
(backup/'index.sha256').write_bytes(''.join(f'{v} *./{n}\n' for n,v in idx.items()).encode())
assert all(sha(backup/n)==sha(f) for f,n in paths.items())
print('backup verified',len(idx))
idle()
