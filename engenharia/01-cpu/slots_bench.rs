#[path="src/crates/larp-gpu/src/descriptor/host/slots.rs"] mod slots;
use slots::{Members,Changes};
use std::{time::Instant,sync::Mutex,collections::{BTreeSet,HashSet},hint::black_box};
const COUNT:u32=606782;
struct Store {
    members: Mutex<BTreeSet<u32>>,dirty:Mutex<HashSet<u32>>,
    indexed:Mutex<Members>,events:Mutex<Changes>
}
impl Store {
    fn new(indexed:bool)->Self{Self{members:Mutex::default(),dirty:Mutex::default(),indexed:Mutex::new(Members::new(COUNT,indexed)),events:Mutex::new(Changes::new(COUNT,indexed))}}
    fn update<const B:bool>(&self,idx:u32,state:u32) {
        if B{
            let mut slots=self.indexed.lock().unwrap();
            if state==2 {
                if slots.contains(&idx){self.events.lock().unwrap().insert(idx);}
            }else if slots.update(idx,state!=0){
                self.events.lock().unwrap().insert(idx);
            }
        }else{
            let mut slots=self.members.lock().unwrap();
            let mark=match state{0=>slots.remove(&idx),1=>{slots.insert(idx);true},_=>slots.contains(&idx)};
            if mark{self.dirty.lock().unwrap().insert(idx);}
        }
    }
    fn flush<const B:bool>(&self)->Vec<u32>{
        let mut out=if B{self.events.lock().unwrap().take().0}else{
            let mut guard=self.dirty.lock().unwrap();std::mem::take(&mut *guard).into_iter().collect()
        };
        out.sort_unstable();out.dedup();out
    }
}
type Rows=Vec<Vec<(u32,u32)>>;
fn make(file:&str,frac:usize,shape:u32)->Rows{
    let mut last=0;let mut out=Rows::new();let mut i=0usize;
    for line in std::fs::read_to_string(file).unwrap().lines(){
        if line.starts_with('#'){continue}
        let v:Vec<usize>=line.split_whitespace().map(|s|s.parse().unwrap()).collect();
        if last!=v[0]{last=v[0];out.push(vec![]);}
        for _ in 0..v[3] {
            i+=1;
            if i%100>=frac{continue}
            let idx=match shape{0=>i as u32%COUNT,1=>((i*64)%COUNT as usize) as u32,2=>((i*1664525+1013904223)%COUNT as usize) as u32,_=>i as u32%32};
            let b=out.last_mut().unwrap();
            b.push((idx,1));
            if i%11==0{b.push((idx,2));}
            if i%7==0{b.push((idx,0));}
            if i%13==0{b.push((idx,1));}
        }
    }out
}
fn run<const B:bool>(s:&Store,batches:&Rows,round:usize)->(f64,u64,f64){
 let start=Instant::now();let mut u=0;let mut drain=0;
 for (j,b) in batches.iter().enumerate(){
    for &(idx,state) in b{s.update::<B>(black_box(idx),state);}
    if (j+1)%round==0 || j+1==batches.len(){
     let t=Instant::now();let v=s.flush::<B>();drain+=t.elapsed().as_nanos();
     for i in v{u=(u as u64).wrapping_mul(31).wrapping_add(i as u64);}
    }
 }
 (start.elapsed().as_nanos() as f64/4000.,u,drain as f64/4000.)
}
fn main(){
 println!("session,stage,workers,shape,ratio,test,pair,order,a_us,b_us,a_drain,b_drain");
 for session in ["s3-diag","s3-rua"]{
  for shape in 0..4{
   for frac in [1,10,100]{
    let b=make(&format!("evidence/{session}.txt"),frac,shape);
    for round in [1,8]{
     for indexed in [false,true]{let s=Store::new(indexed);
     for j in 0..=24{
      let (a,c)=if j%2==0{(run::<false>(&s,&b,round),run::<true>(&s,&b,round))}else{
       let c=run::<true>(&s,&b,round);(run::<false>(&s,&b,round),c)
      };
      assert_eq!(a.1,c.1);
      assert!(s.indexed.lock().unwrap().snapshot().into_iter().eq(s.members.lock().unwrap().iter().copied()));
      if j>0{println!("{session},slots,{},{shape},{frac},{round},{j},{},{},{},{},{}",if indexed{1}else{0},j%2,a.0,c.0,a.2,c.2);}
     }}
    }
   }
  }
 }
}
