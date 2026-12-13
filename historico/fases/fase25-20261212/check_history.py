from analisar import analyze
from training import *
for cue in ('000346','001033','001613','005039'):
 d=next((ab.parent/'sessoes').glob('20261212-'+cue+'*'))
 x=analyze(d,True)
 t=x.get('trace',{})
 print(cue,x['summary'],x['peak_mib'],x.get('fixed_time_ceiling'),t.get('alignment_median_us'),t.get('alignment_ok'),t.get('presents'),flush=True)
 dump('history-'+cue+'.json',x)
 if cue=='005039':
  assert x['no_pso_over_100']==24 and abs(x['fixed_time_ceiling']-25.95)<.01
  assert t['alignment_ok'] and t['lost']==140366 and t['rows']==9251509 and t['footer_matches']
  assert len(t['slow_publications'])==39 and not any(a['catalog'] for a in t['slow_publications'])
  assert len(t['stalls'])==103 and any(a['frame']==2716 and a['wait_union_us']==0 for a in t['stalls'])
