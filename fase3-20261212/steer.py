from pathlib import Path
import os,sys,time
lab=Path(__file__).parent
n=''
for cmd in sys.stdin:
 args=cmd.strip().split()
 if not args:continue
 if args[0]=='quit':break
 if args[0]=='select':
  n=args[1]
  if n not in ['s3-40','s3-diag','s3-final','s3-rua','sant-control-rua','s3-detile2','s3-rua2']:break
  logs=Path('C:/Sant-VI-dev/fase3-20261212/sessoes')/n/'logs'
 elif args[0]!='status':
  act=args[0];sec=args[1] if len(args)>1 else '0';turn=args[2] if len(args)>2 else '0'
  tmp=lab/(n+'.new')
  tmp.write_text(f'{time.time_ns()} {act} {sec} {turn}')
  os.replace(tmp,lab/(n+'.walk'))
 ev=logs/'events.log'
 print('STATUS',time.strftime('%H:%M:%S'),ev.read_text(encoding='utf8').splitlines()[-1][:100] if ev.exists() else '-',max([f.stem for f in logs.glob('rua*.png')],default='none'),flush=True)
