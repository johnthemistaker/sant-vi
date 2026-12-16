from compile import *
staged=target/'compat'
staged.mkdir(exist_ok=True)
expected=json.loads((work/'original.json').read_text())|json.loads((work/'new.json').read_text())
retired=set(re.findall(r'"([0-9a-f]{16}\.\w+)"',p.Path('crates/larp-gpu/src/retired_shaders.rs').read_text()))
normalized=0
for n,v in expected.items():
 f=target/n if n in names else installed/n
 assert sha(f)==v
 if f.stem in retired: continue
 data=f.read_bytes()
 if f.suffix!='.dxil':
  normalized+=int(b'\r\n' in data)
  data=data.replace(b'\r\n',b'\n')
 dest=staged/n
 dest.parent.mkdir(parents=True,exist_ok=True)
 dest.write_bytes(data)
print(normalized,len([f for f in staged.rglob('*') if f.is_file()]))
