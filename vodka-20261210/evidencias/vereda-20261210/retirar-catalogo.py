import json, re
from pathlib import Path
p=Path(r'C:\Users\joaop\Projetos\Lancador\versoes.json')
data=p.read_bytes()
raw=data.decode('utf-8-sig')
retired={'fork-clancy-v1-6-2','larpcity-v1-3-0'}
old=json.loads(raw)
pattern=r'(?m)^  \{\r?\n    "id": "(?:fork-clancy-v1-6-2|larpcity-v1-3-0)",[\s\S]*?^  \},?\r?\n'
new,n=re.subn(pattern,'',raw)
new=re.sub(r',(\r?\n\]\s*)$',r'\1',new)
assert n==2 and json.loads(new)==[x for x in old if x['id'] not in retired]
p.write_bytes(new.encode('utf-8-sig' if data.startswith(b'\xef\xbb\xbf') else 'utf-8'))

