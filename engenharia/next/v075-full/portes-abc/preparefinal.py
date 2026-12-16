from common import *
s=read(work/'cache.py')
s=s.replace('def snapshot():','''from concurrent.futures import ThreadPoolExecutor
def part(path):
 s=os.stat(path)
 return (s.st_size,s.st_mtime_ns,sha(path))
def snapshot():
 with ThreadPoolExecutor(12) as pool:
  return snapshot_using(pool)
def snapshot_using(pool):''')
s=s.replace('  for name in sorted(files):\n   path=os.path.join(folder,name)\n   s=os.stat(path)\n   h.update(f\'{name}|{s.st_size}|{s.st_mtime_ns}|{sha(path)}\\n\'.encode())','''  names=sorted(files)
  for name,(n,t,digest) in zip(names,pool.map(part,[os.path.join(folder,name) for name in names])):
   h.update(f'{name}|{n}|{t}|{digest}\\n'.encode())''').replace('   size+=s.st_size','   size+=n')
assert 'pool.map' in s
save(work/'cache_after.py',s+''' assert d==json.loads((work/'before.json').read_bytes())
''')
s=read(work.parent/'build-v075.ps1')
s=s[:s.index(" if ($head -ne")]+''' if ($head -ne (Get-Content "$PSScriptRoot/commit.txt" -Raw).Trim()) {throw 'HEAD mudou'}
 if ((git branch --show-current) -ne 'sant/v075-full') {throw 'branch mudou'}
 & pwsh -NoProfile -File "$PSScriptRoot/run.ps1" release 'build --offline --locked --release -p larp --bin SantVi'
 if ($LASTEXITCODE -ne 0) {throw "cargo terminou com $LASTEXITCODE"}
} finally {
 $f.Dispose()
 if ((Test-Path -LiteralPath $lock) -and [IO.File]::ReadAllText($lock) -ceq $owner) { [IO.File]::Delete($lock) }
}
'''
save(work/'release.ps1',s.replace('build-next-v075','build-next-abc'))

