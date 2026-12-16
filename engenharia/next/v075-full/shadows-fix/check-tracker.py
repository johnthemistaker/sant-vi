from verify import *
import pefile,capstone,struct
pe=pefile.PE(str(exe),fast_load=True)
text=next(s for s in pe.sections if s.Name.startswith(b'.text'))
data=text.get_data()
needle=struct.pack('<I',0x04dbce00)
off=0
md=capstone.Cs(capstone.CS_ARCH_X86,capstone.CS_MODE_64)
while (pos:=data.find(needle,off))!=-1:
 off=pos+4
 print(hex(pos+text.VirtualAddress))
 for insn in md.disasm(data[pos+4:pos+160],pos+4+text.VirtualAddress):
  print(hex(insn.address),insn.mnemonic,insn.op_str)
  if insn.mnemonic=='call': break
pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_EXCEPTION']])
rva=off-4+text.VirtualAddress
func=next(u.struct for u in pe.DIRECTORY_ENTRY_EXCEPTION if u.struct.BeginAddress<=rva<u.struct.EndAddress)
ops=list(md.disasm(pe.get_data(func.BeginAddress,func.EndAddress-func.BeginAddress),func.BeginAddress))
i=next(i for i,x in enumerate(ops) if x.address<=rva<x.address+x.size)
for insn in ops[:12]+ops[i-23:i+11]: print(hex(insn.address),insn.mnemonic,insn.op_str)
