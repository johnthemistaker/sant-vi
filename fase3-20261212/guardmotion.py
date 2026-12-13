from pathlib import Path
p=Path('session.py')
s=p.read_text(encoding='utf8')
s=s.replace('stamp=-10;intervals=[]','stamp=-10;intervals=[];misses=0').replace('actions,remaining,stamp','actions,remaining,stamp,misses')
s=s.replace("    buttons+=1;last=t;mark(logs,'enter '+str(buttons))","""    buttons+=1;last=t;misses=0;mark(logs,'enter '+str(buttons))
   elif max(draws[-2:])<2500:
    misses+=1
    if misses==12 and not buttons:
     from activate import activate
     mark(logs,'focus menu '+str(activate(pid)))
    if misses>=120:
     mark(logs,'no focus');return True""")
p.write_text(s,encoding='utf8')
