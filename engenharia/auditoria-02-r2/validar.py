from pathlib import Path
exec(Path(__file__).with_name('bench.py').read_text().split('for name in (')[0])
a=root/'auditoria-02-r2'
p2=a/'temp/bench34-audit/pipelines/blobs'
m2=manifest(p2)
assert m2==m
print('Identical manifest mappings',len(m2))
for name in set(m2.values()):
 b=(p2/name[:2]/name[2:]).read_bytes()
 assert b[:8]==b'VICBLOB1' and int.from_bytes(b[8:16],'little')==len(b)-32 and b[16:32]==bytes.fromhex(b3(b[32:]).decode())[:16]
for tag in ['fresh','warm1','warm2']:
 spans=[];logged=0
 for line in (a/f'logs/bench34-{tag}.log').read_text('utf-8-sig').splitlines():
  if 'S3 create key=' not in line:continue
  row=dict(re.findall(r'(\w+)=(\w+)',line));logged+=1
  assert row['ready']=='true' and row['rejected']=='0'
  if row['key'] in crit:
   end=round(dt.datetime.fromisoformat(line.split()[0]).timestamp()*1e6)
   spans.append((end-int(row['us']),end))
 print(tag,logged,len(spans),[round((b-a)/1000,2) for a,b in spans],(max(b for a,b in spans)-min(a for a,b in spans))/1000 if spans else None)
