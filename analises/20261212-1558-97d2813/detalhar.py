"""Read only the frozen evidence. Aggregate in S:, preserving timestamps and separate GPU/process scopes."""
from pathlib import Path
import csv,json,statistics as st,datetime as dt,re,collections
from conferir import base as root,load,sha
def local(t):return dt.datetime.fromtimestamp(t/1e6).strftime('%H:%M:%S.%f')[:-3]
def stamp(t):return int(dt.datetime.fromisoformat(t.split()[0]).timestamp()*1e6+.5)
def rows(p):
 with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def q(a):return sorted(a)[-1]
def store(p,vals):
 with (root/p).open('w',encoding='utf-8-sig',newline='') as f:
  w=csv.DictWriter(f,list(vals[0]));w.writeheader();w.writerows(vals)
def main():
 hashes=load(root/'integridade.json')
 assert all(sha(root/p)==h for p,h in hashes.items())
 source=load(root/'resultados.json')
 allkeys=set()
 old=set(x['key'] for x in rows(root.parent/'20261212-141039-090117-gpu-opt-02/pso-lentos.csv'))
 draw=set((root/'drawn-pipelines.txt').read_text().splitlines()); quad=set((root/'quad-pipelines.txt').read_text().splitlines())
 static={line.split()[0] for line in (root/'resident.s3').read_text().splitlines()[1:]}
 summary={};memory=[];pauses=[];slow=[]
 for n,o in source.items():
  d=root/n
  blocks=rows(d/'gpu-blocos.csv');gpu=rows(d/'gpu.csv')
  assert all(not v['gpm_errors'] for v in gpu)
  m=o['primary'];v=m['mem']
  blk=m['blocks']
  during=[v for v in gpu if any(int(blocks[i]['start_us'])<int(v['unix_us'])<=int(blocks[i]['end_us']) for i in blk)]
  assert sum(int(blocks[i]['frames'])for i in blk)==m['frames']
  assert sum(int(blocks[i]['end_us'])-int(blocks[i]['start_us'])for i in blk)==round(m['seconds']*1e6)
  assert sum(int(blocks[i]['stalls_gt100'])for i in blk)==m['pauses'][0]
  assert all(a['static']==False and not a['previous'] and not a['first_selection'] and a['journal_end'] and a['ready'] and not a['ahead'] and a['cold']>0 and a['cached']==a['rejected']==0 and not a['compute'] for a in o['miss'])
  keys={a['key'] for a in o['miss']}
  assert not keys&(allkeys|old) and len(keys)==len(o['miss'])
  allkeys.update(keys)
  for a in o['miss']:
   assert a['key'] in draw and (not a['quad'] or a['base'] in quad)
   slow.append(dict(session=n,local_end=local(a['end']),**a))
  host=[]
  for line in re.sub(r'\x1b\[[0-9;]*m','',(d/'play.err').read_text(encoding='utf8',errors='replace')).splitlines():
   if "card's own memory in use" not in line: continue
   t=stamp(line)
   sample=next((r for r in v if r[0]==t),None)
   if sample is None:continue
   _,u,b,s=sample
   get=lambda k:int(q[1]) if (q:=re.search(k+r' (\d+)',line)) else 0
   sensor=min(gpu,key=lambda r:abs(int(r['unix_us'])-t))
   r=dict(session=n,time=local(t),process_mib=u,budget_mib=b,margin_mib=b-u,shared_mib=s,device_mib=float(sensor['vram_device_mib']),sensor_delta_ms=(int(sensor['unix_us'])-t)/1000,
    layer=get('on the card'),streamed=get('streamed textures'),geometry=get('geometry pieces'),texobj=get('texture objects'),copies=get('title memory copies'),rt=get('ray tracing'),free=get("free in the layer.s heaps there"),texfree=get("streamed textures. heaps"),outside_pool=get(r'the swap chain, pipelines, descriptor heaps\):'))
   host.append(r);memory.append(r)
  assert len(host)==len(v)
  pause=[r for r in load(d/'pausas.json') if r['block'] in blk]
  for r in pause:
   t=stamp('2026-12-12T'+r['start']);x=stamp('2026-12-12T'+r['finish'])
   nearest=min(o['allmem'],key=lambda z:abs(z[0]-t))
   neighbors=[g for g in gpu if t<=int(g['unix_us'])<=x]
   unf=[g for g in neighbors if g['foreground']=='0']
   cr=r['creates']
   pauses.append(dict(session=n,block=r['block'],start=r['start'],finish=r['finish'],ms=r['ms'],wait_ms=r['wait_ms'],create_ms=r['create_ms'],keys_wait=len(r['keys']),creates=len(cr),cold=sum(a['cold']>0 for a in cr),first_off=local(int(unf[0]['unix_us'])) if unf else '',near_ts=local(nearest[0]),near_margin=nearest[2]-nearest[1],hitch=r['hitch']))
  heavy=o['strongclean']
  summary[n]=dict(total_intervals=m['frames'],ms=m['pct'],fps=m['fps'],fps_all_focus=o['strict']['fps'],pso_time_s=m['pso2_s'],fixed_time_ceiling=m['frames']/(m['seconds']-m['pso2_s']),
   composition={k:st.median(a[k]for a in host) for k in ['process_mib','budget_mib','margin_mib','shared_mib','streamed','texobj','geometry','rt','outside_pool','free','texfree']},peak_reading=max(host,key=lambda r:r['process_mib']),min_margin=min(host,key=lambda r:r['margin_mib']),over_budget=m['over'],above_target=sum(u>b*15/16 for _,u,b,s in v),memory_samples=len(v),over_entire=sum(u>b for _,u,b,s in o['allmem']),entire_samples=len(o['allmem']),
   device_peak_whole=o['peak_device'],device_peak_cut=max(float(g['vram_device_mib'])for g in during),sensor_medians=m['sensors'],foreground_samples=sum(g['foreground']=='1' for g in during),sensor_samples=len(during),
   slow=len(keys),quad=sum(a['quad'] for a in o['miss']),base_in_static=sum(a['base'] in static for a in o['miss']),focus_lost_slow=[r['start']for r in pause if not r['focus']],blocks_over25=sum(float(blocks[i]['graphics_ms'])>25 for i in heavy['blocks']),blocks_heavy=len(heavy['blocks']),fps_heavy_clean=heavy['fps'],med_heavy_clean=heavy['med'])
  print(n,summary[n]['composition'],summary[n]['base_in_static'],summary[n]['device_peak_cut'],summary[n]['min_margin']['time'],summary[n]['foreground_samples'],len(during))
 assert len(slow)==52 and len(pauses)==31
 store('vram.csv',memory);store('travadas.csv',pauses);store('pso-52.csv',slow)
 (root/'diagnostico.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
if __name__=='__main__':main()
