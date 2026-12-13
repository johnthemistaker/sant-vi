import json,hashlib,shutil,csv,re,datetime
from pathlib import Path
root=Path('C:/Sant-VI-dev/manual-97d2813')
dst=Path(__file__).parent
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def fmt(t):return datetime.datetime.fromtimestamp(t/1e6).strftime('%H:%M:%S')
for j,p in enumerate(sorted((root/'partida/sessoes').iterdir())):
 d=dst/['B1','B2','CPU'][j];d.mkdir()
 for f in (p/'logs').iterdir():
  shutil.copyfile(f,d/f.name);assert sha(f)==sha(d/f.name)
 (d/'origin.txt').write_text(p.name)
 lines=re.sub(r'\x1b\[[0-9;]*m','',(d/'play.err').read_text(encoding='utf8',errors='replace')).splitlines()
 print(d.name)
 blocks=list(csv.DictReader(open(d/'gpu-blocos.csv')))
 print(' '.join('%d:%s/%s/%s/%s'%(i,b['draws_per_frame'],b['fps'],b['max_ms'],b['median_foreground']) for i,b in enumerate(blocks) if int(b['draws_per_frame'])>1000 or float(b['max_ms'])>500))
 for l in lines:
  if ('S3 create' in l and 'ahead=false' in l and int(re.search(' us=(\\d+)',l)[1])>=500000)or 'frame generation' in l.lower() or 'framegen' in l.lower() or 'DLSS-G' in l or 'lost focus' in l or 'device removed' in l.lower():print(l[:235])
for f in [root/'Jogar/resident.s3',*(root/'partida/cache/pipelines').glob('*.txt')]:
 shutil.copyfile(f,dst/f.name);assert sha(f)==sha(dst/f.name)
