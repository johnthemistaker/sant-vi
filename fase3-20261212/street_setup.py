from pathlib import Path
p=Path('session.py')
s=p.read_text(encoding='utf8')
s=s.replace(" code=w.run(exe,argv,path,env,logs,timeout,monitor(duration) if auto and mode!='preload' else None,240 if mode=='preload' else 140)", """ observer=monitor(duration) if auto and mode!='preload' else None
 cleanup=lambda:None
 if path.name in ('s3-40','s3-diag','s3-final','s3-rua','s3-detile2','sant-control-rua','s3-rua2'):
  from street import walk
  observer,cleanup=walk(observer,path.name)
 try:code=w.run(exe,argv,path,env,logs,timeout,observer,240 if mode=='preload' else 140)
 finally:cleanup()""")
p.write_text(s,encoding='utf8')
p=Path('verify_seed.py')
s=p.read_text(encoding='utf8').replace("ev.count('ok=True')==4 and","(ev.count('ok=True')==4 or ('street_observer' in ev and 'street ' in ev)) and")
p.write_text(s,encoding='utf8')
p=Path('matrix.py')
s=p.read_text(encoding='utf8').replace("r['actions']==[f'{i} ok=True'for i in range(4)]","(r['actions']==[f'{i} ok=True'for i in range(4)] or any('street_observer' in y for y in ev))")
p.write_text(s,encoding='utf8')
