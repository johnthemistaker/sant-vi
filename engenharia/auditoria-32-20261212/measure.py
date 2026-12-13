from parse import *
D=load(root/'parsed.json')
group=[n for n in names if n!='R2x']
def cut(x,mode='main'):
 if mode=='full':return True
 if mode=='world':return x['after']>=0
 if x['after']<(0 if mode=='early' else 10) or x['draw']<(4000 if mode=='4k' else 2000):return False
 if mode!='nofocus' and x['fg']<.5:return False
 if mode=='strict' and x['fg']<1:return False
 if mode=='clean' and (x['pso'] or x['gt100']):return False
 if mode=='equal' and x['after']>160:return False
 return True
def selected(n,mode='main'):return [x for x in D[n]['blocks'] if cut(x,mode)]
def metrics(n,mode='main',xx=None):
 d=D[n];x=selected(n,mode) if xx is None else xx
 if not x:return {}
 ids={z['i'] for z in x}
 v=[k/1000 for i in ids for k in d['times'][i]]
 elapsed=sum(v)/1000
 h=[z for z in d['hits'] if z['i'] in ids]
 w=sum(vals(x,'pso'))/1000
 a=dict(n=n,mode=mode,blocks=len(x),seconds=elapsed,frames=len(v),fps=len(v)/elapsed,p50=med(v),p95=pctl(v,95),p99=pctl(v,99),maxms=max(v),pso_s=w,ceiling=len(v)/(elapsed-w),fast=sum(row['frames'] for row in x if row['fps']>=39)/len(v)*100,near25=sum(24.5<=a<=25.5 for a in v)*100/len(v),under30=sum(row['fps']<30 for row in x),gfx25=sum(row['gfx']>25 for row in x),gfx33=sum(row['gfx']>1000/30 for row in x),sub25=sum(row['ns']!=None and row['ns']>5 for row in x))
 for threshold in [100,500,1000]:
  for k,ok in [('p',True),('x',False)]:a[k+str(threshold)]=sum(row['ms']>threshold and bool(row['pso_ms'])==ok for row in h)
 a['worst_nonpso']=max([j['ms'] for j in h if not j['pso_ms']] or [0])
 for k in 'gfx gap ns copy exe draw rt dlss dropped df4b a6a6 adc5'.split():a[k]=med(vals(x,k))
 g=[z for y in x for z in d['gpu'][y['g0']:y['g1']]]
 for k in 'gpu_pct graphics_active_pct sm_busy_pct sm_occupancy_pct tensor_pct fp32_pct dram_bw_pct mem_io_active_pct graphics_mhz temperature_c power_avg_w power_instant_w vram_device_mib cpu_cores pcie_rx_mib_s pcie_tx_mib_s'.split():
  if vals(g,k):a[k]=med(vals(g,k))
 a['peak']=max(vals(g,'vram_device_mib'));a['peak_w']=max(vals(g,'power_instant_w'));a['tempmax']=max(vals(g,'temperature_c'))
 m=[y for y in d['mem'] if any(z['start']<=y['t']<=z['end'] for z in x)]
 a['m']=len(m)
 if m:
  r=min(m,key=lambda y:y['head'])
  for k in 'used budget head shared nopool free texfree geo rt copies'.split():a['low_'+k]=r[k]
  a['over']=sum(y['head']<0 for y in m);a['peak_dxgi']=max(vals(m,'used'))
  for k in 'head budget used shared free texfree geo copies nopool rt'.split():a['med_'+k]=med(vals(m,k))
 for k in ['df4b','a6a6','adc5']:
  a[k+'_cov']=len(vals(x,k));a[k+'_cost']=med([y[k]/y[k+'_calls'] for y in x if k in y and y[k+'_calls']>0])
 return {k:num(v) for k,v in a.items()}
def table(keys,mode='main',nn=group):
 print(keys)
 for n in nn:
  a=metrics(n,mode)
  print(n,*[round(a[k],2) if isinstance(a.get(k),float) else a.get(k,'-') for k in keys.split()])
if __name__=='__main__':
 outcsv('metrics',[metrics(n,k) for k in ['main','world','early','equal','4k','strict','nofocus','clean','full'] for n in group])
 table('blocks seconds frames fps p50 p95 p99 maxms p100 x100 p500 x500 p1000 x1000 pso_s ceiling fast')
 table('gfx gap ns copy exe draw gpu_pct sm_busy_pct sm_occupancy_pct dram_bw_pct graphics_mhz temperature_c power_avg_w vram_device_mib peak cpu_cores')
 table('m low_used low_budget low_head over med_head med_nopool med_free med_texfree med_geo med_rt med_copies')
 table('blocks fps p95 gfx ns exe draw gpu_pct df4b df4b_cov a6a6 a6a6_cov adc5 adc5_cov','clean')

