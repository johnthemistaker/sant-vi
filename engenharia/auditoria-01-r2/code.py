from pathlib import Path
A=Path(__file__).resolve().parent
import os,sys
os.chdir(A.parent/'01-cpu-r2')
sys.path.insert(0,os.getcwd())
s=Path('verify.py').read_text().split('# No launch')[0]
s=s.replace('os.chdir(W)','').replace("patches=Path('patches')","patches=A/'patches'").replace("Path('evidence/rollback.json')","(A/'evidence/rollback.json')").replace("dest=Path('bin')","dest=A/'bin'").replace("Path('temp/offline-plan","Path(A/'temp/offline-plan").replace("sha('temp/offline-plan","sha(A/'temp/offline-plan")
exec(s)
assert sha(exe)=='f84af7dedbedc2309faa9e6c571bc8530a873b6dce70dc7ce91b52a15999d90e'
assert sha(A/'evidence/rollback.json')==sha(Path('evidence/rollback.json'))
print(git('rev-parse','HEAD^{tree}'),len(sel),len(current),sha(exe),'rollback OK')
exec(Path('probe.py').read_text().replace("Path('logs/probe.log')","(A/'logs/probe.log')").replace("Path('evidence/probe.json')","(A/'evidence/probe.json')"))
