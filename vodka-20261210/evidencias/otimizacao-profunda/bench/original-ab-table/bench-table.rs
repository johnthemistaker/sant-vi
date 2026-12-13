use std::{hint::black_box,time::Instant};
enum Described { Transient(u64), Persistent(u32), None }
struct Persistent { layouts: Vec<u64> }
fn persistent() -> Option<&'static Persistent> { None }
extern crate self as tracing;
#[macro_export]
macro_rules! warn { ($($tokens:tt)*) => {{}} }
include!("table_extraida.rs");
fn main() {
    let mut args=std::env::args().skip(1);
    let arm=args.next().unwrap();
    let rep=args.next().unwrap();
    for n in [8usize,16,32,64,128] {
        let mut bytes=vec![0u8;24+n*4];
        bytes[8..10].copy_from_slice(&256u16.to_le_bytes());
        bytes[11]=n as u8/2;
        bytes[13]=n as u8/4;
        bytes[15]=n as u8-bytes[11]-bytes[13];
        for i in 0..n {
            bytes[24+i*4..28+i*4].copy_from_slice(&(((i*13%64) as u32)<<16).to_le_bytes());
        }
        let mut decoded=Vec::with_capacity(n);
        assert_eq!(entries(Described::Transient(bytes.as_ptr() as u64),&mut decoded),Some(256));
        assert_eq!(decoded.len(),n);
        for kind in ["igual","diverge_inicio","diverge_fim"] {
            let mut previous: Vec<_>=decoded.iter().enumerate().map(|(i,v)| v | ((i as u32 & 7)<<24)).collect();
            match kind {
                "diverge_inicio"=>previous[0]^=1,
                "diverge_fim"=>previous[n-1]^=1,
                _=>{},
            }
            let expected=kind=="igual";
            assert_eq!(shape(&decoded,&previous),expected);
            assert_eq!(decoded.iter().zip(&previous).all(|(a,b)|(a^b)&(INDEX|3<<CLASS_SHIFT)==0),expected);
            let digest=decoded.iter().fold(0u64,|a,&b| a.rotate_left(7)^(b as u64));
            let rounds=1_200_000 / n;
            for scope in ["predicado","decodificacao_e_predicado"] {
                let mut scratch=Vec::with_capacity(n);
                let closure=|scratch:&mut Vec<u32>| {
                    if scope=="predicado" {
                        black_box(shape(black_box(&decoded),black_box(&previous)))
                    } else {
                        scratch.clear();
                        black_box(entries(Described::Transient(black_box(&bytes).as_ptr() as u64),scratch));
                        black_box(shape(black_box(scratch),black_box(&previous)))
                    }
                };
                for _ in 0..100 { assert_eq!(closure(&mut scratch),expected); }
                let begin=Instant::now();
                let mut matches=0;
                for _ in 0..rounds { matches+=usize::from(closure(&mut scratch)); }
                let time=begin.elapsed().as_nanos() as f64 / rounds as f64;
                assert_eq!(matches,if expected {rounds}else{0});
                println!("{arm},{rep},{scope},{kind},{n},{digest:016x},{time:.2}");
            }
        }
    }
}

