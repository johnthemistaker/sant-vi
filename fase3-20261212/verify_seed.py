from session import *
def seed_ok(p):
 logs=p/'logs'
 end=read(logs/'exit.json')
 if p==ssd/'sessoes/s3-cold32':
  # Sole previously logged transition. Only allow its cache as input,
  # never a different state at the start or end of a new process.
  accepted=read(lab/'evidence/transition.json')
  check(end['before']==accepted['previous'] and end['after']==accepted['current']==w.drs(),'transition')
 else:check(end['before']==end['after']==w.drs(),'driver baseline')
 cfg=read(logs/'config.json')
 if cfg['mode']=='preload':
  check(end['reason']=='exited' and end['exit']==0,'preload')
 else:
  check(cfg['mode']=='test' and end['reason']=='close' and end['exit'] in (0,1),'uncontrolled exit')
  ev=(logs/'events.log').read_text(encoding='utf8')
  check((ev.count('ok=True')==4 or ('street_observer' in ev and 'street ' in ev)) and 'sample_end' in ev and 'close pid=' in ev,'incomplete')
  text=(logs/'play.err').read_text(encoding='utf8',errors='replace')
  issues=[l[:240] for l in text.splitlines() if (' ERROR ' in l and 'game window handle is no longer valid' not in l) or re.search('device removed|device hung|panicked at|uncached pipeline creation failed',l,re.I)]
  check(not issues,issues[:4])
  check('the title gets its input' in text,'no startup')
 check((p/'cache/pipelines/created-shaders.bin').stat().st_size>0,'catalog')
 return True
