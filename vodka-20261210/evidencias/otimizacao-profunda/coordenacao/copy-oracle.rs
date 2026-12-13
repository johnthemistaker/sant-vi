// Run against each extracted runtime planner. Bytewise writes in source order
// are a simple independent reference, including overwrites by later uploads.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
struct CopySpan { copy: usize, from: u64, to: u64 }
include!(env!("VODKA_PLANNER_RS"));

type Upload = (usize, u64, u64);
fn verify(input: &[Upload], offset: u64) {
    let input: Vec<_> = input.iter().map(|&(d, at, n)| (d, at + offset, n)).collect();
    let mut expected = [[None; 5]; 2];
    let mut got = expected;
    for (i, &(dst, at, n)) in input.iter().enumerate() {
        for byte in at..at+n { expected[dst][(byte-offset) as usize] = Some((i, byte-at)); }
    }
    for s in copy_spans(input.iter().copied()) {
        let (dst, at, n) = input[s.copy];
        assert!(at <= s.from && s.from < s.to && s.to <= at+n);
        for byte in s.from..s.to {
            assert!(got[dst][(byte-offset) as usize].replace((s.copy,byte-at)).is_none());
        }
    }
    assert_eq!(got,expected,"{input:?}");
}

fn main() {
    let symbols: Vec<_> = (0..2).flat_map(|d| (0..3).flat_map(move |a| (0..=2).map(move |n| (d,a,n)))).collect();
    let mut count = 0u64;
    for len in 0..=4 {
        for mut code in 0..symbols.len().pow(len) {
            let mut input = Vec::new();
            for _ in 0..len {
                input.push(symbols[code % symbols.len()]);
                code /= symbols.len();
            }
            for base in [0, (1u64<<32) + 7, u64::MAX - 6] {
                verify(&input, base);
                count += 1;
            }
        }
    }
    println!("{count} differential cases passed");
}
