from pathlib import Path
from collections import Counter
import hashlib,json
d=Path(__file__).resolve().parent
root=Path('C:/Sant-VI-dev/Sant-VI-Next')
launcher=Path('C:/Users/joaop/Projetos/Lancador')
logs=d/'logs'
def sha(f):
 with f.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()
def j(f): return json.loads(f.read_text(encoding='utf-8-sig'))
receipt=j(logs/'installed.json')
plan=j(logs/'launcher.json')
before=j(d/'before.json')
assert plan['options']==before['options']|{'LARP_NEXT_INI':'1'}
assert all(plan[k]==before[k] for k in ('save','settings','galeria','console','streamBudget','modoXeLL','frameWarpExperimental'))
assert sha(Path(plan['settings']))==receipt['profile']
assert plan['launchOptions'].get('LARP_NEXT_INI')=='1'
for k in 'RESOLUTION UPSCALER UPSCALER_SCALE FRAME_GENERATION FRAME_GENERATOR XESS_FG RR REFLEX FRAME_WARP FRAME_WARP_WITH_FG FRAME_RATE'.split():
 assert 'LARP_'+k not in plan['launchOptions'],k
for k in ('LARP_XESS_PATH','LARP_STREAMLINE_DIR','LARP_DLSS_PATH'):assert Path(plan['launchOptions'][k]).is_dir()
assert sha(root/'bin/SantVi.exe')==receipt['sha256']
assert not (root/'bin/vodka.exe').exists()
assert sha(logs/'sha-after.txt')==sha(logs/'sha-before.txt')
manifest=root/'partida/cache/pipelines/blobs/warm-manifest-v1.bin'
assert sha(manifest)==j(d/'backup-ea02f1b6/index.json')['warm-manifest-v1.bin']
assert sha(manifest)==sha(d/'backup-ea02f1b6/warm-manifest-v1.bin')
raw=manifest.read_bytes()
assert raw[:8]==b'VICMAN01' and (len(raw)-40)%32==0
records=dict((raw[i:i+16],raw[i+16:i+32]) for i in range(40,len(raw),32))
assert len(records)==94511==(len(raw)-40)//32
inv={path: digest for digest,path in (line.split('  ',1) for line in (logs/'sha-after.txt').read_text(encoding='utf-8-sig').splitlines())}
assert len(inv)==105875
assert all(('pipelines\\blobs\\'+val.hex()[:2]+'\\'+val.hex()[2:]) in inv for val in records.values())
assert j(logs/'standalone.json')['cold']==False
assert sha(launcher/'Sant Launcher.exe')==sha(launcher/'app/target/release/lancador.exe')
receipt.update(launcher_sha256=sha(launcher/'Sant Launcher.exe'),pipeline_records=len(records),manifest=sha(manifest),inventory=sha(logs/'sha-after.txt'),files=len(inv))
(logs/'verified.json').write_text(json.dumps(receipt,indent=2),encoding='utf8')
print(json.dumps(receipt,indent=2))
