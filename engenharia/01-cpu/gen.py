"""Build a private CPU harness from the actual Rust implementations. No D3D device."""
import subprocess,re
from pathlib import Path
from trace import *
base='0175fa27aa00da84991a54cf769c4db64be707a0'
def code(file,live=False):
 path='crates/larp-gpu/src/'+file+'.rs'
 return Path('src',path).read_text('utf8') if live else subprocess.check_output(['git','-C','src','show',base+':'+path]).decode()
m=code('renderopt')
m=m[m.index('const STRIPES'):m.index('/// State shared')].replace('static ENABLED: OnceLock<bool> = OnceLock::new();','').replace('*ENABLED.get_or_init(|| enabled("LARP_VIEW_STRIPES"))','striped').replace('new(count: usize)','new(count: usize,striped:bool)')
def desc(live):
 s=code('descriptor',live)
 return s[s.index('#[repr(align(128))]\nstruct Stripe'):s.index('/// Diagnostics, per frame: record reads')]
src='#![allow(dead_code,unused_imports,unused_variables)]\nmod feedprobe{\n'+code('feedprobe',True).split('pub(crate) fn report')[0]+'}\n'
for k in [64,4096]:
 src+='mod made%d {use std::sync::{Mutex,MutexGuard,TryLockError,atomic::{AtomicU64,Ordering::Relaxed}};\n'%k+m.replace('usize = 64;',f'usize = {k};')+'}\n'
fold=code('renderopt',True)
src+='mod actual {use std::sync::{OnceLock,Mutex,MutexGuard,TryLockError,atomic::{AtomicU64,Ordering::Relaxed}};\n'+fold[fold.index('fn enabled('):fold.index('/// State shared')]+'}\n'
fold=fold[fold.index('const STRIPES'):fold.index('/// State shared')]
fold=fold[:fold.index('    pub(crate) fn new(')]+'    pub fn new(count:usize, striped:bool, folded:bool)->Self {Self::with_mode(count,striped,folded)}\n'+fold[fold.index('    fn with_mode'):]
src+='mod fold {use std::sync::{Mutex,MutexGuard,TryLockError,atomic::{AtomicU64,Ordering::Relaxed}};\n'+fold+'}\n'
for k in [64,256,1024,4096,0]:
 s=desc(k==0)
 if k>64:
  n=k.bit_length()-1
  s=s.replace('usize = 64;',f'usize = {k};').replace('(handle >> 5) as usize % STRIPES',f'((handle >> 5) ^ (handle >> {5+n}) ^ (handle >> {5+2*n})) as usize % STRIPES')
 src+='mod r%d {\n'%k+s+'pub fn word(h:u64)->u64{stripe(h).load(std::sync::atomic::Ordering::Acquire)}\n}\n'
Path('temp/driver.rs').write_text(src+Path('bench.rs').read_text('utf8'),encoding='utf8')
# Fit 3.2 operation counts to the distribution of observed call bursts; no inference of GPU time.
B=list(csv.DictReader(open('evidence/population.csv')))
for id,cohort in [('s3-diag',['B','U']),('s3-rua',['UI2','I','UIW'])]:
 rows=list(csv.DictReader(open('evidence/'+id+'-sample.csv')))
 blocks=sorted([r for r in B if r['n'] in cohort],key=lambda r:float(r['entries']))
 ids=sorted({int(r['frame']) for r in rows},key=lambda f:sum(int(r['calls']) for r in rows if int(r['frame'])==f))
 with open('evidence/'+id+'.txt','w') as out:
  for fi,p in zip(ids,[.1,.45,.75,.95]):
   b=blocks[int(p*len(blocks))]
   rr=[r for r in rows if int(r['frame'])==fi]
   total=sum(int(r['calls']) for r in rr)
   print('#',fi,b['n'],b['i'],b['entries'],b['placed'],total,file=out)
   # Each list stays on one lane. Merge lanes by first CPU, keep list order inside Execute.
   prior=0
   for c in sorted(set(int(r['call']) for r in rr)):
    batch=[r for r in rr if int(r['call'])==c]
    tids=sorted(set(int(r['tid']) for r in batch))
    lanes={}
    for r in batch:
     ix=int(r['list']);lane=lanes.setdefault(ix,tids.index(int(r['tid']))%2)
     upto=prior+int(r['calls'])
     def scale(k):return round(upto*float(b[k])/total)-round(prior*float(b[k])/total)
     print(c,lane,scale('entries'),scale('placed'),int(r['start']),int(r['end']),ix,file=out)
     prior=upto
   assert prior==total
