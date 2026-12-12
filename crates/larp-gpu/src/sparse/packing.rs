//! Minimize the physical chunks touched by new geometry pieces.
use super::*;

type Cost = (u32, u32, u32, bool);

impl Sparse {
    pub(crate) fn packed_fit(
        &self,
        free: &BTreeMap<u32, u32>,
        n: u32,
        unit: u64,
        most: usize,
    ) -> Option<(Cost, u32, u32)> {
        let r = registry();
        let entry = r.buffers.get(&self.id)?;
        if entry.dead || entry.class != Class::Geometry || self.width.div_ceil(self.chunk) > 256 {
            return None;
        }
        let mut backing = Backing::default();
        for (&c, chunk) in &entry.chunks {
            backing.set(c, chunk.users != 0);
        }
        best_fit(free, n, (self.chunk / unit) as u32, most, &backing)
    }
}

/// A pieces buffer is at most 256 chunks at the supported 1 MiB quantum.
#[derive(Default)]
struct Backing {
    held: [u64; 4],
    live: [u64; 4],
}

impl Backing {
    fn set(&mut self, chunk: u32, live: bool) {
        let word = (chunk / 64) as usize;
        let bit = 1 << (chunk % 64);
        if let Some(target) = self.held.get_mut(word) {
            *target |= bit;
            if live {
                self.live[word] |= bit;
            }
        }
    }

    fn cost(&self, at: u32, n: u32, units: u32, splits: bool) -> Cost {
        let (first, last) = (at / units, (at + n - 1) / units);
        let touched = last - first + 1;
        let (mut held, mut live) = (0, 0);
        for word in first / 64..=last / 64 {
            let start = (first.saturating_sub(word * 64)).min(63);
            let end = (last - word * 64).min(63);
            let mask = (u64::MAX << start) & (u64::MAX >> (63 - end));
            held += (self.held[word as usize] & mask).count_ones();
            live += (self.live[word as usize] & mask).count_ones();
        }
        (
            touched - held,
            held - live,
            touched - n.div_ceil(units),
            splits,
        )
    }
}

fn best_fit(
    free: &BTreeMap<u32, u32>,
    n: u32,
    chunk: u32,
    mut remaining: usize,
    backing: &Backing,
) -> Option<(Cost, u32, u32)> {
    let mut best = None;
    for (&start, &len) in free.iter().take(remaining) {
        if len < n {
            continue;
        }
        let end = start + len - n;
        // As a span slides right, its set of chunks changes only as its
        // start or its inclusive end crosses a chunk boundary. Both edges
        // of the free run are considered before the interior.
        let boundary = |at: u32| at.next_multiple_of(chunk);
        let starts = (boundary(start)..end).step_by(chunk as usize);
        let ends = (boundary(start + n - 1)..end + n - 1)
            .step_by(chunk as usize)
            .map(|at| at + 1 - n);
        for at in [start, end].into_iter().chain(starts).chain(ends) {
            if remaining == 0 {
                return best;
            }
            remaining -= 1;
            let cost = backing.cost(at, n, chunk, start < at && at < end);
            let candidate = (cost, start, at);
            if cost == (0, 0, 0, false) {
                return Some(candidate);
            }
            if best.is_none_or(|old| candidate < old) {
                best = Some(candidate);
            }
        }
    }
    best
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn packs_inside_live_chunks_and_avoids_reactivating_idle_chunks() {
        let mut backing = Backing::default();
        backing.set(1, false);
        backing.set(2, true);
        backing.set(3, true);
        let free = BTreeMap::from([(2, 43)]);
        assert_eq!(
            best_fit(&free, 13, 16, 128, &backing),
            Some(((0, 0, 0, false), 2, 32))
        );
        let free = BTreeMap::from([(2, 53)]);
        assert_eq!(
            best_fit(&free, 13, 16, 128, &backing),
            Some(((0, 0, 0, true), 2, 32))
        );
    }

    #[test]
    fn does_not_count_a_chunk_twice_across_bitmap_words() {
        let mut backing = Backing::default();
        backing.set(63, true);
        backing.set(64, false);
        assert_eq!(backing.cost(63 * 16 + 8, 24, 16, false), (0, 1, 0, false));
        assert_eq!(backing.cost(63 * 16 + 8, 25, 16, false), (1, 1, 1, false));
    }
}
