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

    #[test]
    #[ignore = "standalone D3D12 A/B for geometry placement under DEFAULT pressure"]
    fn d3d_packed_working_set() {
        use crate::heaps::{self, Kind};
        use crate::hostmem::Pool;
        use crate::rt::gpu_test::{Device, resource};
        use std::time::Instant;

        const CHUNK: u64 = 1 << 20;
        const GROUPS: u32 = 16;
        let bytes = CHUNK * 4 * u64::from(GROUPS);
        let cases = if std::env::var_os("SANT_MEM_BA").is_some() {
            [true, false]
        } else {
            [false, true]
        };
        for packed in cases {
            let mut dev = Device::new();
            let desc = D3D12_RESOURCE_DESC {
                Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
                Width: bytes,
                Height: 1,
                DepthOrArraySize: 1,
                MipLevels: 1,
                SampleDesc: DXGI_SAMPLE_DESC {
                    Count: 1,
                    Quality: 0,
                },
                Layout: D3D12_TEXTURE_LAYOUT_ROW_MAJOR,
                ..Default::default()
            };
            let mut buffer = None;
            unsafe {
                dev.d
                    .CreateReservedResource(&desc, D3D12_RESOURCE_STATE_COMMON, None, &mut buffer)
                    .unwrap();
            }
            let buffer: ID3D12Resource = buffer.unwrap();
            let va = unsafe { buffer.GetGPUVirtualAddress() };
            let upload = resource(
                &dev.d,
                bytes,
                D3D12_HEAP_TYPE_UPLOAD,
                D3D12_RESOURCE_STATE_GENERIC_READ,
            );
            let readback = resource(
                &dev.d,
                bytes,
                D3D12_HEAP_TYPE_READBACK,
                D3D12_RESOURCE_STATE_COPY_DEST,
            );
            let pattern = |i: u64| {
                (i as u32)
                    .wrapping_mul(0x381a5693)
                    .rotate_left((i % 31) as u32)
            };
            let mut mapped = std::ptr::null_mut();
            unsafe {
                upload.Map(0, None, Some(&mut mapped)).unwrap();
                for index in 0..bytes / 4 {
                    mapped
                        .cast::<u32>()
                        .add(index as usize)
                        .write(pattern(index));
                }
                upload.Unmap(0, None);
            }
            let mut chunks = BTreeSet::new();
            let begin = Instant::now();
            for group in 0..GROUPS {
                let base = group * 64;
                let free = BTreeMap::from([(base + 13, 5), (base + 37, 9)]);
                let owner = group * 4 + 2;
                let mut held = Backing::default();
                held.set(owner, true);
                let at = if packed {
                    best_fit(&free, 4, 16, 128, &held).unwrap().2
                } else {
                    base + 13
                };
                chunks.insert(owner);
                chunks.extend(at / 16..=(at + 3) / 16);
            }
            assert_eq!(
                chunks.len(),
                if packed { GROUPS } else { GROUPS * 3 } as usize
            );
            let mut physical = Vec::new();
            for &chunk in &chunks {
                let tiles = heaps::tiles(&dev.d, Kind::Card, Pool::Geometry, CHUNK).unwrap();
                heaps::replay::tile_map(&dev, &buffer, chunk * (CHUNK / TILE) as u32, &tiles, true);
                physical.push(tiles);
            }
            let placement_us = begin.elapsed().as_micros();
            for cycle in 0..4 {
                let tick = Instant::now();
                let transient: Vec<_> = (0..4)
                    .map(|_| {
                        heaps::buffer(
                            &dev.d,
                            Kind::Card,
                            Pool::Bind,
                            32 << 20,
                            D3D12_RESOURCE_STATE_COPY_DEST,
                            D3D12_RESOURCE_FLAG_NONE,
                        )
                        .unwrap()
                    })
                    .collect();
                let allocation_us = tick.elapsed().as_micros();
                unsafe {
                    for &chunk in &chunks {
                        let at = u64::from(chunk) * CHUNK;
                        dev.list.CopyBufferRegion(&buffer, at, &upload, at, CHUNK);
                    }
                    for resource in &transient {
                        dev.list.CopyBufferRegion(resource, 0, &upload, 0, CHUNK);
                    }
                }
                dev.run(0);
                unsafe {
                    for &chunk in &chunks {
                        let at = u64::from(chunk) * CHUNK;
                        dev.list.CopyBufferRegion(&readback, at, &buffer, at, CHUNK);
                    }
                }
                dev.run(0);
                let elapsed = tick.elapsed().as_micros();
                let [local, shared] = dev.mem();
                let (reserved, free, _) = heaps::card_pieces();
                println!(
                    "GEOM_PACK packed={packed} cycle={cycle} placement_us={placement_us} allocation_us={allocation_us} total_us={elapsed} local={local} shared={shared} reserved={reserved} occupied={} geometry={} va_same=true",
                    reserved - free,
                    chunks.len() as u64 * CHUNK
                );
                unsafe {
                    readback.Map(0, None, Some(&mut mapped)).unwrap();
                    for &chunk in &chunks {
                        let first = u64::from(chunk) * CHUNK / 4;
                        let words = std::slice::from_raw_parts(
                            mapped.cast::<u32>().add(first as usize),
                            (CHUNK / 4) as usize,
                        );
                        assert!(
                            words
                                .iter()
                                .enumerate()
                                .all(|(i, &v)| v == pattern(first + i as u64))
                        );
                    }
                    readback.Unmap(0, Some(&D3D12_RANGE::default()));
                    assert_eq!(va, buffer.GetGPUVirtualAddress());
                }
            }
            for (&chunk, tiles) in chunks.iter().zip(&physical) {
                heaps::replay::tile_map(&dev, &buffer, chunk * (CHUNK / TILE) as u32, tiles, false);
            }
            dev.run(0);
            drop(physical);
            heaps::clear_replay_spare();
        }
    }
}
