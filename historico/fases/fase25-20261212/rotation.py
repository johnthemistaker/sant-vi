"""Test bounded hint reuse with a real background writer and a cold request stream."""
from pathlib import Path
exec(Path(__file__).with_name('psoreplay.py').read_text(encoding='utf8').split('for i in range(int(sys.argv[3])):')[0].replace("ssd/'baseline25.exe' if k=='A' else exe",'exe').replace("if k=='B':","if k in 'AB':"))
for i in range(3):
 label='expire'+str(i)
 opt=dict(SANT_N=12,SANT_HITS=4,SANT_WASTE=2,SANT_LEAD=1100,SANT_SALT=95406205+i*1712,SANT_ROUNDS=40,SANT_HINT_MS=950,SANT_RACE=4,SANT_DUP=1)
 a=run(label,'A',opt|dict(LARP_PSO_BIND_HINT=0))
 b=run(label,'B',opt|dict(LARP_PSO_BIND_HINT=1,SANT_ROTATE_HINTS=1),trace=True)
 log=(ev/(label+'B.log')).read_text()
 trace=(ev/(label+'B.trace')).read_text()
 assert a['hash']==b['hash'] and 'HINT_ROTATION expired=4 retried=4' in log
 assert len(re.findall('reason=hint_timeout',trace))==4
 assert b['before']==14 and b['made']==14 and b['loaded']==4 and b['calls']==18,b
 verify_costs(d/label/'B',12)
 print('HINT_ROTATION_OK',i)
