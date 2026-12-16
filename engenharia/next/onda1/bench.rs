fn changed_runs_scalar(now: &[u8], was: &[u8]) -> Vec<(usize, usize)> {
    let n = now.len().min(was.len());
    let mut runs = Vec::new();
    let mut i = 0;
    while i < n {
        // Equal bytes, eight at a time while they last.
        while i + 8 <= n && now[i..i + 8] == was[i..i + 8] {
            i += 8;
        }
        while i < n && now[i] == was[i] {
            i += 1;
        }
        if i >= n {
            break;
        }
        let first = i;
        while i < n && now[i] != was[i] {
            i += 1;
        }
        runs.push((first, i - first));
    }
    runs
}

#[cfg(target_arch = "x86_64")]
#[target_feature(enable = "avx2")]
unsafe fn changed_runs_avx2(now: &[u8], was: &[u8]) -> Vec<(usize, usize)> {
    use std::arch::x86_64::{_mm256_cmpeq_epi8, _mm256_loadu_si256, _mm256_movemask_epi8};
    let n = now.len().min(was.len());
    let mut runs = Vec::new();
    let mut first = 0;
    let mut carry = 0u32;
    let mut i = 0;
    while i + 32 <= n {
        // SAFETY: both unaligned loads lie in the common prefix.
        let different = unsafe {
            let a = _mm256_loadu_si256(now.as_ptr().add(i).cast());
            let b = _mm256_loadu_si256(was.as_ptr().add(i).cast());
            !(_mm256_movemask_epi8(_mm256_cmpeq_epi8(a, b)) as u32)
        };
        // Enumerate edges, including a run spanning two or more vectors.
        // Each block is loaded just once, even for interleaved records.
        let mut edges = different ^ ((different << 1) | carry);
        while edges != 0 {
            let bit = edges.trailing_zeros();
            let at = i + bit as usize;
            if different & (1u32 << bit) != 0 {
                first = at;
            } else {
                runs.push((first, at - first));
            }
            edges &= edges - 1;
        }
        carry = different >> 31;
        i += 32;
    }
    for j in i..n {
        let diff = u32::from(now[j] != was[j]);
        if diff != carry {
            if diff != 0 { first = j; } else { runs.push((first, j - first)); }
            carry = diff;
        }
    }
    if carry != 0 { runs.push((first, n - first)); }
    runs
}

fn changed_runs(now: &[u8], was: &[u8]) -> Vec<(usize, usize)> {
    #[cfg(target_arch = "x86_64")]
    {
        if now.len().min(was.len()) >= 32 && std::arch::is_x86_feature_detected!("avx2") {
            // SAFETY: runtime AVX2 feature check succeeded above.
            return unsafe { changed_runs_avx2(now, was) };
        }
    }
    changed_runs_scalar(now, was)
}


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
