"""Seal a local snapshot of scripts, validation reports and summaries without private caches."""
from audit25 import *
from zipfile import ZipFile,ZIP_DEFLATED
import ast
def main():
 assert __debug__
 meta=load(ev/'audit.json')
 expected=meta['source']['commit']
 assert expected==rev==load(ev/'results.json')['commit']
 assert meta['release']['exe']==sha(built/'vodka.exe') and meta['reference']['drs']==drs()
 assert sha(ev/'AB.sha256')==meta['file_list']
 assert meta['manifest']==sha(base/'candidata/manifest.json')
 assert sha(ssd/'rc25.exe')==meta['release']['test']
 assert {p.name for p in base.glob('*.cmd')}=={k+'.cmd' for k,v,x in options() if not k.startswith('opcoes/')}
 assert not any((ssd/'sessoes').iterdir())
 names=set()
 for doc in ('RELATORIO.md','PROTOCOLO-AB.md'):
  for x in re.findall(r'\]\(([^)]+)\)',(root/doc).read_text('utf8')):
   if x.startswith('t3-thread:'):continue
   file=root/x.replace('%20',' ')
   assert file.exists(),file
   names.add(str(file.resolve()))
 archive=root/'patches'/rev[:12]/'fonte-c04efd1.zip'
 with ZipFile(archive) as z:
  assert z.testzip() is None
  assert {n.split('/',1)[1] for n in z.namelist() if not n.endswith('/')}==set(git('ls-tree','-r','--name-only','HEAD').decode().splitlines())
 for file in root.glob('*.py'):ast.parse(file.read_text('utf8'))
 paths=[root/name for name in 'acceptance.ps1 profiles.ps1 env.ps1 matrix.ps1 memory.ps1 reproduzir.ps1 release.ps1 checkpso.ps1 analisar.py telemetria.py audit25.py check_history.py check_training.py dry25.py hintbench.py learn.py metrics.py pack25.py pressure.py psoreplay.py results.py rotation.py shelf_model.py stability.py support.py timeline09.py training.py validation.py preservar.py conferir.py RELATORIO.md PROTOCOLO-AB.md adaptive.f2'.split()]
 paths+=list((root/'logs').glob('*.log'))
 paths+=[p for p in ev.glob('*') if p.suffix in ('.json','.sha256','.html','.csv','.f2','.s25')]
 for label in ('laterc25','turnrc25','bindrc25','fullrc25'):
  paths+=list((ev/label).glob('*.*'))
 for p in paths:check(p)
 snapshot=root/'validacao-c04efd1.zip'
 with ZipFile(snapshot,'x',compression=ZIP_DEFLATED,compresslevel=5) as z:
  for p in paths:z.write(p,p.relative_to(root).as_posix())
 with ZipFile(snapshot) as z:assert z.testzip() is None and len(z.namelist())==len(paths)
 items=[snapshot,archive,*[archive.parent/n for n in ['serie.mbox','fase25.patch','commits.txt']],root/'RELATORIO.md',root/'PROTOCOLO-AB.md',ev/'AB.sha256',ev/'results.json',ev/'audit.json',built/'vodka.exe']
 write(root/'ENTREGA.sha256',sums({p.relative_to(root).as_posix():sha(p) for p in items}))
 print('OK',len(names),'document links',len(paths),'snapshot entries',meta['total'],'payload files',meta['release']['exe'])
if __name__=='__main__':main()

