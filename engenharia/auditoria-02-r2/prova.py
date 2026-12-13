from pathlib import Path
A=Path(__file__).resolve().parent
import os
os.chdir(A.parent/'02-pso-r2')
v=Path('verify.py').read_text('utf8').replace('os.chdir(W)','').replace('Path("patches")','(A/"patches")').replace('Path("bin")','(A/"bin")').replace('Path("evidence/','Path(A/"evidence/').replace('Path("logs")','(A/"logs")').replace('Path("temp/offline-plan")','(A/"temp/offline-plan")').replace('sha("temp/offline-plan','sha(A/"temp/offline-plan')
exec(v)

