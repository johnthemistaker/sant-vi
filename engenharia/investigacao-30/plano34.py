from pathlib import Path
import csv,subprocess,hashlib
root=Path(__file__).resolve().parent
def b3(data):return subprocess.check_output([str(root/'hash30.exe')],input=data).strip()
def check(blob):
 head,body=blob.split(b'\n',1)
 assert head==b'SANT3 '+b3(body)
 rows=body.decode().splitlines()
 assert len(set(rows))==len(rows)<=6144 and len(blob)<=262144
 return rows
a=root.parent/'auditoria-32-20261212'
original=check((a/'resident.s3').read_bytes())
keys={}
for r in csv.DictReader(open(a/'slow-psos.csv',encoding='utf-8-sig')):
 keys[r['key']]=(r['base'],int(r['quad']=='true'))
assert len(keys)==34
cat={r['key']:r for r in csv.DictReader(open(root.parent/'02-pso-r2/data/catalog_seed_88588.tsv'),delimiter='\t')}
for k,(b,q) in keys.items():
 assert cat[b]['all_present']=='1' and cat[b]['quad_key' if q else 'key']==k,(b,q)
extra=list(dict.fromkeys(f'{b} {q}' for b,q in keys.values() if f'{b} {q}' not in original))
body=('\n'.join(original+extra)+'\n').encode()
out=b'SANT3 '+b3(body)+b'\n'+body
assert check(out)==original+extra
print(len(original),len(extra),len(check(out)),sum(q for b,q in keys.values()),hashlib.sha256(out).hexdigest())
(root/'resident-34.s3').write_bytes(out)
