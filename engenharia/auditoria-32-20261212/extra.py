from measure import *
ref=Path('S:/Sant-VI-dev/variantes-5c6e86d/backup')
src=next(ref.rglob('s3-cost-2c40*.txt'))
assert sha(src)=='3c0e220b142e3dee4ce687f63a42695b01d1441937ada675d8b7253a6598ac10'
if not (root/'inicial.txt').exists():shutil.copyfile(src,root/'inicial.txt')
def getpairs(p):
 return {(l.split()[0],int(l.split()[1]))for l in p.read_text().splitlines()[1:]}
prior=getpairs(root/'inicial.txt')
plan=base/'experimentos-32/Jogar/resident.s3'
assert sha(plan)==sha(base/'reflex-32/Jogar/resident.s3')
if not (root/'resident.s3').exists():shutil.copyfile(plan,root/'resident.s3')
static=getpairs(root/'resident.s3')
assert len(prior)==1999 and len(static)==3926
def main():
 heavy=[];long=[];table=[];zones=[];ram=[];variants=[];bb=[];vmods=[];hits=[]
 for n in group:
  d=D[n]
  z=selected(n,'nofocus')
  def pick(t):return any(x['start']<=t<x['end'] for x in z)
  h=[x for x in d['hits'] if cut(d['blocks'][x['i']],'nofocus')]
  hits.extend(h)
  for x in d['blocks']:
   bb.append(dict(**x,primary=cut(x,'nofocus'),clean=cut(x,'clean'),strict=cut(x,'strict')))
  for x in d['cre']:
   if pick(x['z']) and x['ahead']=='false' and int(x['us'])>100000:
    key=(x['base'],int(x['quad']=='true'))
    heavy.append(dict(**x,local=utc(x['z']),in_plan=key in static,in_initial=key in prior))
  for w in sorted(h,key=lambda k:-k['ms']):
   long.append(dict(**w,fg=d['blocks'][w['i']]['fg']))
  allps=merged([(x['t'],x['z'])for x in d['ps'] if x['key']])
  m=metrics(n,'nofocus');f=metrics(n,'main');cl=metrics(n,'clean')
  tf=sum(amount(x['start'],x['end'],allps) for x in z)/1e6
  assert abs(tf-m['pso_s'])<.04
  m.update(excl=cl['fps'],fg=f['fps'],s3_s=tf)
  table.append(m)
  za=selected(n,'clean')
  for label,frm in [('all',za),('8k-10k',[x for x in za if 8000<=x['draw']<10000]),('lowNS',[x for x in za if x['ns']<5]),('highNS',[x for x in za if x['ns']>=5])]:
   if frm:
    v=metrics(n,label,frm)
    zones.append(v)
  for key in ('df4b','a6a6','adc5'):
   rows=[x for x in za if x.get(key+'_calls')]
   variants.append(dict(n=n,shader=key,coverage=len(rows),blocks=len(za),med_ms=med(vals(rows,key)),med_stretches=med(vals(rows,key+'_calls')),med_us_per_stretch=med([1000*x[key]/x[key+'_calls'] for x in rows])))
  mm=[x for x in d['mem'] if x['t']>d['t0']+1e7]
  low=min(mm,key=lambda row:row['head'])
  ram.append(dict(n=n,samples=len(mm),over=sum(x['head']<0 for x in mm),when=low['time'],worst=low['head'],used=low['used'],budget=low['budget'],shared=low['shared'],max_dxgi=max(vals(mm,'used')),median_head=med(vals(mm,'head')),low_main=m['low_head'],free=low['free'],texfree=low['texfree'],max_global=m['peak'],low_nopool=low['nopool']))
  vmods.append(dict(n=n,**{k:metrics(n,k)['fps'] for k in ('full','world','early','nofocus','main','strict','4k','equal','clean')},dense=metrics(n,'dense',[x for x in za if 8000<=x['draw']<10000])['fps']))
 for k,rs in [('slow-psos',heavy),('pausas',long),('principal',table),('ram',ram),('zonas',zones),('variantes',variants),('blocos',bb),('sensibilidade',vmods)]:outcsv(k,rs)
 print('slow',len(heavy),len(set(x['key']for x in heavy)),co.Counter((x['in_plan'],x['in_initial'],x['compute'],int(x['cold_us'])>0,int(x['cached_us'])>0,x['quad'])for x in heavy))
 print('tot',sum(y['pso_s'] for y in table),sum(y['s3_s']for y in table),sum(row['samples'] for row in ram))
 for x in table:print(x['n'],x['frames'],x['blocks'],x['s3_s'],x['maxms'],x['p50'],x['p95'],x['p99'],x['gt100']if 'gt100'in x else x['p100']+x['x100'])
 print('disjoint-check',[(w['n'],w['local'])for w in hits if bool(w['pso_ms'])!=bool(w.get('pso_wait_ms'))])
 print('raw pso overlap small',min(w['pso_ms'] for w in hits if w['pso_ms']))
 print('lost',[(x['n'],x['local'])for x in long if x['fg']<.5 and x['ms']>100])
 print('mem',[(x['n'],x['samples'],x['worst'],x['used'],x['budget'],x['free'],x['texfree']) for x in ram])
if __name__=='__main__':main()

