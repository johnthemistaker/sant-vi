// Two-level slot index. Owned by the same mutex as the reference set.
// No generation or resource data is cached. A slot can change repeatedly.
#[derive(Default)]
pub struct SlotBits {
    words: Box<[u64]>,
    groups: Box<[u64]>,
    len: usize,
    limit: u32,
}

impl SlotBits {
    pub fn new(limit: u32) -> Self {
        let n = (limit as usize).div_ceil(64);
        Self { words: vec![0; n].into_boxed_slice(), groups: vec![0; n.div_ceil(64)].into_boxed_slice(), len: 0, limit }
    }
    pub fn len(&self) -> usize { self.len }
    pub fn contains(&self, i: u32) -> bool {
        i < self.limit && self.words[i as usize / 64] & (1u64 << (i % 64)) != 0
    }
    pub fn put(&mut self, i: u32, value: bool) -> bool {
        assert!(i < self.limit);
        let w = i as usize / 64;
        let mask = 1u64 << (i % 64);
        let word = &mut self.words[w];
        let was = *word & mask != 0;
        if was != value {
            if value {
                if *word == 0 { self.groups[w / 64] |= 1u64 << (w % 64); }
                *word |= mask;
                self.len += 1;
            } else {
                *word &= !mask;
                if *word == 0 { self.groups[w / 64] &= !(1u64 << (w % 64)); }
                self.len -= 1;
            }
        }
        was
    }
    pub fn snapshot(&self) -> Vec<u32> {
        let mut out = Vec::with_capacity(self.len);
        if self.len != 0 {
            for (k, &g) in self.groups.iter().enumerate() {
                let mut active = g;
                while active != 0 {
                    let w = k * 64 + active.trailing_zeros() as usize;
                    active &= active - 1;
                    let mut word = self.words[w];
                    while word != 0 {
                        out.push(w as u32 * 64 + word.trailing_zeros());
                        word &= word - 1;
                    }
                }
            }
        }
        out
    }
    pub fn take(&mut self) -> Vec<u32> {
        let out = self.snapshot();
        if self.len != 0 {
            for i in &out { self.words[*i as usize / 64] = 0; }
            self.groups.fill(0);
            self.len = 0;
        }
        out
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;
    #[test]
    fn s01_membership_and_drains() {
        for count in [0,1,63,64,65,127,128,4095,4096,4097,606782,1245184] {
            let mut index=SlotBits::new(count);
            assert!(!index.contains(count));
            assert!(index.take().is_empty());
            if count==0 {continue}
            let mut set=BTreeSet::new();
            let mut seed=991u32;
            for j in 0..32768{
                seed=seed.wrapping_mul(1664525).wrapping_add(1013904223);
                let i=match j%7 {0=>count-1,1=>0,2=>64%count,_=>seed%count};
                let v=seed>>28>=5;
                assert_eq!(index.put(i,v),if v{!set.insert(i)}else{set.remove(&i)});
                assert_eq!(index.contains(i),set.contains(&i));
                assert_eq!(index.len(),set.len());
                if j%701==0 {assert!(index.snapshot().into_iter().eq(set.iter().copied()));}
                if j%4001==0 {assert!(index.take().into_iter().eq(set.iter().copied()));set.clear();assert!(index.take().is_empty());}
            }
        }
    }
}
