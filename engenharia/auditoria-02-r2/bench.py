from pathlib import Path
import csv,subprocess,statistics as st,datetime as dt,re
root=Path(__file__).resolve().parent.parent
d=root/'02-pso-r2';g=root/'investigacao-30'
def b3(data):return subprocess.check_output([str(g/'hash30.exe')],input=data).strip()
def read(p):return list(csv.DictReader(open(p,encoding='utf-8-sig')))
r=read(d/'evidence/catalog-abba.csv')
for col in ['select_0_640_ms','select_first_ms','select_sum_ms','wall_ms','startup_read_est_ms','peak_ws_mib','peak_commit_mib']:
 if col not in r[0]:continue
 x,y=[[float(z[col]) for z in r if z['arm'].startswith(arm)] for arm in ('A_','B_')]
 print(col,st.median(x),st.median(y),sum(i>j for i,j in zip(x,y)))
slow=read(root/'auditoria-32-20261212/slow-psos.csv')
keys={z['key'] for z in slow}
crit={z['key'] for z in slow if z['n']=='B' and z['local'].startswith('19:34:1')}
plan=(d/'temp/resident-34-delta.s3').read_bytes()
h,body=plan.split(b'\n',1)
assert h==b'SANT3 '+b3(body)
assert set(body.decode().splitlines())=={z['base']+' '+str(int(z['quad']=='true')) for z in slow}
p=d/'temp/bench-34-cache/pipelines/blobs'
def manifest(p):
 m=(p/'warm-manifest-v1.bin').read_bytes()
 assert m[:8]==b'VICMAN01' and (len(m)-40)%32==0
 return {m[i:i+16].hex():m[i+16:i+32].hex() for i in range(40,len(m),32)}
m=manifest(p)
assert keys<=m.keys() and len(m)==45
print('manifest',len(m),'distinct blobs',len(set(m.values())))
for name in set(m.values()):
 b=(p/name[:2]/name[2:]).read_bytes()
 assert b[:8]==b'VICBLOB1' and int.from_bytes(b[8:16],'little')==len(b)-32 and b[16:32]==bytes.fromhex(b3(b[32:]).decode())[:16]
for n in ['01','02','03','04','05']:
 q=manifest(Path('C:/Sant-VI-dev/experimentos-32/perfis')/n/'cache/pipelines/blobs')
 common=keys&q.keys()
 print(n,'overlap',len(common),'same host names',sum(m[k]==q[k] for k in common),'critical same',sum(m[k]==q.get(k) for k in crit))
for name in ('pass1-cold','pass2-warm'):
 rows=(d/('logs/bench34-delta-'+name+'.log')).read_text(encoding='utf-8-sig').splitlines()
 spans=[];allkeys=set()
 for line in rows:
  if 'S3 create key=' not in line:continue
  r=dict(re.findall(r'(\w+)=(\w+)',line))
  assert r['ready']=='true' and r['rejected']=='0'
  k=r['key'];allkeys.add(k)
  if k in crit:
   end=round(dt.datetime.fromisoformat(line.split()[0]).timestamp()*1e6)
   spans.append((end-int(r['us']),end))
 assert len(spans)==4
 print(name,'logged',len(allkeys),'critical sum ms',sum(b-a for a,b in spans)/1000,'elapsed span ms',(max(b for a,b in spans)-min(a for a,b in spans))/1000)
