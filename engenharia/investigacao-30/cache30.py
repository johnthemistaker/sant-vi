from pathlib import Path
import csv,collections,subprocess
root=Path(__file__).resolve().parent
a=root.parent/'auditoria-32-20261212'
slow=list(csv.DictReader(open(a/'slow-psos.csv',encoding='utf-8-sig')))
keys={r['key']:r['base'] for r in slow}
critical={r['key'] for r in slow if r['n']=='B' and r['local'].startswith('19:34:1')}
print('keys',len(keys),'critical',len(critical),'variants',sum(k!=v for k,v in keys.items()))
for prof in ['manual-5c6e86d/partida']+['experimentos-32/perfis/0'+str(i) for i in range(1,6)]+['reflex-32/perfis/01','reflex-32/perfis/02']:
 p=Path('C:/Sant-VI-dev')/prof/'cache/pipelines'; b=p/'blobs'
 if not (b/'warm-manifest-v1.bin').exists():continue
 m=(b/'warm-manifest-v1.bin').read_bytes()
 assert m[:8]==b'VICMAN01' and (len(m)-40)%32==0
 h={m[i:i+16].hex():m[i+16:i+32].hex() for i in range(40,len(m),32)}
 drawn=set((p/'drawn-pipelines.txt').read_text().splitlines())
 ok=[]
 for k in keys.keys()&h.keys():
  name=h[k];path=b/name[:2]/name[2:]
  if path.exists():
   with path.open('rb') as f:head=f.read(32)
   if head[16:32]==bytes.fromhex(subprocess.check_output([str(root/'hash30.exe')],input=path.read_bytes()[32:]).decode().strip())[:16] and head[:8]==b'VICBLOB1' and len(head)==32 and int.from_bytes(head[8:16],'little')+32==path.stat().st_size:ok.append(k)
 print(prof,m[8:14].hex(),len(h),'manifest',len(keys.keys()&h.keys()),'blob_b3_ok',len(ok),'drawn',len(drawn&keys.keys()),'critical',len(critical&set(ok)),len(critical&drawn))


