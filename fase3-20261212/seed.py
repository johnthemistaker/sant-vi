from session import *
from build_plan import train,digest
from training import identity
def image():
 priors=set((control/'cache/pipelines/first-use-v1.txt').read_text().splitlines()[1:])
 table={k:(stage,h) for k,stage,h in (row.split() for row in (lab.parent/'fase2-20261212/catalog/catalog.tsv').read_text().splitlines())}
 quads=set()
 for folder in sorted((lab/'arquivo/fase25').iterdir()):
  quads.update((folder/'cache/pipelines/quad-pipelines.txt').read_text().splitlines())
 first={k: (k,0) for k in table}
 for k in quads:first[identity(k,True)]=(k,1)
 r4=[first[k]for k in sorted(priors) if k in first]
 rows=list(dict.fromkeys(train()+r4))
 assert len(rows)<6144
 body=''.join(f'{k} {q}\n' for k,q in rows)
 p=lab/'resident-v2.s3'
 p.write_bytes((f'SANT3 {digest(body.encode())}\n'+body).encode())
 summary=dict(prior=len(priors),resolved=len(r4),requested=len(rows),quads=len(quads),counts={})
 for i in (2,3,4):
  held=set(train(i)+r4)
  costs=read(lab/f'evidence/costs{i}.json')
  items=[z for z in costs if z['frame']<2**60 and z['blocked']>500000]
  summary['counts'][i]=dict(n=len(items),previous=sum((z['key'],z['quad']) in held for z in items),with_all_compute=sum((z['key'],z['quad']) in held or table.get(z['key'],('?',''))[0]=='C' for z in items))
 (lab/'evidence/plan.json').write_text(json.dumps(summary,indent=2))
 print(summary)
 return p
def pack(rev):
 base=ssd/'builds'/rev;build=lab/'bin'/rev
 ref=f25/'AB/candidata'
 check((build/'vodka.exe').is_file(),build)
 mkdir(base)
 for it in read(ref/'manifest.json')['files']:
  n=it['name']
  if n.startswith('bin/') and n!='bin/vodka.exe' and 'shader-replace' not in n:
   check(copy(ref/n,base/n)==it['sha256'].lower(),n)
 copy(build/'vodka.exe',base/'bin/vodka.exe')
 for p in tree(build/'shader-replace'):
  if p.suffix in ('.views','.dxil','.interface'):
   copy(p,base/'bin/shader-replace'/p.name)
 copy(image(),base/'resident.s3')
 put(base/'files.json',{p.relative_to(base).as_posix():sha(p) for p in tree(base)})
 return base
def prewarm(rev):
 processcheck()
 base=pack(rev)
 runpath=ssd/'sessoes'/('prepare-'+rev)
 mkdir(runpath);(runpath/'temp').mkdir();(runpath/'logs').mkdir()
 pin=read(frozen)
 put(runpath/'save.json',clone(control,runpath,['data'],{k:v for k,v in pin.items() if k.startswith('data/')}))
 dest=runpath/'cache/pipelines'
 # Same guest record format, no translated shaders or driver objects cross the migration.
 seen=set();rows=bytearray(b'VICPSOS1')
 for k in sorted((lab/'arquivo/fase25').iterdir()):
  p=k/'cache/pipelines'
  src=(p/'created-pipelines.bin').read_bytes()
  assert src[:8]==b'VICPSOS1';i=8
  while i<len(src):
   n=int.from_bytes(src[i:i+4],'little');assert 0<n<=8<<20 and i+4+n<=len(src)
   row=src[i:i+n+4];i+=4+n
   if row not in seen: rows.extend(row);seen.add(row)
  assert sha(p/'created-shaders.bin')==pin['cache/pipelines/created-shaders.bin'][1]
 copy(control/'cache/pipelines/created-shaders.bin',dest/'created-shaders.bin')
 (dest/'created-pipelines.bin').write_bytes(rows)
 copy(control/'cache/pipelines/quad-pipelines.txt',dest/'quad-pipelines.txt')
 print(len(seen),'descriptions',flush=True)
 rc=run(runpath,base,'preload',auto=False,timeout=1300)
 if rc:raise SystemExit(rc)
 print((runpath/'logs/play.log').read_text(errors='replace')[-600:])
if __name__=='__main__':prewarm(sys.argv[1])

