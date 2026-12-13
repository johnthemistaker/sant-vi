import pefile,capstone,json,hashlib
from pathlib import Path
j=json.loads(Path('C:/Sant-VI-dev/experimentos-32/Jogar/manifesto.json').read_text('utf-8-sig'))['jogo']
with open(j['file'],'rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==j['sha256']
p=pefile.PE(j['file'],fast_load=True)
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
i=0x24821dd
for a in range(i-90,i-74):
 ops=list(cs.disasm(p.get_data(a,110),a))
 if any(x.address==i and x.mnemonic=='call' for x in ops):
  for x in ops:
   if i-58<=x.address<=i:print(hex(x.address),x.mnemonic,x.op_str)
  break
else:print('unconfirmed')
