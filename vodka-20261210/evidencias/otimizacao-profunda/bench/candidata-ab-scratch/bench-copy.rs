use std::{hint::black_box, time::Instant};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
struct CopySpan { copy: usize, from: u64, to: u64 }

include!("planner_extraido.rs");
mod copy_stream { include!("stream_extraido.rs"); }

type Upload = (usize, u64, u64);

fn next(seed: &mut u64) -> u64 {
    *seed ^= *seed << 13;
    *seed ^= *seed >> 7;
    *seed ^= *seed << 17;
    *seed
}

fn cases(kind: &str, n: usize) -> Vec<Vec<Upload>> {
    let mut seed = 0x6ee69b324595afd9;
    (0..32).map(|batch| {
        let destinations = match kind {
            "intercalado" => 5,
            "fed_esparso" => 1,
            _ => 9 + batch % 7,
        };
        let mut c: Vec<_> = (0..n).map(|i| {
            let dest = if kind=="desigual" && i%5!=0 {0} else {i % destinations};
            let at = if kind=="desigual" {i as u64*9} else {((i/destinations)*6) as u64};
            let len = match kind {
                "sobreposto" => 5 + next(&mut seed) % 12,
                "misto" if dest % 4 == 0 => 9,
                "fed_esparso" if (i+batch)%41==0 => 9,
                "desigual" if i%41==0 => 12,
                _ => 4,
            };
            (dest, at, len)
        }).collect();
        if kind=="linear" {c.sort_unstable();}
        else if kind!="intercalado" {
            for i in (1..c.len()).rev() {
                let j = next(&mut seed) as usize % (i + 1);
                c.swap(i, j);
            }
        }
        c
    }).collect()
}

fn oracle(input: &[Upload], spans: &[CopySpan]) {
    let mut expected = std::collections::BTreeMap::new();
    for (i, &(dest, at, len)) in input.iter().enumerate() {
        for pos in at..at+len {
            expected.insert((dest, pos), (i, pos - at));
        }
    }
    let mut actual = std::collections::BTreeMap::new();
    let mut last_key = None;
    for span in spans {
        let (dest, at, len) = input[span.copy];
        assert!(at <= span.from && span.from < span.to && span.to <= at + len);
        assert!(last_key.is_none_or(|last| last < (dest, span.from)));
        last_key = Some((dest, span.from));
        for pos in span.from..span.to {
            assert!(actual.insert((dest, pos), (span.copy, pos - at)).is_none());
        }
    }
    assert_eq!(actual, expected);
}

fn main() {
    let mut args = std::env::args().skip(1);
    let arm = args.next().expect("arm");
    let rep: usize = args.next().expect("rep").parse().unwrap();
    for kind in ["linear","intercalado","disjunto","fed_esparso","desigual","misto","sobreposto"] {
        for n in [1,4,8,64,256,800,1024] {
            let replays = cases(kind,n);
            let mut out_count = 0;
            let mut digest = 0xcbf29ce484222325u64;
            for input in &replays {
                let spans = copy_spans(input.iter().copied());
                oracle(input, &spans);
                out_count += spans.len();
                for span in spans {
                    for x in [span.copy as u64,span.from,span.to] {
                        digest = (digest ^ x).wrapping_mul(0x100000001b3);
                    }
                }
            }
            let plan = |input: &[Upload]| {
                let upload = |i| {
                    let (to,at,len)=input[i];
                    copy_stream::Upload{to,from:i%7,at,offset:i as u64*23,len,class:i%3}
                };
                let plan=copy_stream::prepare(input.len(),upload);
                let mut calls=0;
                plan.emit(upload,|i,at,off,len| {black_box((i,at,off,len)); calls+=1;});
                calls
            };
            for input in &replays {black_box(plan(black_box(input)));}
            let repetitions = (65_536 / n).min(2048);
            let begin = Instant::now();
            for _ in 0..repetitions {
                for input in &replays {
                    black_box(plan(black_box(input)));
                }
            }
            let ns = begin.elapsed().as_nanos() as f64 / (repetitions * replays.len()) as f64;
            println!("{arm},{rep},{kind},{n},{},{out_count},{digest:016x},{ns:.2}", replays.len());
        }
    }
}

