#[path="../src/crates/larp-gpu/src/descriptor/host/slots.rs"] mod slots;
use std::{sync::{Barrier,atomic::{AtomicU64,Ordering::*}},time::Instant,hint::black_box};
#[derive(Clone,Copy)]
struct Work{lane:usize,reads:usize,writes:usize,us:usize}
type Batch=Vec<Work>;
fn load(id:&str)->Vec<Batch>{
 let mut out=vec![];let mut prev=0;
 for l in std::fs::read_to_string(format!("evidence/{id}.txt")).unwrap().lines(){
  if l.starts_with('#'){continue}
  let r:Vec<usize>=l.split_whitespace().map(|s|s.parse().unwrap()).collect();
  if r[0]!=prev{out.push(Vec::new());prev=r[0];}
  out.last_mut().unwrap().push(Work{lane:r[1],reads:r[2],writes:r[3],us:r[5]-r[4]});
 }
 out
}
#[repr(C,align(32))]
#[derive(Clone,Copy)]
struct Slot([u32;8]);
fn address(i:usize,shape:usize)->usize{
 match shape{0=>i&16383,1=>(i*64)&16383,2=>(i.wrapping_mul(12347)^(i>>2))&16383,3=>i&7,_=>unreachable!()}
}
// Separate actual memory for readers and writer, shared metadata as in the runtime.
// The occupied span is deliberately compressed. No concurrent non-atomic access.
fn trial<F:Fn(usize,usize,usize,usize)+Sync>(batches:&[Batch],active:usize,run:F)->(f64,f64){
 trial_flush(batches,active,run,||{})
}
fn trial_flush<G:Fn()+Sync,F:Fn(usize,usize,usize,usize)+Sync>(batches:&[Batch],active:usize,run:F,flush:G)->(f64,f64){
 let bar=Barrier::new(active);let worst=AtomicU64::new(0);
 let task=|lane:usize|{
   let mut i=0;
   bar.wait();let start=Instant::now();
   for batch in batches{
    for x in batch{
     if active==1||lane==0{run(0,i,x.writes,x.us);i+=x.writes;}
     if active==1||lane==1+x.lane{run(1+x.lane,i,x.reads,x.us);i+=x.reads;}
    }
    bar.wait();
    if lane==0 {flush();}
   }
   worst.fetch_max(start.elapsed().as_nanos() as u64,Relaxed);
  };
 std::thread::scope(|scope|{
  for t in 1..active{let f=&task;scope.spawn(move||f(t));}
  task(0);
 });
 (worst.load(Relaxed) as f64/4000.,0.)
}
macro_rules! record {
 ($mod:ident,$b:expr,$workers:expr,$shape:expr,$buf:expr)=>{{
  let base=$buf;
  trial($b,$workers,|lane,i,n,_|{
   for k in i..i+n{
    let p=base+(lane*16384+address(k,$shape))*32;
    if lane==0{
     let _writing=$mod::writing(p as u64);
     unsafe{(p as *mut Slot).write_volatile(Slot([k as u32;8]))}
    }else{
     let words=$mod::read_record::<8>(p as u64);
     black_box(words);
    }
   }
  })
 }}
}
macro_rules! view {
 ($mod:ident,$b:expr,$workers:expr,$shape:expr,$made:expr,$ratio:expr)=>{{
  trial($b,$workers,|lane,i,n,_|{
   let n=if lane==0{n}else{if $ratio==0{0}else{(i+n)/$ratio.max(1)-i/$ratio.max(1)}};
   for k in i..i+n{
    let idx=address(k,$shape) + if $shape==3{0}else{lane*16384};
    let mut g=$made.lock(idx as u32);
    let v=g.get();g.set(black_box(v.wrapping_add(1)));
   }
  })
 }}
}

// Timing of a full sampled batch and lookup, excluding formatting and D3D calls.
// Keep each list on its assigned lane. Simulate a mix of state, writes and reads.
// Never race actual data. The metadata are shared. Synthetic duration scales a small
// dependent computation by observed per-chunk time (capped for extreme outliers).

// Stateful publication test with the same two locks as the real buffer pass.
struct Registry {
 tree:std::sync::Mutex<std::collections::BTreeSet<u32>>,
 changed:std::sync::Mutex<std::collections::HashSet<u32>>,
 live:std::sync::Mutex<slots::Members>,
 journal:std::sync::Mutex<slots::Changes>
}
impl Registry{
 fn new(bits:bool)->Self{
  Self{tree:Default::default(),changed:Default::default(),live:std::sync::Mutex::new(slots::Members::new(606782,bits)),journal:std::sync::Mutex::new(slots::Changes::new(606782,bits))}
 }
 fn update<const CURRENT:bool>(&self,idx:u32,v:bool){
  if CURRENT{
   let mut set=self.live.lock().unwrap();
   if set.update(idx,v){self.journal.lock().unwrap().insert(idx);}
  }else{
   let mut set=self.tree.lock().unwrap();
   let was=if v{set.insert(idx);true}else{set.remove(&idx)};
   if was{self.changed.lock().unwrap().insert(idx);}
  }
 }
 fn drain<const CURRENT:bool>(&self){
  let mut parts:Vec<u32>=if CURRENT{
   let (slots,n)=self.journal.lock().unwrap().take();
   if feedprobe::enabled(){feedprobe::buffer_pass(n,slots.len());}
   slots
  }else{
   let mut g=self.changed.lock().unwrap();std::mem::take(&mut *g).into_iter().collect()
  };
  parts.sort_unstable();parts.dedup();black_box(parts);
 }
}
macro_rules! mixed {
 ($r:ident,$made:expr,$b:expr,$workers:expr,$shape:expr,$ratio:expr,$base:expr,$live:expr,$reg:expr)=>{{
  trial_flush($b,$workers,|lane,i,n,us|{
   let mut acc=black_box(i as u64);
   for _ in 0..us.min(500)*3{acc=acc.wrapping_mul(0x9e3779b97f4a7c15).rotate_left(13)}
   black_box(acc);
   for k in i..i+n{
    let idx=lane*16384+address(k,$shape);
    let p=$base+idx*32;
    if lane==0{
     let _writing=$r::writing(p as u64);
     unsafe{(p as *mut Slot).write_volatile(Slot([k as u32;8]))}
    }else{
     let words=$r::read_record::<8>(p as u64);
     assert_eq!(words,[17;8]);
    }
    if (lane==0 && k%8==0) || (lane!=0 && $ratio!=0 && k%$ratio.max(1)==0){
     let mut g=if $live && feedprobe::enabled(){
      feedprobe::made();
      $made.try_lock(idx as u32).unwrap_or_else(||{
       let t=Instant::now();let g=$made.lock(idx as u32);feedprobe::contention(t);g
      })
     }else{$made.lock(idx as u32)};
     $reg.update::<$live>(idx as u32,k%11!=0);
     let v=g.get();g.set(black_box(v.wrapping_add(1)));
    }
   }
  },||$reg.drain::<$live>())
 }}
}
fn sample_probe(){
 for rep in 0..12{
  let start=Instant::now();
  for n in 1..10001{
   let _g=feedprobe::begin();
   if feedprobe::enabled(){
    let last=feedprobe::now();
    feedprobe::drained(last,last,3,1,0,1);
    feedprobe::sent(n,feedprobe::now());
    feedprobe::gap(n,500,1000000,true);
   }
   feedprobe::finish();
  }
  eprintln!("probe {} {} {}",feedprobe::enabled(),rep,start.elapsed().as_nanos()/10000);
 }
}
fn proof(){
 let m=made64::Made::new(16384,true);
 let g=m.lock(0);assert!(m.try_lock(64).is_none());assert!(m.try_lock(1).is_some());drop(g);
 let one=made64::Made::new(128,false);
 let g=one.lock(0);assert!(one.try_lock(1).is_none());drop(g);
 let mut data=vec![Slot([77;8]);512];
 let h=data.as_mut_ptr() as u64;
 let g=r64::writing(h+2048);
 assert_eq!(r64::word(h)&65535,1);
 let b=Barrier::new(3);
 std::thread::scope(|s|{
  for _ in 0..2{let b=&b;s.spawn(move||{b.wait();assert_eq!(r64::read_record::<8>(h),[77;8]);});}
  b.wait();std::thread::sleep(std::time::Duration::from_millis(2));drop(g);
 });
 let g=r4096::writing(h+2048);assert_eq!(r4096::word(h)&65535,0);drop(g);
 let old=std::panic::take_hook();std::panic::set_hook(Box::new(|_|{}));
 assert!(std::panic::catch_unwind(||{let _g=r64::writing(h);let _g2=r64::writing(h+2048);panic!()}).is_err());
 std::panic::set_hook(old);assert_eq!(r64::word(h)&65535,0);
 for n in 1..4096{
  let _g=r64::writing(h);data[0]=Slot([n;8]);drop(_g);assert_eq!(r64::read_record::<8>(h),[n;8]);
 }
 for m in [&one,&m]{
  std::thread::scope(|s|{for _ in 0..3{s.spawn(||{for _ in 0..4096{let mut g=m.lock(0);let v=g.get();g.set(v+1);}});}});
  assert_eq!(m.lock(0).get(),3*4096);
 }
}

#[link(name="kernel32")]
unsafe extern "system" {
 fn GetCurrentProcess()->isize;
 fn GetPriorityClass(proc:isize)->u32;
 fn K32GetProcessMemoryInfo(proc:isize,buf:*mut u8,size:u32)->i32;
}
fn memory(){
 unsafe{
  let mut counters=[0u64;10];
  assert_ne!(K32GetProcessMemoryInfo(GetCurrentProcess(),counters.as_mut_ptr().cast(),80),0);
  eprintln!("peakWorkingSet={} peakPagefile={} private={} priority={}",counters[1],counters[8],counters[9],GetPriorityClass(GetCurrentProcess()));
 }
}
fn main(){
 assert_eq!(unsafe{GetPriorityClass(GetCurrentProcess())},0x40);

 if let Some(mode)=std::env::args().nth(1){
  let m=actual::Made::new(256);
  let g=m.lock(0);
  assert!(m.try_lock(0).is_none());
  assert_eq!(m.try_lock(1).is_some(),mode!="single");
  assert_eq!(m.try_lock(64).is_some(),mode=="fold64");
  drop(g);
  println!("actual flag {mode} ok");
  return;
 }
 proof();sample_probe();
 let mut mem=vec![Slot([17;8]);49152];
 let buf=mem.as_mut_ptr(); // pass pointer value only
 let base=buf as usize;
 let one=made64::Made::new(606782,false);
 let stripes=made64::Made::new(606782,true);
 let folded=fold::Made::new(606782,true,true);
 let final_one=fold::Made::new(606782,false,false);
 let final_legacy=fold::Made::new(606782,true,false);
 let wide=made4096::Made::new(606782,true);
 println!("session,stage,workers,shape,ratio,test,pair,order,a_us,b_us");
 for id in ["s3-diag","s3-rua"]{
  let b=load(id);
  let cases=[(1,0,32usize),(3,0,32),(3,1,32),(3,2,32),(3,3,32),(3,0,0),(3,2,4)];
  for (workers,shape,ratio) in cases{
   let incumbent=Registry::new(false);
   let final_reg=Registry::new(false);
   let bits=Registry::new(true);
   let run=|mode|{
    let t=match mode{
     10=>mixed!(r64,one,&b,workers,shape,ratio,base,false,incumbent),
     11=>mixed!(r0,final_one,&b,workers,shape,ratio,base,true,final_reg),
     12=>mixed!(r0,folded,&b,workers,shape,ratio,base,true,final_reg),
     13=>mixed!(r0,final_legacy,&b,workers,shape,ratio,base,true,final_reg),
     14=>mixed!(r0,final_one,&b,workers,shape,ratio,base,true,bits),
     15=>mixed!(r0,folded,&b,workers,shape,ratio,base,true,bits),
     1=>view!(made64,&b,workers,shape,one,ratio),
     2=>view!(made64,&b,workers,shape,stripes,ratio),
     4=>view!(fold,&b,workers,shape,folded,ratio),
     3=>view!(made4096,&b,workers,shape,wide,ratio),
     64=>record!(r64,&b,workers,shape,base),
     256=>record!(r256,&b,workers,shape,base),
     1024=>record!(r1024,&b,workers,shape,base),
     4096=>record!(r4096,&b,workers,shape,base),
     0=>record!(r0,&b,workers,shape,base),
     _=>unreachable!()
    };t.0
   };
   for (a,test) in [(10,10),(10,11),(10,12),(10,13),(10,14),(10,15),(1,1),(1,2),(1,3),(1,4),(64,64),(64,256),(64,1024),(64,4096),(64,0)]{
    if a==64 && ratio!=32{continue}
    run(a);run(test);
    if a==10 && test!=10{
     let registry=if test>=14{&bits}else{&final_reg};
     assert!(registry.live.lock().unwrap().snapshot().into_iter().eq(incumbent.tree.lock().unwrap().iter().copied()));
    }
    for j in 0..24{
     let (x,y)=if j%2==0{(run(a),run(test))}else{let y=run(test);(run(a),y)};
     println!("{id},{},{workers},{shape},{ratio},{test},{j},{},{x},{y}",if a==1{"made"}else if a==10{"mixed"}else{"record"},j%2);
    }
   }
  }
 }
 memory();
}

