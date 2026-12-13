"""Read-only reconstruction. No title shader execution, translation or driver calls."""
import sys,json,datetime as dt,math,re,hashlib,struct,collections,statistics
from pathlib import Path
root=Path(__file__).resolve().parent
f2=root.parent/'fase2-20261212'
ab=Path('C:/Sant-VI-dev/fase2-20261212/AB')
store=Path('C:/Sant-VI-dev/runtime-20261211/partida/cache/pipelines')
prior=Path('S:/Sant-VI-dev/runtime-20261211/analise-runs-1952-1959/DIAGNOSTICO-AB-FASE2.md')
sys.path.insert(0,'S:/Sant-VI-dev/auditoria-upstreams-20261212-0022Z/deps')
from blake3 import blake3
def digest(b):return blake3(b).hexdigest()
def identity(key,q):return digest((key+' quad mask').encode())[:32] if q else key
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def records(path,magic):
 b=path.read_bytes()
 assert b[:8]==magic
 i=8
 while i<len(b):
  n=struct.unpack_from('<I',b,i)[0];assert 0<n<=8<<20 and i+4+n<=len(b)
  yield i,b[i+4:i+4+n];i+=4+n
def dump(name,data):
 (root/'evidence'/name).write_text(json.dumps(data,indent=1),encoding='utf8')
def table():
 recipes=store/'created-pipelines.bin'
 assert sha(recipes)==sha(f2/'catalog/created-pipelines.bin')=='d9e4b322930f7e4d5d1d4e2beba0be155205f424f8cda44fe324080324b535a6'
 loc={}
 for pos,b in records(store/'created-shaders.bin',b'VICPSHD1'):
  key=digest(b)[:16];assert key not in loc;loc[key]=pos
 index={}
 for line,(offset,body) in zip((f2/'catalog/catalog.tsv').read_text().splitlines(),records(recipes,b'VICPSOS1'),strict=True):
  k,kind,parts=line.split()
  hs=[f'{struct.unpack_from("<Q",body,2+9*j)[0]:016x}' for j in range(body[0])]
  assert parts.split(',')==hs and k not in index
  index[k]=(kind,offset,digest(body),[loc[h] for h in hs])
 assert len(index)==83510
 return index
def recipe(index,row):
 b=row['base'];q=row['quad'];kind,off,h,loc=index[b]
 return f"{row['phase']} {row['priority']} {b} {int(q)} {off} {h} "+' '.join(map(str,loc))+'\n'
def writecat(index,items,path):
 data=''.join(recipe(index,r) for r in items).encode()
 path.write_bytes(('SANTCAT1 '+digest(data)+'\n').encode()+data)
def ts(s):return round(dt.datetime.fromisoformat(s.split(' ')[0]).timestamp()*1e6)
def parse():
 samples=[];seen={};startup={};allpub=[];stats={};live=[];pools=[];windows=[];twins=[]
 sessions=['20261212-000346-6a504ebd1401','20261212-001033-3c69b3798726','20261212-001613-0ef42c3e7cea','20261212-005039-135fbe1ec9c4']
 for label,name in zip(['A','B30','B40','09'],sessions):
  session=ab.parent/'sessoes'/name
  log=session/'logs/play.err'
  cfg=json.loads((session/'logs/config.json').read_text(encoding='utf-8-sig'))
  assert cfg['image']==sha(ab/'estado.json') and cfg['state']['blobs']==3736
  env=cfg['environment'];assert env['LARP_FRAME_GENERATION']=='off' and env['LARP_XESS_FG']=='0' and env['LARP_UPSCALER']=='dlss'
  lines=re.sub(r'\x1b\[[0-9;]*m','',log.read_text(encoding='utf8',errors='replace')).splitlines()
  start=next(ts(l) for l in lines if 'DLSS: feature made' in l)
  end=next(ts(l) for l in lines if 'title: suspending' in l)
  asks=max(int(m[1]) for l in lines if (m:=re.search('checkpoint asks=([0-9]+)',l))) if label!='A' else 0
  path=session/'cache/pipelines/first-use-v1.txt'
  if path.exists():
   head,data=path.read_bytes().split(b'\n',1)
   assert head==('VIAHEAD1 '+digest(data)).encode()
   seen[label]=set(data.decode().splitlines()[:asks])
  else:seen[label]=set()
  intervals=[]
  for n,line in enumerate(lines,1):
   if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line):
    last=int(m[1]);d=json.loads(m[2])
    if last-sum(d)>=start and last<=end: intervals.extend(d)
   if label!='09' or ' F2 ' not in line:continue
   fields=dict(re.findall(r'(\w+)=([^\s]*)',line.replace('detail=','')));kind=fields['kind'].strip('"')
   if kind=='pso' and fields['outcome'] in ('published','retained','handoff'):
    p={k:fields[k] for k in ['key','base','variant','blob','source','outcome']}
    p.update({k:int(fields[k]) for k in ['start_frame','queue_us','translate_us','root_us','io_us','validate_us','cached_create_us','cold_create_us','elapsed_us','begin']})
    p.update(line=n,end=ts(line),quad=p['variant']=='quad')
    assert p['key']==identity(p['base'],p['quad'])
    if p['outcome']=='published':allpub.append(p)
    else:startup[p['key']]=p
   elif kind=='twin':twins.append({k:int(fields[k]) for k in ['frame','width','height','plane_bytes','capacity']})
   elif kind=='loose':windows.append({k:int(fields[k]) for k in ['frame','local_logical','owned_live','taken_live','unbounded','bytes']})
   elif kind=='texpool':pools.append({k:int(fields[k]) for k in ['frame','pool','blocks','capacity','occupied','largest','empty']})
   elif kind=='default':live.append({k:int(fields[k]) for k in ['frame','id','capacity','occupied','largest','age_ms']})
  stats[label]=dict(sha256=sha(log),profile=cfg['profile'],intervals=len(intervals),fps=len(intervals)*1e6/sum(intervals),p99_ms=sorted(intervals)[math.ceil(.99*len(intervals))-1]/1000,over1s=sum(t>1000000 for t in intervals),over100=sum(t>100000 for t in intervals),asks=asks,interval_requests=[l.split('interval:')[-1] for l in lines if 'frame interval: asked by' in l])
  print(label,stats[label]['intervals'],stats[label]['fps'])
 assert [s['intervals'] for s in stats.values()]==[2356,4271,5005,5238]
 route=[p for p in allpub if 2518<=p['start_frame']<=7755]
 print('events',len(route),'slow',sum(p['elapsed_us']>=100000 for p in route))
 dump('observations09.json',allpub)
 dump('memory09.json',dict(live=live,pools=pools,windows=windows,twins=twins))
 dump('sessions.json',stats)
 return seen,startup,allpub,route
def select():
 seen,startup,allpub,route=parse()
 index=table()
 votes={}
 def add(k,q,frame,source,cost,reference,blob='',create=0,dxil=0):
  key=identity(k,q)
  if k not in index:return
  r=votes.setdefault(key,dict(key=key,base=k,quad=q,kind=index[k][0],phase=3,signals=[],cost=0,native=0,dxil=0))
  r['signals'].append(dict(source=source,frame=frame,reference=reference,ms=cost,blob=blob))
  r['phase']=min(r['phase'],0 if frame<=2518 else 1 if frame<3500 else 2 if frame<6200 else 3)
  r['cost']=max(r['cost'],cost);r['native']=max(r['native'],create);r['dxil']=max(r['dxil'],dxil)
 for p in allpub:
  if p['elapsed_us']<45000 or p['source']=='retained':continue
  add(p['base'],p['quad'],p['start_frame'],'09-'+p['source'],p['elapsed_us']//1000,p['line'],p['blob'],max(p['cold_create_us'],p['cached_create_us'])//1000,p['translate_us']//1000)
 for l in prior.read_text(encoding='utf8').splitlines():
  if not re.match(r'\| (A|B30|B40) · \d+ \|',l):continue
  arm,frame,kind,ms,blob,k=map(str.strip,l.split('|')[1:-1])
  if re.fullmatch('[0-9a-f]{32}',k):
   # Phase position relative to 3D, not relative to menus of unequal length.
   who,line=arm.split(' · ')
   add(k,kind.endswith('quad'),max(2519,int(frame)-dict(A=5475,B30=1600,B40=18000)[who]+2518),who+'-inferred',int(ms.replace('.','')),int(line),blob.split()[0])
 for k,p in startup.items():
  if p['elapsed_us']>=100000 and p['base'] in seen['09']:
   add(p['base'],p['quad'],max(2520,p['start_frame']),'09-probe',p['elapsed_us']//1000,p['line'],p['blob'],p['cached_create_us']//1000,p['translate_us']//1000)
 for r in votes.values():
  frequency=sum(r['base'] in s for s in seen.values())
  observed=any(s['source'].startswith('09-') and s['source']!='09-probe' for s in r['signals'])
  inferred=any(s['source'].endswith('inferred') for s in r['signals'])
  r['sessions']=frequency
  r['priority']=max(1,int((max(r['cost']//2,r['native']+r['dxil'])+min(60,20*frequency))*(1+min(3,frequency)*.25)))
  if not observed and not inferred:r['priority']=min(90,r['priority']//10);r['phase']=3
  elif r['cost']>=1000:r['phase']=0 if observed and r['phase']==0 else 1
  elif r['cost']>=500:r['phase']=min(2,r['phase'])
  if observed and r['cost']>=100:r['priority']+=220
 ranked=sorted(votes.values(),key=lambda r:(-r['priority'],r['phase'],r['key']))[:88]
 chosen={r['key'] for r in ranked}
 print('candidates',len(votes),'unique',len(chosen),'top',collections.Counter(r['kind']+str(int(r['quad'])) for r in ranked))
 for cutoff in [100000,500000,1000000]:
  group=[p for p in route if p['elapsed_us']>=cutoff]
  print(cutoff,len(group),sum(p['key'] in chosen for p in group),'unresolved',[(p['key'],p['line']) for p in group if p['key'] not in chosen])
 dump('selection.json',ranked)
 writecat(index,ranked,root/'adaptive.f2')
if __name__=='__main__':select()


