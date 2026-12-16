from install import *
import re
def main():
 record=read(work/'installed.json')
 head=record['commit']
 assert git('rev-parse','HEAD')==head and not git('status','--porcelain')
 assert sha(exe)==record['sha256'] and record['marker'].encode() in exe.read_bytes()
 assert inventory(installed)==read(work/'original.json')|record['new']
 assert len(record['new'])==4 and len(record['original'])==8
 assert all(sha(backup/k)==v for k,v in record['original'].items())
 assert all(sha(p)==record['metadata'][p.name] for p in (build,catalog,caps))
 meta=read(backup/'suporte/build.json')
 meta.update(commit=head,buildId='sant-next-'+head)
 meta['files']['bin/SantVi.exe']=record['sha256']
 for k,h in record['new'].items():
  meta['files']['bin/shader-replace/'+k]=h
 assert read(build)==meta
 rows=read(backup/'launcher/versoes.json')
 entry(rows).update(commit=head,buildId='sant-next-'+head,sha256=record['sha256'].upper())
 assert read(catalog)==rows
 capabilities=read(backup/'launcher/capacidades-builds.json')
 capabilities['installed']['sant-vi-next']['commit']=head
 capabilities['builds'][head]=capabilities['builds'][old]
 assert read(caps)==capabilities
 assert read(work/'after.json')==read(work/'before.json')
 assert sha(ini)==read(work/'before.json')['settings']
 for key in ['launcher','direct']:
  pre=read(work/'pre-plans.json')[key]
  pre['plan']['build']=head
  assert pre['code']==0 and pre==read(work/'post-plans.json')[key]
 print('Verified executable, 196 shaders, all three metadata JSONs, 8 backup files, dry-run plans, settings and cache.')
 print(head,record['sha256'])
if __name__=='__main__': main()
