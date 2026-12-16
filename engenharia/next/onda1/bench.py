from pathlib import Path
v=Path(__file__).parent
s=(v.parent/'src/crates/larp-gpu/src/shadow.rs').read_text('utf8')
f=s[s.index('fn changed_runs_scalar('):s.index('/// Host copies alive (also those only')]
(v/'bench.rs').write_text(f+'''
use std::{hint::black_box,time::Instant};
fn main(){
 for n in [4096usize,65536] {
  let a=vec![0u8;n];
  for step in [0,1,4,64,1024] {
   let mut b=a.clone();
   if step!=0 { for x in (0..n).step_by(step){b[x]=1;} }
   assert_eq!(changed_runs_scalar(&a,&b),changed_runs(&a,&b));
   let mut raw=[vec![],vec![]];
   for i in 0..12{
    for j in [i%2,1-i%2] {
     let f=if j==0{changed_runs_scalar}else{changed_runs};
     let iters=if step==4 {64} else {256};
     let t=Instant::now();
     for _ in 0..iters {black_box(f(black_box(&a),black_box(&b)));}
     raw[j].push(t.elapsed().as_nanos() as f64 / iters as f64);
    }
   }
   for x in &mut raw{x.sort_by(f64::total_cmp);}
   println!("bytes={n} step={step} scalar_ns={:.1} candidate_ns={:.1}",raw[0][6],raw[1][6]);
  }
 }
}
''','utf8')