from pathlib import Path
exec((Path(__file__).parent/'ports.py').read_text('utf8').split("read('bvh.rs')")[0])
read("shadow.rs")
start=s.index("unsafe fn changed_runs_avx2(")
finish=s.index("\nfn changed_runs(now:",start)
old=s[start:finish]
replace(old,'''unsafe fn changed_runs_avx2(now: &[u8], was: &[u8]) -> Vec<(usize, usize)> {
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
''')
save()
read('bvh.rs')
replace('The end is taken from the block records (at most 4096 read); 0 if the','The end is taken from all block records (17-bit count); 0 if the')
save()
read('barriers.rs')
comment=section(s,'/// One '+chr(96)+'Barrier'+chr(96)+' call of the global barriers','// Adapted from Whiskey v0.1.1.')
replace(comment,'')
replace('/// Only compact the ranges of identical finalized tuples.',comment+'/// Only compact the ranges of identical finalized tuples.')
save()