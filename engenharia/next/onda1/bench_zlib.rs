use std::hint::black_box;
use std::time::Instant;
type HRESULT = i32;
#[path="../src/crates/larp-hle/src/modules/dstorage/reuse.rs"]
mod reuse;
fn inflate(s:&[u8],d:&mut[u8])->Result<usize,HRESULT>{
 thread_local!{ static Z:std::cell::RefCell<larp_deflate::Decompressor>=std::cell::RefCell::new(larp_deflate::Decompressor::new().unwrap()); }
 Z.with_borrow_mut(|z|z.zlib(s,d).map_err(|_|1))
}
fn main(){
 for name in ["repeated","mixed","noise"]{
 let source=std::fs::read(format!("{name}.z")).unwrap();
 let plain=std::fs::read(name).unwrap();
 let mut output=vec![90;plain.len()+7];
 for _ in 0..4{
 let n=reuse::inflate(&source,&mut output).unwrap();
 assert_eq!(n,plain.len());assert_eq!(&output[..n],plain.as_slice());assert_eq!(output[n..],[90;7]);output.fill(90);
 }
 let mut times=[vec![],vec![]];
 for k in 0..14{
 for j in [k%2,1-k%2]{
 let f=if j==0{inflate}else{reuse::inflate};let t=Instant::now();
 for _ in 0..64 {black_box(f(black_box(&source),black_box(&mut output)).unwrap());}
 times[j].push(t.elapsed().as_nanos()/64);
 }}
 for t in &mut times{t.sort();}
 println!("{name}: input={} output={} direct={} ns cached={} ns",source.len(),plain.len(),times[0][7],times[1][7]);
 let mut a=vec![0x55;plain.len()];let mut b=a.clone();
 let bad=&source[..source.len()-5];
 let err=inflate(bad,&mut a);assert!(err.is_err());assert_eq!(err,reuse::inflate(bad,&mut b));assert_eq!(a,b);
 }
}