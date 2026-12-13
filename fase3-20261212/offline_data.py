"""Build CPU-only fixtures under S:. No write permissions required in the game or runtime."""
from session import *
from build_plan import digest
from readgame import plain as lines
import csv,statistics
guard()
fixtures=lab/'offline-plan'
k='cache/pipelines/created-shaders.bin';wanted=read(ssd/'sessoes/s3-replay07/inicio.json')[k][1]
if not (fixtures/'created-shaders.bin').exists():copy(ssd/'sessoes/s3-rua2'/k,fixtures/'created-shaders.bin')
check(sha(fixtures/'created-shaders.bin')==wanted,'shader inputs')
evidence=lab/'evidence'
epoch=hashlib.sha256(('S3-CPU-1|ee54fe9|5060ti-62140|1080-dlss-k|'+sha(fixtures/'created-pipelines.bin')).encode()).hexdigest()
body=''
for n,key in [('s3-replay04','10199eec0965590cb71d34fc058c4b13'),('s3-replay07','b281512e131e4f4fba657bf70ab0bc49')]:
 logs=lines(ssd/f'sessoes/{n}/logs/play.err')
 source,=[l for l in logs if 'S3 create key='+key in l]
 assert 'ready=true' in source and 'ahead=false' in source and 'quad=false' in source
 fields=dict(re.findall(r'(\w+)=(\d+)',source))
 delay=max(int(re.search('wait_us=(\\d+)',l)[1]) for l in logs if 'S3 wait key='+key in l)
 body+=f"{key} 0 {fields['cached_us']} {fields['cold_us']} {delay} 1\n"
(fixtures/'epoch.txt').write_text(epoch,encoding='ascii')
(fixtures/f's3-cost-{epoch}.txt').write_bytes((f'S3C1 {epoch} {digest(body.encode())}\n'+body).encode())
print('recorded',body,flush=True)
sizes=[];stats={}
for profile in ['s3-diag','s3-rua','s3-confirm40']:
 r=read(evidence/(profile+'-critical.json'))
 with (evidence/(profile+'-work.csv')).open(newline='') as f:
  count=[int(x['n']) for x in csv.DictReader(f) if x['event']=='copy_send']
 sizes+=count
 stats[profile]=dict(frame_count=r['frames'],steady=r['steady_count'],events=r['rows'],p95=sorted(count)[int(.95*len(count))],samples=len(count),largest=max(count),tiny=sum(x<32 for x in count),near=r['steady'])
(fixtures/'copies.txt').write_text(''.join(str(n)+'\n' for n in sizes))
(evidence/'critical-index.json').write_text(json.dumps(stats,indent=1))
print(len(sizes),max(sizes))
guard()
