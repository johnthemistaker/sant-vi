from session import *
import argparse
def inputs(source,taget):
 inv=clone(source,taget,['cache'])
 pin={k:v for k,v in read(frozen).items() if k.startswith('data/')}
 inv.update(clone(control,taget,['data'],pin))
 put(taget/'inicio.json',inv)
 return hashlib.sha256(json.dumps(inv,sort_keys=True).encode()).hexdigest()
if __name__=='__main__':
 processcheck()
 p=argparse.ArgumentParser()
 p.add_argument('name')
 p.add_argument('--rev',default='436f08c')
 p.add_argument('--source',default='prepare-436f08c')
 for k,v in [('block',32),('alias',0),('detile',0),('direct',0),('profile',30),('diag',0),('allcompute',1),('compact',0),('duration',60),('timeout',1000)]:p.add_argument('--'+k,default=v,type=int)
 cfg=vars(p.parse_args());name=cfg.pop('name');rev=cfg.pop('rev');seed=cfg.pop('source')
 assert all(re.fullmatch('[a-zA-Z0-9_-]+',v) for v in (name,rev,seed))
 path=ssd/'sessoes'/name
 base=ssd/'builds'/rev
 for key,h in read(base/'files.json').items():check(sha(base/key)==h,key)
 precursor=ssd/'sessoes'/seed
 from verify_seed import seed_ok
 seed_ok(precursor)
 mkdir(path)
 (path/'logs').mkdir();(path/'temp').mkdir()
 print('snapshot',inputs(precursor,path),flush=True)
 sys.exit(run(path,base,'test',**cfg))


