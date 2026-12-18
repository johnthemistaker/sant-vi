from pathlib import Path
import hashlib,json
s=Path('target/shader-replace')
r=Path('C:/Sant-VI-dev/Sant-VI-Next')
meta=json.loads((r/'suporte/build.json').read_bytes())
wanted={p.split('/')[-1]:h for p,h in meta['files'].items() if p.startswith('bin/shader-replace/')}
actual={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in s.iterdir() if p.is_file()}
print('shader-replace',len(wanted),len(actual),[(n,h) for n,h in actual.items() if wanted.get(n)!=h][:3],list(wanted.keys()-actual.keys())[:3])
