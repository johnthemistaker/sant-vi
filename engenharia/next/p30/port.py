import subprocess as sp
from pathlib import Path
def show(rev,p):
 return sp.check_output(['git','show',rev+':'+str(p).replace('\\','/')]).decode().replace('\r\n','\n')
def lines(s,a,b):
 return ''.join(s.splitlines(True)[a-1:b])
def dump(s,*pairs):
 for a,b in pairs:
  print(''.join(f'{i} {l}' for i,l in enumerate(s.splitlines(True),1) if a<=i<=b))
gpu=Path('crates/larp-gpu/src')
l=gpu/'list.rs'
t=gpu/'list/thin.rs'
L,T=show('HEAD',l),show('HEAD',t)
u,v=show('24c529af',l),show('24c529af',t)
import re
def hunks(a,b,p,skip):
 diff=sp.check_output(['git','diff',a,b,'--',str(p).replace('\\','/')]).decode().replace('\r\n','\n')
 pieces=re.split('(?m)(?=^@@ -)',diff)
 patch=pieces[0]+''.join(h for h in pieces[1:] if int(h[4:].split(',')[0].split(' ')[0]) not in skip)
 sp.run(['git','apply','--whitespace=nowarn','-'],input=patch.encode(),check=True)
def write(p,s):
 p.write_bytes(s.encode())
def port():
 hunks('HEAD','24c529af',l,{841,1013,1060,1193,1222,1248,1506,2472,2495,2545})
 s=l.read_text().replace(lines(u,158,163),'').replace('    crate::dlssfg::discard_recording(this);\n','')
 s=s.replace(lines(L,2475,2479),lines(u,2537,2623)).replace(lines(L,2560,2572),lines(u,2769,2781))
 write(l,s)
 s=v
 def repl(a,b,repl):
  nonlocal s
  assert lines(v,a,b) in s,(a,b)
  s=s.replace(lines(v,a,b),repl,1)
 def ins(i,a,b):
  repl(i,i,lines(v,i,i)+lines(T,a,b))
 repl(179,360,lines(T,178,325)+lines(v,303,310)+lines(T,328,332)+lines(v,315,315)+lines(T,333,373).replace('&mut inner.trace','inner.trace_mut()')+lines(v,338,346)+lines(T,375,378)+lines(v,347,349)+lines(T,380,392))
 s=s.replace('mod adapt;','mod bindings;\nmod adapt;')
 ins(885,600,603)
 ins(992,720,723)
 ins(1098,811,814)
 ins(1149,845,846)
 ins(1232,917,921)
 repl(1238,1238,lines(T,927,927).replace('_calls','calls')+lines(v,1238,1238))
 repl(1400,1400,lines(T,1046,1046))
 ins(1454,1091,1092)
 ins(1519,1161,1161)
 ins(1553,1179,1183)
 ins(1571,1202,1202)
 ins(1632,1239,1239)
 repl(1659,1662,lines(v,1659,1661)+lines(T,1269,1269)+lines(v,1662,1662))
 repl(1960,1960,lines(v,1960,1960)+lines(T,1574,1575).replace('front(this)','locked_front(this)'))
 ins(1973,1589,1590)
 repl(2334,2334,lines(T,1921,1934))
 repl(2476,2487,'')
 repl(2608,2609,lines(v,2608,2608)+lines(T,2053,2055)+lines(v,2609,2609))
 repl(3454,3455,lines(T,2616,2719)+lines(v,3454,3455))
 write(t,s)
 p=gpu/'list/thin/trace.rs'
 write(p,show('24c529af',p))
if __name__=='__main__': port()
