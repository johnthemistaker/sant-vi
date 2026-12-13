from session import *
processcheck()
path=ssd/'sessoes/sant-control-02'
root=f25/'AB/candidata'
base=ssd/'controle'
check(sha(root/'bin/vodka.exe')=='01aeac7fd9c03f8f7db258f1d45cc44ec7d57c5eb87ba55afcef05ba64cb4cdd','control')
title()
if not base.exists():
 mkdir(base)
 for it in read(root/'manifest.json')['files']:
  name=it['name']
  check(copy(root/name,base/name)==it['sha256'].lower(),name)
check(sha(base/'bin/vodka.exe')==sha(root/'bin/vodka.exe'),'control')
mkdir(path);(path/'logs').mkdir();(path/'temp').mkdir()
put(path/'inicio.json',clone(control,path,['data','cache'],read(frozen)))
sys.exit(run(path,base,'control',timeout=540))

