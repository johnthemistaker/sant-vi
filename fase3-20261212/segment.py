"""Rescore an inclusive route between photographed landmarks, with every stall inside it."""
from readgame import *
def segment(session,first,last):
 logs=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/session/'logs'
 ev=plain(logs/'events.log')
 def stamp(i):
  msg='capture %04d'%i
  assert (logs/('rua%04d.png'%i)).is_file()
  return next(ts(x) for x in ev if x.endswith(msg))
 lo,hi=stamp(first),stamp(last)
 assert hi>lo
 frames=[];waits=[];mem=[];groups=[];budget=[];zones=[];pso=[];other=[]
 for line in plain(logs/'play.err'):
  try:t=ts(line)
  except ValueError:continue
  if m:=re.search(r'intervals raw end_unix_us=(\d+) samples_us=(\[.*?\])',line):
   vals=json.loads(m[2]);a=int(m[1])-sum(vals)
   for v in vals:
    if a>=lo*1e6 and a+v<=hi*1e6:frames.append((a,v))
    a+=v
  if m:=re.search(r'stall on draw/dispatch ms=(\d+)',line):
   x=max(lo,t-int(m[1])/1e3);y=min(hi,t)
   if x<y:waits.append((x,y))
  if lo<=t<=hi:
   if 'S3 create' in line and 'ahead=false' in line:pso.append(line)
   if ' ERROR ' in line:other.append(line)
   if m:=re.search(r"card's own memory in use (\d+) of a budget of (\d+).*?shared with the card in use (\d+)",line):
    u,b,v=map(int,m.groups())
    val=lambda k:int(z[1]) if (z:=re.search(k+r' (\d+)',line)) else 0
    mem.append([round(t-lo,2),u,b,v,val('streamed textures'),val('geometry pieces'),val('texture objects'),val('ray tracing'),val('title memory copies')])
   if m:=re.search(r"ms/frame \(([\d.]+) ms preparing:.*?(\d+) draws/frame; dropped per frame: (\d+).*?, (\d+) indirect",line):groups.append((float(m[1]),int(m[2]),int(m[3])+int(m[4])))
   if m:=re.search(r'graphics queue ([\d.]+) ms in .*?a submission not yet sent ([\d.]+)',line):zones.append(tuple(map(float,m.groups())))
 w=[]
 for a,b in sorted(waits):
  if w and a<=w[-1][1]:w[-1][1]=max(b,w[-1][1])
  else:w.append([a,b])
 result=metrics([n for a,n in frames])
 result.update(session=session,first=first,last=last,seconds_wall=hi-lo,wait=sum(b-a for a,b in w),over=sum(u>b for _,u,b,*rest in mem),samples=len(mem),local_peak=max((u for _,u,*_ in mem),default=None),local_median=median([u for _,u,*_ in mem]) if mem else None,margin=min((b-u for _,u,b,*_ in mem),default=None),ncreate=len(pso),draws=median(r[1] for r in groups) if groups else None,drops=max((r[2]for r in groups),default=None),prep=median(r[0] for r in groups) if groups else None,notsent=median(r[1] for r in zones) if zones else None,gpu=median(r[0] for r in zones) if zones else None)
 result['discontinuities']=sum(abs(a+v-z)>3000 for (a,v),(z,j) in zip(frames,frames[1:]))
 result['stalls']=[[round(a/1e6-lo,3),v/1000] for a,v in frames if v>100000]
 result.update(readings=mem,events=[x for x in ev if lo<=ts(x)<=hi and 'capture ' not in x],pso=pso,errors=other)
 return result
if __name__=='__main__':
 out=[]
 for spec in sys.argv[1:]:
  n,a,b=spec.split(',')
  r=segment(n,int(a),int(b));out.append(r)
  print(n,' '.join(str(round(r[k],2)) if r[k]!=None else '-' for k in ('seconds_wall','seconds','fps','p95','p99','worst','gt100','gt500','gt1000','wait','local_peak','margin','draws','notsent','discontinuities')))
 Path('evidence/street.json').write_text(json.dumps(out,indent=2),encoding='utf8')
