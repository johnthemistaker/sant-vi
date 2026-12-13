// Isolated CPU model of Vodka 0.7.0 ad61e457 descriptor.rs (GPL-3.0).
// Payload is atomic. The second guard is a distinct colliding address.
use std::{sync::{Barrier,atomic::{AtomicU64,Ordering::*,fence}},time::{Duration,Instant}};
#[link(name="synchronization")]
unsafe extern "system" {
 fn WaitOnAddress(p:*mut u64,old:*const u64,size:usize,ms:u32)->i32;
 fn WakeByAddressAll(p:*mut u64);
}
#[link(name="kernel32")]
unsafe extern "system" {
 fn GetCurrentThread()->isize;
 fn QueryThreadCycleTime(h:isize,c:*mut u64)->i32;
}
fn cycles()->u64{let mut n=0;unsafe{assert_ne!(QueryThreadCycleTime(GetCurrentThread(),&mut n),0)}n}
const PARK:u64=65536;
const MASK:u64=PARK-1;
struct Guard<'a>(&'a AtomicU64,bool);
fn begin(x:&AtomicU64,park:bool)->Guard<'_>{x.fetch_add(1,Relaxed);fence(Release);Guard(x,park)}
impl Drop for Guard<'_>{
 fn drop(&mut self){
  let old=self.0.fetch_add(if self.1{2*PARK-1}else{PARK-1},Release);
  if self.1 && old&(PARK|MASK)==PARK|1 {
   self.0.fetch_and(!PARK,Release);
   unsafe{WakeByAddressAll(self.0.as_ptr())}
  }
 }
}
fn read(x:&AtomicU64,payload:&[AtomicU64;2],park:bool)->(u64,u64){
 let mut spins=0;let mut parks=0;
 loop{
  let old=x.load(Acquire);
  if old&MASK==0{
   let [a,b]=payload.each_ref().map(|p|p.load(Relaxed));fence(Acquire);
   if x.load(Relaxed)==old{assert_eq!(a,b);return (a,parks)}
  }else if park && spins>=32 {
   let mark=old|PARK;
   if old==mark || x.compare_exchange(old,mark,Relaxed,Relaxed).is_ok(){
    parks+=1;unsafe{WaitOnAddress(x.as_ptr(),&mark,8,1);}
   }
   spins=0;
  }
  spins+=1;std::hint::spin_loop()
 }
}
fn trial(us:u64,park:bool)->(u64,u64,u64){
 let word=AtomicU64::new(if park{u64::MAX-2*PARK+1}else{u64::MAX-PARK+1});
 let data=[AtomicU64::new(1),AtomicU64::new(0)];
 let barrier=Barrier::new(3);let g=begin(&word,park);let g2=begin(&word,park);
 std::thread::scope(|scope|{
  let reader=||{
   barrier.wait();let t=Instant::now();let c=cycles();
   let (v,n)=read(&word,&data,park);assert_eq!(v,1);
   (t.elapsed().as_nanos() as u64,cycles()-c,n)
  };
  let a=scope.spawn(reader);let b=scope.spawn(reader);
  barrier.wait();drop(g2);
  if us>500{std::thread::sleep(Duration::from_micros(us));}
  else{let t=Instant::now();while t.elapsed().as_micros()<us as u128{std::hint::spin_loop();}}
  data[1].store(1,Relaxed);drop(g);
  let (t1,c1,n1)=a.join().unwrap();let(t2,c2,n2)=b.join().unwrap();
  assert_eq!(word.load(Acquire)&MASK,0);
  (t1.max(t2),c1+c2,n1+n2)
 })
}
fn main(){
 for p in [false,true]{
  let x=AtomicU64::new(0);
  let d=[AtomicU64::new(0),AtomicU64::new(0)];
  std::thread::scope(|s|{
   let task=||{for _ in 0..50000{read(&x,&d,p);}};
   s.spawn(task);s.spawn(task);
   for i in 1..50001{let _guard=begin(&x,p);d[0].store(i,Relaxed);d[1].store(i,Relaxed);}
  });
  assert_eq!(read(&x,&d,p).0,50000);
 }
 println!("delay_us,pair,park,last_reader_ns,cycles,waits");
 for us in [0,10,100,2000]{
  for rep in 0..26{
   for p in [rep%2==0,rep%2!=0]{
    let (t,c,n)=trial(us,p);
    if rep>=2{println!("{us},{rep},{p},{t},{c},{n}")}
   }
  }
 }
}
