//! Bypass the copy-span planner when uploads are already disjoint.

use super::{CopySpan, copy_spans};

pub(super) struct Upload {
    pub(super) to: usize,
    pub(super) from: usize,
    pub(super) at: u64,
    pub(super) offset: u64,
    pub(super) len: u64,
    pub(super) class: usize,
}

pub(super) enum Plan {
    Direct(usize),
    Spans(Vec<CopySpan>),
}

/// The common case is grouped by destination, with increasing offsets.
fn linear(n: usize, upload: &impl Fn(usize) -> Upload) -> bool {
    let mut previous = None;
    for index in 0..n {
        let c = upload(index);
        let Some(end) = c.at.checked_add(c.len) else { return false };
        if c.len == 0 || previous.is_some_and(|(to, end)| c.to < to || (c.to == to && c.at < end)) {
            return false;
        }
        previous = Some((c.to, end));
    }
    true
}

/// Also accept interleaved uploads when each destination is ordered on its
/// own. Keep the number of comparisons per upload bounded.
fn interleaved(n: usize, upload: &impl Fn(usize) -> Upload) -> bool {
    let mut ends = [(0usize, 0u64); 8];
    let mut used = 0;
    for index in 0..n {
        let c = upload(index);
        let Some(end) = c.at.checked_add(c.len) else { return false };
        if c.len == 0 {
            return false;
        }
        if let Some((_, last)) = ends[..used].iter_mut().find(|(to, _)| *to == c.to) {
            if c.at < *last {
                return false;
            }
            *last = end;
        } else {
            if used == ends.len() {
                return false;
            }
            ends[used] = (c.to, end);
            used += 1;
        }
    }
    true
}

pub(super) fn prepare(n: usize, upload: impl Fn(usize) -> Upload) -> Plan {
    if linear(n, &upload) || (n >= 16 && interleaved(n, &upload)) {
        Plan::Direct(n)
    } else {
        Plan::Spans(copy_spans((0..n).map(|i| {
            let c = upload(i);
            (c.to, c.at, c.len)
        })))
    }
}

impl Plan {
    pub(super) fn is_empty(&self) -> bool {
        match self {
            Self::Direct(n) => *n == 0,
            Self::Spans(spans) => spans.is_empty(),
        }
    }

    /// Emit (upload index, destination offset, source offset, length).
    pub(super) fn emit(
        &self,
        upload: impl Fn(usize) -> Upload,
        copy: impl FnMut(usize, u64, u64, u64),
    ) {
        match self {
            Self::Direct(n) => emit(
                (0..*n).map(|i| (i, upload(i))),
                copy,
            ),
            Self::Spans(spans) => emit(
                spans.iter().map(|span| {
                    let mut c = upload(span.copy);
                    c.offset += span.from - c.at;
                    c.at = span.from;
                    c.len = span.to - span.from;
                    (span.copy, c)
                }),
                copy,
            ),
        }
    }
}

fn emit(
    mut uploads: impl Iterator<Item = (usize, Upload)>,
    mut copy: impl FnMut(usize, u64, u64, u64),
) {
    let Some((mut first, mut current)) = uploads.next() else { return };
    for (index, next) in uploads {
        if (current.to, current.from, current.class) == (next.to, next.from, next.class)
            && current.at.checked_add(current.len) == Some(next.at)
            && current.offset.checked_add(current.len) == Some(next.offset)
            && let Some(length) = current.len.checked_add(next.len)
        {
            current.len = length;
        } else {
            copy(first, current.at, current.offset, current.len);
            first = index;
            current = next;
        }
    }
    copy(first, current.at, current.offset, current.len);
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn direct_uploads_fold_only_matching_adjacent_ranges() {
        let info = |index| Upload {
            to: 0,
            from: 1,
            at: (index * 4) as u64,
            offset: (index * 4) as u64,
            len: 4,
            class: usize::from(index == 2),
        };
        let plan = prepare(3, info);
        assert!(matches!(plan, Plan::Direct(3)));
        let mut sent = Vec::new();
        plan.emit(info, |index, at, offset, len| sent.push((index, at, offset, len)));
        assert_eq!(sent, [(0, 0, 0, 8), (2, 8, 8, 4)]);
    }

    #[test]
    fn interleaved_uploads_need_disjoint_preordered_destinations() {
        let info = |index: usize| Upload {
            to: index % 2,
            from: 2,
            at: (index / 2 * 4) as u64,
            offset: (index * 4) as u64,
            len: 4,
            class: 0,
        };
        assert!(matches!(prepare(16, info), Plan::Direct(16)));
        let overlapping = |index| {
            let mut c = info(index);
            if index == 14 {
                c.at -= 2;
            }
            c
        };
        let plan = prepare(16, overlapping);
        assert!(matches!(plan, Plan::Spans(_)));
        let mut sent = Vec::new();
        plan.emit(overlapping, |index, at, offset, len| {
            if index == 12 || index == 14 {
                sent.push((index, at, offset, len));
            }
        });
        assert_eq!(sent, [(12, 24, 48, 2), (14, 26, 56, 4)]);
    }
}

pub(super) fn skip_disjoint() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S3_COPY_ORDER").is_some_and(|v| v == "1"))
}

#[cfg(test)]
mod s3_copy_tests {
    use super::*;
    #[test]
    fn s3_many_buffers_match_serial_uploads(){
        for seed in 0..120usize {
            let n=if seed<6 {31+seed/2} else {35+seed*3};
            let mut expect=vec![None;32*2048];
            let mut got=expect.clone();
            let rows:Vec<_>=(0..n).map(|i|{
                let buffer=(i*13+seed)%32;
                let at=if seed%2==0{(i/32)*32}else{(i*17+seed)%48};
                let len=if seed%11==0{0}else{1+(i*11)%31};
                for j in 0..len{expect[buffer*2048+at+j]=Some((i,j));}
                (buffer,at as u64,len as u64)
            }).collect();
            for s in super::copy_spans(rows.iter().copied()){
                let (buf,start,_)=rows[s.copy];
                for j in s.from..s.to {
                    assert!(got[buf*2048+j as usize].replace((s.copy,(j-start)as usize)).is_none());
                }
            }
            assert_eq!(got,expect);
        }
    }
    #[test]
    #[ignore="CPU, recorded size trace only"]
    fn s3_copy_trace(){
        let fixture=std::fs::read_to_string(std::env::var_os("SANT_S3_COPY_SIZES").unwrap()).unwrap();
        let counts:Vec<usize>=fixture.lines().map(|s|s.parse().unwrap()).collect();
        assert!(counts.len()>3000 && counts.iter().all(|&n|n<=5000));
        for pattern in 0..3 {
            let mut digest=blake3::Hasher::new();
            let mut elapsed=0u128;
            let mut per_batch=Vec::new();
            for &n in &counts {
                let lookup=|i:usize|Upload{
                    to:if pattern==0 {0}else{i%16},
                    from:i%5,
                    at:match pattern{0=>(i*32)as u64,1=>((n-i)*32)as u64,_=>((i*13)%347)as u64},
                    offset:i as u64*32,len:24,class:0};
                let t=std::time::Instant::now();
                let plan=prepare(n,lookup);
                let mut sum=0u64;
                plan.emit(lookup,|idx,d,s,l|sum=sum.rotate_left(9)^(idx as u64)^d.rotate_left(7)^s.rotate_left(17)^l);
                let ns=t.elapsed().as_nanos();
                elapsed+=ns;per_batch.push(ns);
                digest.update(&sum.to_le_bytes());
            }
            per_batch.sort_unstable();
            println!("COPY_REPLAY {} {pattern} {} {elapsed} {} {} {}",skip_disjoint(),counts.len(),per_batch[counts.len()*99/100],per_batch.last().unwrap(),digest.finalize());
        }
    }
}

pub(super) fn islands() -> bool {
    static ON: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *ON.get_or_init(|| std::env::var_os("LARP_S31_COPY_ISLANDS").is_some_and(|s| s == "1"))
}

#[cfg(test)]
#[test]
fn s31_mixed_copy_order() {
    // Verify original source index per byte, ascending destination and
    // non-overlap independently of the planner (zero lengths included).
    for seed in 0usize..1024 {
        let n = 31 + seed % 197;
        let mut expected = [[None; 512]; 4];
        let mut places = Vec::new();
        for i in 0..n {
            let b = (i * 7 + seed) % 4;
            let a = match seed % 4 {
                0 => i % 7,
                1 => i * 2,
                2 => (i * 67 + seed) % 440,
                _ => {
                    if i % 5 == 0 {
                        17
                    } else {
                        2 * i
                    }
                }
            };
            let len = (seed + i * 37) % 48;
            places.push((b, a as u64, len as u64));
            expected[b][a..a + len].fill(Some(i));
        }
        for enabled in [false, true] {
            let mut got = [[None; 512]; 4];
            let mut last = (0, 0);
            for v in super::copy_spans_with(places.iter().copied(), enabled) {
                let b = places[v.copy].0;
                assert!((b, v.from) >= last && v.from < v.to);
                got[b][v.from as usize..v.to as usize].fill(Some(v.copy));
                last = (b, v.to);
            }
            assert_eq!(got, expected);
        }
    }
}
#[cfg(test)]
#[test]
#[ignore = "Replay only, address distributions are synthetic"]
fn s31_copy_bench() {
    let counts: Vec<usize> =
        std::fs::read_to_string(std::env::var_os("SANT_S3_COPY_SIZES").unwrap())
            .unwrap()
            .lines()
            .map(|s| s.parse().unwrap())
            .filter(|&n| n >= 32)
            .collect();
    for pattern in 0..4 {
        for rep in 0..6 {
            for on in [rep % 2 == 0, rep % 2 != 0] {
                let mut h = blake3::Hasher::new();
                let mut elapsed = 0;
                for &n in &counts {
                    let span = |i: usize| {
                        let j = n - i;
                        let a = match pattern {
                            0 => j * 32,
                            1 => {
                                if j % 13 == 1 {
                                    j * 32 - 16
                                } else {
                                    j * 32
                                }
                            }
                            2 => j * 4,
                            _ => (j * 13) % 347,
                        };
                        (if pattern == 3 { j % 16 } else { 0 }, a as u64, 24)
                    };
                    let t = std::time::Instant::now();
                    let v = super::copy_spans_with((0..n).map(span), on);
                    elapsed += t.elapsed().as_nanos();
                    for x in v {
                        h.update(&x.copy.to_le_bytes());
                        h.update(&x.from.to_le_bytes());
                        h.update(&x.to.to_le_bytes());
                    }
                }
                println!("S31_COPIES {pattern} {rep} {on} {elapsed} {}", h.finalize());
            }
        }
    }
}
