from pathlib import Path
p=Path('session.py');s=p.read_text(encoding='utf8')
s=s.replace("intervals=[];misses=0","intervals=[];misses=0;walk=0").replace("stamp,misses\n","stamp,misses,walk\n")
s=s.replace("    if not ok:return True\n  return False",'''    if not ok:return True
   # Only for extended validation, after completing the common minute.
   if duration>100 and actions==4 and elapsed>=62+walk*9 and walk<12:
    scan,hold=[(0x20,2500),(0x11,6400),(0x1e,3700),(0x11,7200),(0x20,2700),(0x11,7200),
               (0x1e,3200),(0x11,6000),(0x11,7300),(0x20,3900),(0x11,7000),(0x1f,4600)][walk]
    ok=send(pid,scan,hold)
    mark(logs,f'walk {walk} sent={ok}');walk+=1;photo(pid,logs,'walk%02d'%walk)
    if not ok:return True
  return False''')
assert 'walk+=1' in s and 'stamp,misses,walk' in s
p.write_text(s,encoding='utf8')
p=Path('release.py');s=p.read_text(encoding='utf8').replace("ref=ssd/'builds'/o.rev","ref=ssd/'builds'/(o.rev+'-opt')")
p.write_text(s,encoding='utf8')
