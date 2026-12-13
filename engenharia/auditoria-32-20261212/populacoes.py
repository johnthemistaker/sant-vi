from measure import *
result=[]
for pop,arms in [('geral',group),('sem_batida',[n for n in group if n!='UI1']),('decisao',['B','UI2','UIW','U','I'])]:
 for mode in ['nofocus','main','strict','clean']:
  for grp in ['todos','ns<5','ns>=5']:
   xx=[v for n in arms for v in selected(n,mode) if grp=='todos' or (grp=='ns<5')==(v['ns']<5)]
   ids={(x['n'],x['i'])for x in xx}
   h=[w for n in arms for w in D[n]['hits'] if (n,w['i']) in ids]
   frames=sum(vals(xx,'frames'));s=sum(vals(xx,'s'));ps=sum(vals(xx,'pso'))/1000
   row=dict(pop=pop,runs=','.join(arms),mode=mode,grp=grp,blocks=len(xx),frames=frames,s=s,fps=frames/s,ceiling=frames/(s-ps),ps=ps,ms=s*1000/frames,below30=sum(x['fps']<30 for x in xx),gfx25=sum(x['gfx']>25 for x in xx),gfx33=sum(x['gfx']>1000/30 for x in xx))
   for k in ['gfx','gap','ns','exe','copy','gpu','draw']:
    row[k+'_med']=med(vals(xx,k))
    row[k+'_mean']=sum(x[k]*x['frames'] for x in xx)/frames
   for t in [100,500,1000]:
    row['gt'+str(t)]=sum(x['ms']>t for x in h)
    row['pso'+str(t)]=sum(x['ms']>t and x['pso_ms']>0 for x in h)
   result.append(row)
outcsv('populacoes',result)
print(len(result))
