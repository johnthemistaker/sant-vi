"""First fill a shelf, then apply over-budget readings without any new history."""
from pathlib import Path
exec(Path(__file__).with_name('psoreplay.py').read_text(encoding='utf8').split('for i in range(int(sys.argv[3])):')[0].replace("ssd/'baseline25.exe' if k=='A' else exe",'exe'))
for i in range(3):
 label='late'+str(i)
 cfg=dict(SANT_N=24,SANT_HITS=20,SANT_WASTE=4,SANT_LEAD=2050,SANT_SALT=86544009+i*47422,SANT_ROUNDS=42,SANT_DUP=1,SANT_RACE=4)
 a=run(label,'A',cfg)
 b=run(label,'B',cfg|dict(SANT_AFTER_FILL=1),trace=True)
 trace=(ev/(label+'B.trace')).read_text()
 log=(ev/(label+'B.log')).read_text()
 assert a['hash']==b['hash']
 assert 'AFTER_FILL first=6 total=16' in log, log[:400]
 assert len(re.findall('reason=budget',trace))==16
 assert b['made']==28
 verify_costs(d/label/'B',24)
 print('verified full shelf, 16 retired, 8 retained, matching output',i)

for i in range(2):
 label='stairs'+str(i)
 cfg=dict(SANT_N=68,SANT_HITS=64,SANT_WASTE=4,SANT_LEAD=3500,SANT_SALT=7374629+i*23897,SANT_ROUNDS=24,SANT_DUP=1,SANT_RACE=4)
 a=run(label,'A',cfg)
 b=run(label,'B',cfg|dict(SANT_AFTER_FILL=2),trace=True)
 trace=(ev/(label+'B.trace')).read_text()
 log=(ev/(label+'B.log')).read_text()
 assert a['hash']==b['hash']
 assert re.findall(r"left=(\d+) stage=(\d+)",log)==[('64','4'),('32','2'),('8','1'),('0','3')],log[:480]
 assert len(re.findall('reason=budget',trace))==68 and b['made']==72 and b['loaded']==64,b
 verify_costs(d/label/'B',68)
 print('STEPS_OK',i,flush=True)
