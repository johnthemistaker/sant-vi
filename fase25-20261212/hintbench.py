"""Equal coverage and lead, with or without early binds. Generated shaders only."""
from pathlib import Path
exec(Path(__file__).with_name('psoreplay.py').read_text(encoding='utf8').split('for i in range(int(sys.argv[3])):')[0].replace("ssd/'baseline25.exe' if k=='A' else exe",'exe').replace("if k=='B':","if k in 'AB':"))
for i in range(int(sys.argv[3])):
 order='BA' if i%2 else 'AB'
 for label,ms in [('immediate',0),('one_frame',33),('backlog',160)]:
  row={}
  cfg=dict(SANT_N=12,SANT_WASTE=2,SANT_HITS=4,SANT_LEAD=210,SANT_ROUNDS=46,SANT_SALT=int(sys.argv[4])+i*5741+ms*130,SANT_HINT_MS=ms,SANT_RACE=4,SANT_DUP=1)
  for k in order:
   name=label+str(i)
   row[k]=run(name,k,cfg|dict(LARP_PSO_BIND_HINT=int(k=='B')))
   verify_costs(d/name/k,12)
   assert row[k]['made']==14 and row[k]['loaded']==0 and row[k]['calls']==14, row[k]
  assert row['A']['hash']==row['B']['hash']
  with (ev/'pairs.jsonl').open('a') as log:print(json.dumps(dict(mode=label,index=i,order=order,config=cfg,**row)),file=log)
