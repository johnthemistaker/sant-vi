from trace import *
A=Path('../auditoria-32-20261212')
B=list(csv.DictReader(open('evidence/population.csv')))
data={}
for n in 'B UI2 UIW U I'.split():
 b=[x for x in B if x['n']==n]; assert all(float(x['frames'])==float(x['table_frames'])==float(x['ways_frames']) for x in b)
 rows=[(ts(l),dict((k,float(v)) for k,v in re.findall(r'(\w+)=([\d.]+)',l))) for l in lines(A/n/'play.err') if 'send as prepared (' in l and 'last ' in l]
 assert all(not r['order_violations'] and not r['sent_with_unsent_dependency'] for t,r in rows)
 best=[]
 for x in b:
  t,d=min(rows,key=lambda pair:abs(pair[0]-int(x['end'])))
  if abs(t-int(x['end']))<=2500000 and (t,d) not in best:best.append((t,d))
 frames=sum(d['frames'] for _,d in best)
 def corr(k):
  return round(st.correlation([float(x[k]) for x in b],[float(x['ns']) for x in b]),4)
 data[n]=dict(blocks=len(b),rows=len(rows),matched=len(best),frames=frames,corr_ns={k:corr(k) for k in ['entries','placed','draw','retaken','emptied','exe']},sums={k:sum(d[k] for _,d in best) for k in ['calls','small_calls','split_calls','targets_missed','later_groups_waited_for_flights','unmatched','read_refresh','read_fill','read_host','read_copy','title_write','run']},weighted={k:round(sum(d[k]*d['frames'] for _,d in best)/frames,5) for k in ['plan_check_ms_per_frame','sent_early_per_frame','ms_gained_per_frame','groups_per_frame']})
 print(n,data[n]['matched'],data[n]['weighted'],data[n]['sums']['split_calls'],data[n]['sums']['calls'])
Path('evidence/drivers.json').write_text(json.dumps(data,indent=2))

