from pathlib import Path as P
b=P(__file__).parent
d=P("crates/larp-gpu/src/draw.rs").read_text()
old=d[d.index('/// Cache-line-padded per-thread'):d.index('/// The draws traced since')]
p=(b/'e371dfcc.patch').read_text()
part='\n'.join(x[1:] for x in p[p.index('+/// One list'):p.index('+    /// Shared total')].splitlines() if x.startswith('+'))+'\n}\n'
part=part.replace('c.swap(0, Ordering::Relaxed)','{ let v = c.load(Ordering::Relaxed); if v != 0 { c.store(0, Ordering::Relaxed); } v }')
(b/'counts.rs').write_text(part)
(b/'counter.rs').write_text('''use std::sync::atomic::{AtomicU64,Ordering};
static DRAWN: AtomicU64=AtomicU64::new(0);
static DISPATCHED: AtomicU64=AtomicU64::new(0);
static DROPPED: AtomicU64=AtomicU64::new(0);
''' +old+part+'''
fn main(){
 for n in [8u64,32,128,512] {
 let mut times=[Vec::new(),Vec::new()];
 for rep in 0..10 {
 let new=rep%2==1;
 let pre=drawn()+DRAWN.load(Ordering::Relaxed);
 let now=std::time::Instant::now();
 std::thread::scope(|s|{for _ in 0..8 {s.spawn(|| {
 let list=ListDrawCounts::new();
 for _ in 0..(1048576/n) {
 if new {for _ in 0..n {std::hint::black_box(&list).drew();}list.flush();}
 else {for _ in 0..n {inc_drawn();}}
 }
 });}});
 times[new as usize].push(now.elapsed().as_micros());
 assert_eq!(drawn()+DRAWN.load(Ordering::Relaxed)-pre,8388608);
 }
 for t in &mut times{t.sort();}
 println!("draws/list={n} 16 shards vs per-list, us for 8x1048576: {times:?}");
 }
}
''')
