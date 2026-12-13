from pathlib import Path
g='crates/larp-gpu/src/'
def code(root,file):
 return Path(root,g,file+'.rs').read_text('utf8')
s='#![allow(dead_code,unused_imports,unused_variables)]\n'
for root in ['src','lab']:
 m=code(root,'renderopt')
 m=m[m.index('fn enabled('):m.index('/// State shared')]
 if root=='lab':
  m=m.replace('    fn with_mode','    pub fn with_mode')
 s+='mod '+root+' {use std::sync::{Mutex,OnceLock,MutexGuard,TryLockError,atomic::{AtomicU64,Ordering::Relaxed}};\n'+m+'}\n'
d=code('src','descriptor')
d=d[d.index('#[repr(align(128))]\nstruct Stripe'):d.index('/// Diagnostics, per frame: record reads')]
s+='mod record {\n'+d+'}\n'
Path('temp/driver.rs').write_text(s+Path('cross.rs').read_text('utf8'),'utf8')

