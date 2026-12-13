from pathlib import Path
g=Path('crates/larp-gpu/src')
def amend(name,*edits):
 f=g/name
 s=f.read_text()
 for old,new in edits:
  assert s.count(old)==1,(old,s.count(old))
  s=s.replace(old,new)
 f.write_text(s)
