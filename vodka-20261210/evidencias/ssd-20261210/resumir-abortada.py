import re,sys,json,statistics
from pathlib import Path
path=Path(sys.argv[1])
ls=[re.sub(r"\x1b\[[0-?]*[ -/]*[@-~]","",x) for x in path.read_text(encoding="utf8",errors="replace").splitlines()]
stalls=[]; dx=[]; pools=[]; cards=[]; useful=[]
for i,l in enumerate(ls,1):
    if m:=re.search(r"stall on draw/dispatch ms=(\d+).*?frame=(\d+) being_made=(\d+)",l): stalls.append([i,l[:27],*map(int,m.groups())])
    if m:=re.search(r"own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in use (\d+)",l): dx.append([i,l[:27],*map(int,m.groups())])
    if "texture heap pool pool=" in l: pools.append(i)
    if m:=re.search(r"graphics queue ([\d.]+) ms.*?([\d.]+) marks not taken.*?callno",l+" callno"): cards.append([i,*map(float,m.groups())])
    if any(x in l for x in ["every queued one","in earlier runs are queued","dstorage store: read","title: ending","shader heap setting"]): useful.append([i,l])
print(json.dumps(dict(stall_count=len(stalls),max_stall=max(stalls,key=lambda s:s[2]),stalls_after_release=sum(s[0]>next(i for i,l in useful if "every queued one" in l) for s in stalls),first_mem=dx[0],last_mem=dx[-1],peak_mem=max(dx,key=lambda r:r[2]),pools=len(pools),cards=len(cards),max_mark_drop=max(cards,key=lambda c:c[2]),useful=useful)))

