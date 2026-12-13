from score import *
a=Path('../auditoria-32-20261212')
d=json.loads((a/'parsed.json').read_text())
sizes={}
for n in ('B','UI2','UIW','U','I'):
 lines=read(a/n/'play.err')
 zones=[l for l in lines if "time by what ran" in l]
 for i,(start,v) in enumerate(rows(lines)):
  assert v==d[n]['times'][i]
  z=zones[i].split('longest stretch in ms): ')[1].split('; the draws of all pipelines')[0]
  sizes[n,i]=sum(float(m[1])for l in z.split('; ') if not l.startswith('between lists') and (m:=re.search(r' ([0-9.]+) \(',l)))
blocks=[x for x in csv.DictReader((a/'blocos.csv').open(encoding='utf-8-sig')) if x['n'] in ('B','UI2','UIW','U','I')]
for x in blocks:
 x['visible']=sizes[x['n'],int(x['i'])]
 x['iv']=d[x['n']]['times'][int(x['i'])]
def describe(z):
 n=sum(len(x['iv'])for x in z)
 def w(k):return sum(float(x[k])*len(x['iv']) for x in z)/n
 res=score([v for x in z for v in x['iv']])
 res.update(blocks=len(z),gfx=w('gfx'),ns=w('ns'),visible=w('visible'),gpu=w('gpu'),pso_s=w('pso'),fps_cut=n*1e6/(res['seconds']*1e6-1000*sum(float(x['pso'])for x in z)),over_after_half=sum(1000/float(x['fps'])-.5*float(x['ns'])>100/3 for x in z),over_after_all=sum(1000/float(x['fps'])-float(x['ns'])>100/3 for x in z))
 del res['pso_s']
 return res
clean=[x for x in blocks if x['clean']=='True']
slow=[x for x in clean if float(x['fps'])<30]
for label,z in [('principal',[x for x in blocks if x['primary']=='True']),('clean',clean),('slow',slow),('low_ns',[x for x in slow if float(x['ns'])<2]),('good',[x for x in clean if float(x['fps'])>=30])]:
 print(label,*[k+'='+str(round(v,3)) for k,v in describe(z).items()])
for n in ('B','UI2','UIW','U','I'):
 print(n,score([u for x in clean if x['n']==n for u in x['iv']]))
l=Path('S:/Sant-VI-dev/analises/20261212-141039-090117-gpu-opt-02/logs')
r=list(csv.DictReader((l/'gpu-blocos.csv').open(encoding='utf-8-sig')))
g=[v for v in csv.DictReader((l/'gpu.csv').open(encoding='utf-8-sig')) if r[10]['start_us']<=v['unix_us']<=r[-1]['end_us'] and int(v['foreground']) and int(v['gpu_pct'])>=80]
print('GPU',len(g),[st.median(float(v[k]) for v in g)for k in ['gpu_pct','graphics_mhz','power_instant_w','sm_busy_pct','sm_occupancy_pct','fp32_pct','dram_bw_pct']])

