# Local one-time installation for the verified release. No title launch or cache writes.
from pathlib import Path as P
import subprocess as sp,sys,os,hashlib,json,tempfile,re,datetime as dt
d=P(__file__).resolve().parent
n=P('C:/Sant-VI-dev/Sant-VI-Next')
s=d.parent;r=s/'src'
l=P('C:/Users/joaop/Projetos/Lancador')
exe=n.parent/'Next-build/target/release/vodka.exe'
cache=n/'partida/cache';blobs=cache/'pipelines/blobs';manifest=blobs/'warm-manifest-v1.bin'
old='04982b546388b15bc5ca16c11e41bfb490541210'
new='ea02f1b65628728b73da058d0586321804bf81a0'
bk=d/'backup-04982b54'
def sha(data):return hashlib.sha256(data).hexdigest()
def read(p):return p.read_text(encoding='utf-8-sig')
def j(p):return json.loads(read(p))
def dump(v,compact=False):
 return (json.dumps(v,indent=None if compact else 2,ensure_ascii=False,separators=(',',':') if compact else None)+'\n').encode()
def git(*cmd):return sp.check_output(['git',*cmd],cwd=r).decode().strip()
def idle():
 sp.run(['pwsh','-NoProfile','-Command',"if(Get-Process 'Sant Launcher',Vereda,lancador,vodka,larp,game_scarlett_master,MiniXS -ErrorAction Ignore){exit 1}"],check=True)
def plan(direct=False):
 args=['jogar-sant-vi-next.ps1','-Config',str(n/'suporte/build.json')] if direct else ['jogar-versao.ps1','-Versao','sant-vi-next']
 raw=sp.check_output(['pwsh','-NoProfile','-File',*args,'-Seco'],cwd=l).decode('utf-8-sig')
 o=json.loads(raw[raw.index('{'):]);assert o['cacheShadersPreparado'] and o['manifestoAnteriorEncontrado'];return o
def proof(path,label):
 sp.run(['pwsh','-NoProfile','-File',str(d/'verify.ps1'),'-Plan',str(path)],check=True)
 text=read(d/'proof.log');assert 'Verified exact bff2f560 and 04982b54 identities' in text
 (audit/(label+'.log')).write_text(text,encoding='utf-8')
 return int(re.search(r'Matched (\d+) entries',text)[1])
def snapshot(label):
 file=audit/(label+'.txt')
 sp.run(['pwsh','-NoProfile','-File',str(d/'snapshot.ps1'),'-OutputPath',str(file)],check=True)
 seen={k:h.lower() for h,k in [x.split('  ',1) for x in read(file).splitlines()]}
 raw=manifest.read_bytes()
 assert raw[:8]==b'VICMAN01' and (len(raw)-40)%32==0 and sha(raw)==seen[r'pipelines\blobs\warm-manifest-v1.bin']
 entries={raw[i:i+16]:raw[i+16:i+32]for i in range(40,len(raw),32)}
 assert len(entries)==(len(raw)-40)//32
 assert all(('pipelines\\blobs\\'+h.hex()[:2]+'\\'+h.hex()[2:])in seen for h in entries.values())
 return seen,raw,entries,sha(file.read_bytes())
def replace(file,data):
 assert file.resolve(strict=True)==file and file.stat().st_nlink==1
 with tempfile.NamedTemporaryFile(dir=file.parent,delete=False) as tmp:
  tmp.write(data);tmp.flush();os.fsync(tmp.fileno())
 os.replace(tmp.name,file)
def check_package(meta):
 for k,v in meta['files'].items():assert sha((n/k).read_bytes())==v,k
assert __debug__ and sys.argv[1:] in (['--prepare'],['--install'])
assert git('rev-parse','HEAD')==new and not git('status','--porcelain')
assert not git('diff','--name-only',old,new,'--','crates/larp-shader','shaders','crates/larp-formats','crates/larp-gpu/src/shader_replace.rs')
assert read(d/'build-id.txt').strip()=='sant-next-'+new and 'Finished ' in read(d/'release.log')
assert re.findall(r'test result: ok\. (\d+) passed; 0 failed;',read(d/'suite-contract.log'))==['15','41','547','113']
assert all('test result: ok.' in read(d/('mesh-%s.log'%i)) for i in range(4))
payload=exe.read_bytes()
assert ('VODKA-BUILD-ID:sant-next-'+new+';').encode() in payload
idx=j(bk/'index.json')
files={k:l/k[9:] if k.startswith('launcher/') else n/k for k in idx}
assert all(sha((bk/k).read_bytes())==v for k,v in idx.items())
orig={k:file.read_bytes()for k,file in files.items()}
assert all(sha(orig[k])==h for k,h in idx.items() if k!='launcher/versoes.json')
meta=j(n/'suporte/build.json');assert meta['commit']==old and meta['shaderCacheCommit'].startswith('bafb5076')
check_package(meta)
cap=j(d/'caps.json');catalog=j(l/'versoes.json');matrix=j(l/'capacidades-builds.json')
item,=[k for k in catalog if k['id']=='sant-vi-next']
assert item['commit']==matrix['installed']['sant-vi-next']['commit']==old and item['sha256'].lower()==sha(orig['bin/vodka.exe'])
base=matrix['builds'][old];assert set(base)==set(cap)
assert all(val==base[k]for k,val in cap.items()if k!='sources')
assert [k for k,v in cap['sources'].items() if v!=base['sources'][k]]==['crates/larp-gpu/src/dlssfg.rs']
matrix['builds'][new]=cap
matrix['installed']['sant-vi-next']['commit']=new
notice=(r/'NOTICE').read_bytes()
item.update(commit=new,sha256=sha(payload).upper(),base='Sant-VI Next · sant/next-wave1c')
meta['commit']=new
meta['files']['bin/vodka.exe']=sha(payload)
meta['files']['suporte/NOTICE']=sha(notice)
updates={'suporte/NOTICE':notice,'bin/vodka.exe':payload,'suporte/build.json':dump(meta),'launcher/capacidades-builds.json':dump(matrix,True),'launcher/versoes.json':dump(catalog)}
print('Verified release and backup',new,sha(payload),flush=True)
if sys.argv[1:] == ['--prepare']:
 (d/'prepared.json').write_bytes(dump({k:sha(b)for k,b in updates.items()}))
 sys.exit()
assert all(sha(v)==j(d/'prepared.json')[k] for k,v in updates.items() if k!='launcher/versoes.json')
idle()
assert not (d/'installed.json').exists()
for k in ['launcher-tests.log','launcher-isolated.log']:
 assert 'test result: ok.' in read(d/k),k
audit=d/('backup-04982b54/fechamento-'+dt.datetime.now().strftime('%H%M%S-%f'));audit.mkdir()
before=plan();assert before['build']==old and plan(True)==before
(audit/'before.json').write_bytes(dump(before))
for name,raw in orig.items():
 path=audit/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw);assert path.read_bytes()==raw
cfg=P(before['settings'])
personal={path:sha(path.read_bytes())for path in [cfg,n/'suporte/perfil.json',n/'resident.s3',l/'Sant Launcher.exe',l/'perfis.json',l/'perfil-do-joao.json']if path.is_file()}
ini_same=personal[cfg]==j(d/'settings-before.json')['sha']
expected=before.copy();expected['build']=new
(audit/'planned.json').write_bytes(dump(expected))
pre,raw,rec,digest=snapshot('sha-live-before')
(audit/manifest.name).write_bytes(raw)
assert (audit/manifest.name).read_bytes()==raw
start_raw=(bk/manifest.name).read_bytes()
assert sha(start_raw)==j(d/'cache-before.json')['metadata'][manifest.name]
initial={k:h.lower() for h,k in [x.split('  ',1)for x in read(d/'sha-before.txt').splitlines()]}
old_rec={start_raw[i:i+16]:start_raw[i+16:i+32]for i in range(40,len(start_raw),32)}
delta={'added':len(pre.keys()-initial.keys()),'removed':len(initial.keys()-pre.keys()),'modified':sorted(k for k in initial.keys()&pre.keys()if initial[k]!=pre[k])}
print('Game changes since first snapshot',delta,'records',len(rec),flush=True)
assert len(old_rec)==94505 and all(rec.get(k)==v for k,v in old_rec.items()),'original index changed'
assert all(pre.get(k)==v for k,v in initial.items() if (k.startswith('shaders\\') or k.startswith('pipelines\\blobs\\')) and not k.endswith(manifest.name)),'existing payload changed'
assert proof(audit/'planned.json','proof-before')==len(rec)
assert all(f.read_bytes()==orig[k]for k,f in files.items())
touched=[]
try:
 for k,data in updates.items():
  idle()
  assert files[k].read_bytes()==orig[k]
  replace(files[k],data);touched.append(k)
  assert files[k].read_bytes()==data
 idle()
 check_package(meta)
 for direct in (False,True):
  result=plan(direct)
  assert result==expected,[k for k in result if result[k]!=expected.get(k)]
  (audit/('direct.json'if direct else 'launcher.json')).write_bytes(dump(result))
 assert proof(audit/'launcher.json','proof-after')==len(rec)
 after,raw2,rec2,digest2=snapshot('sha-live-after')
 assert digest==digest2 and pre==after and raw==raw2 and rec==rec2
 assert all(sha(k.read_bytes())==v for k,v in personal.items())
 assert all(files[k].read_bytes()==data for k,data in updates.items())
 receipt=dict(commit=new,previous=old,hashes={k:sha(v)for k,v in updates.items()},backup=audit.name,pre_game=delta,
    settings_same_since_initial=ini_same,profile=before['console'],budget=before['streamBudget'],records=len(rec),preserved_original=len(old_rec),files=len(after),manifest=sha(raw2),tree=digest2,initial_tree=sha((d/'sha-before.txt').read_bytes()),dry_equal=True)
 (d/'installed.json').write_bytes(dump(receipt))
 print('INSTALLED',receipt)
except BaseException:
 idle()
 for k in reversed(touched):
  if files[k].read_bytes()==updates[k]:replace(files[k],orig[k])
 raise
