from pathlib import Path
p=Path('session.py')
s=p.read_text().replace('stamp=-10','stamp=-10;intervals=[]').replace("   if 'the title gets",'''   if m:=re.search(r'intervals raw end_unix_us=(\\d+) samples_us=(\\[.*?\\])',l):
    intervals.append((int(m[1])/1e6,len(json.loads(m[2]))))
   if 'the title gets''').replace('min(draws[-3:])>=5000:', '''min(draws[-3:])>=5000 and max(draws[-3:])<1.25*min(draws[-3:]) and sum(n for e,n in intervals[-3:] if time.time()-e<6)>=80:''').replace('    ok=send(pid,','''    for retry in range(3):
     if retry:time.sleep(2)
     ok=send(pid,''').replace('[actions])\n    mark','[actions])\n     if ok:break\n    mark')
p.write_text(s)
p=Path('start-control.py');p.write_text(p.read_text().replace('control-01','control-02'))
