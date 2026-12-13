from campanha import *
def backup(folder):
 check(dst.resolve()==dst and folder.resolve()==folder and folder.parent==Path('C:/Sant-VI-dev/Fluxo-01/sessoes'),'path')
 log=folder/'logs';check((log/'exit.json').exists(),'exit')
 audit=results/folder.name
 if not audit.exists():shutil.copytree(log,audit)
 for f in log.rglob('*'):
  if f.is_file():check(sha(f)==sha(audit/f.relative_to(log)),'backup')
 cache=load(dst/'suporte/seed.json')['files']
 check(sha(dst/'seed/cache.zip')==load(dst/'suporte/seed.json')['archive_sha256'],'seed')
 freed=0
 for k,h in cache.items():
  if not k.startswith('cache/') or k.startswith('cache/pipelines/s3-cost-'):continue
  file=folder/k
  if file.is_file() and file.resolve()==file and file.is_relative_to(folder/'cache') and '..' not in file.parts and file.stat().st_nlink==1 and sha(file)==h:
   freed+=file.stat().st_size;file.unlink()
 with (results/'execucao.log').open('a',encoding='utf8') as fp:print('copia conferida',folder.name,freed,file=fp)
if __name__=='__main__':backup(dst/'sessoes'/sys.argv[1])

