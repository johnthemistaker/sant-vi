from common import *
old=work.parent/'rtlocal-p0'
s=read(old/'compile.py').replace('002e93a6cc2aa355 0e64f14fae060d04 96ccb14ef981fd85 dbdbf36298727135','4e816e1ef600ddcf 6871d6e4b3ac9a10').replace('for n in names+[control]:','for n in names:').replace(' original=inventory(installed)',' original=inventory(installed)\n assert inventory(p.Path("target/shader-replace").resolve())==original')
s=s[:s.index('  if n==control:')]+'''  assert h!=original[n]
  dx[n]=h
'''+s[s.index(" (work/'new.json')"):]
save(work/'compile.py',s)
save(work/'stage.py',read(old/'stage.py'))
save(work/'pin.py',read(old/'pin.py').replace('de1ed286d085f02992a2f37b5b621bece5bb234eb3b5a1faab2d39b7f06137dd',read(old/'blake3.txt').strip()))
s=read(old/'verify.py').replace('102ef1b742eafd389e34928dca80779383a068da','d0f1dc52393466bcf4bf04b8b89a4ac9e7e46415').replace('e4e01a274974b0ecc3a51ad03c89890570f7067049afd4392b6fbc009419a34d','ae10b832e6111207a0014231d4685a720a5637db465aa26798e3bee6419e9ef6')
s=s[:s.index(' commands=')]+''' commands={c:['pwsh','-NoProfile','-File','jogar-sant-vi-next.ps1','-Config',str(build),'-Console',c,'-Modo','seco'] for c in ['series-s','series-x']}
'''+s[s.index(' result={}'):].replace(" assert result['launcher']==result['direct']"," assert all(c==v['plan']['console'] for c,v in result.items())")
save(work/'verify.py',s)

