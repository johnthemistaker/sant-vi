"""Validate local image identity and semantic call targets. No title output."""
import pefile, capstone, hashlib, json, subprocess
from pathlib import Path
from history import root
manifest=Path('C:/Sant-VI-dev/experimentos-32/Jogar/manifesto.json')
j=json.loads(manifest.read_text('utf-8-sig'))['jogo']
with open(j['file'],'rb') as f:
    sha=hashlib.file_digest(f,'sha256').hexdigest()
    assert sha==j['sha256']=='e95020b2fa4a721db3df59fdecf75621730ac559d8835252f6c3b658d5a08993'
    f.seek(0)
    b3=subprocess.check_output([root/'target/identity.exe'],stdin=f).decode().strip()
assert b3=='b99f876b74d4a77f03af5f878223b27bd647b5c35a79d5decd9f716504239e93'
p=pefile.PE(j['file'],fast_load=True)
cs=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64);cs.detail=True
targets={0x50bb340:0x1f6330,0x50bb3d3:0x1f6330,0x1f6457:0x4e9b640,0x2481f98:0x4e9b640,0x1f64fe:0x4e9b630,0x2482021:0x4e9b630}
for rva,dest in targets.items():
    ins=next(cs.disasm(p.get_data(rva,5),rva))
    assert ins.size==5 and ins.group(capstone.CS_GRP_CALL) and ins.operands[0].type==capstone.x86.X86_OP_IMM
    assert ins.operands[0].imm==dest
for rva,field in [(0x1f6473,0x75e0dc0),(0x1f64f8,0x75e0dc8)]:
    ins=next(cs.disasm(p.get_data(rva,16),rva))
    assert any(o.type==capstone.x86.X86_OP_MEM and o.mem.base==capstone.x86.X86_REG_RIP and
               o.access & capstone.CS_AC_WRITE and o.mem.disp+ins.address+ins.size==field for o in ins.operands)
assert 0x75df2a8+96*72==0x75e0da8
result=dict(sha256=sha,blake3=b3,sites_checked=len(targets),producer_control_writes=2,slot_stride=72,slots=96)
print(result)
(root/'evidence/sites.json').write_text(json.dumps(result,indent=2))
