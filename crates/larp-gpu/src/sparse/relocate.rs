//! Geometry only. LarpCity PR 5692 (15e0c6869), with a separate prepare
//! and commit so failure to open or close the helper cannot change a mapping.
//! Only the submission owner may remap. The registry retains *mapped*
//! chunks even when the last user disappears, until its next serialized send.
use super::*;
use std::sync::OnceLock;
const LIMIT: u64 = 16 << 20;
const SLACK: u64 = 48 << 20;

pub(crate) fn enabled() -> bool {
    static ON: OnceLock<bool> = OnceLock::new();
    *ON.get_or_init(|| {
        std::env::var_os("LARP_GEOMETRY_MOVE").is_some_and(|s| s == "1")
            && std::env::var_os("LARP_TILE_HEAPS").is_some_and(|s| s == "split")
    })
}

fn scratch(d: &ID3D12Device) -> Option<ID3D12Resource> {
    let desc = D3D12_RESOURCE_DESC {
        Dimension: D3D12_RESOURCE_DIMENSION_BUFFER,
        Width: LIMIT,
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
    let mut result = None;
    // SAFETY: a reserved buffer, initially without physical backing.
    unsafe { d.CreateReservedResource(&desc, D3D12_RESOURCE_STATE_COMMON, None, &mut result) }
        .ok()?;
    result
}

struct Reservation {
    id: u64,
    chunk: u32,
    target: crate::heaps::Tiles,
}
pub(crate) struct Plan {
    ops: Vec<Op>,
    holds: Vec<Reservation>,
    scratch: ID3D12Resource,
    bytes: u64,
}

fn candidates(over: bool) -> Option<Vec<usize>> {
    let all = crate::heaps::geometry_heaps();
    let free: u64 = all.iter().map(|v| v.1).sum();
    let size: u64 = all.iter().map(|v| v.2).sum();
    if free < SLACK || (!over && free * 4 < size) {
        return None;
    }
    let mut from: Vec<_> = all
        .iter()
        .filter(|&&(_, n, cap)| n < cap && n >= cap / 4)
        .collect();
    from.sort_by_key(|v| std::cmp::Reverse(v.1));
    (!from.is_empty()).then(|| from.iter().map(|v| v.0).collect())
}

pub(crate) fn plan(host: &crate::host::Host) -> Option<Plan> {
    // Avoid scanning the sparse registry on every command list.
    static TICK: AtomicU64 = AtomicU64::new(0);
    if !TICK.fetch_add(1, Ordering::Relaxed).is_multiple_of(8) {
        return None;
    }
    let over = crate::cardmem::figures().is_some_and(|m| m.used + m.reserve() / 2 >= m.target());
    let sources = candidates(over)?;
    static SCRATCH: OnceLock<Option<ID3D12Resource>> = OnceLock::new();
    let tmp = SCRATCH.get_or_init(|| scratch(&host.device)).as_ref()?;
    prepare(tmp, &sources)
}

fn prepare(tmp: &ID3D12Resource, sources: &[usize]) -> Option<Plan> {
    let mut plan = Plan {
        ops: Vec::new(),
        holds: Vec::new(),
        scratch: tmp.clone(),
        bytes: 0,
    };
    let r = registry();
    let mut refused = 0;
    // Limit lookup to the emptiest sources, binding the CPU cost even
    // when every hole is smaller than the current geometry chunk.
    'scan: for &source in sources.iter().take(4) {
        for (&id, e) in r
            .buffers
            .iter()
            .filter(|(_, e)| e.class == Class::Geometry && !e.dead)
        {
            let tiles = (e.chunk / TILE) as u32;
            for (&c, k) in &e.chunks {
                if plan.bytes + e.chunk > LIMIT {
                    break 'scan;
                }
                if !k.mapped || k.users == 0 || k.tiles.number() != source {
                    continue;
                }
                let Some(new) = crate::heaps::fuller_geometry(&k.tiles) else {
                    refused += 1;
                    if refused >= 16 {
                        break 'scan;
                    }
                    continue;
                };
                plan.ops.push(Op {
                    resource: e.resource.clone(),
                    tile: c * tiles,
                    tiles,
                    heap: Some((new.heap().clone(), (new.at() / TILE) as u32)),
                });
                plan.holds.push(Reservation {
                    id,
                    chunk: c,
                    target: new,
                });
                plan.bytes += e.chunk;
            }
        }
    }
    drop(r);
    (!plan.holds.is_empty()).then_some(plan)
}

impl Plan {
    pub(crate) fn record(&self, list: &ID3D12GraphicsCommandList) {
        let mut at = 0;
        for m in &self.ops {
            let len = u64::from(m.tiles) * TILE;
            // SAFETY: non-overlapping reserved buffers start in COMMON.
            // Buffers promote for copy and decay after ExecuteCommandLists.
            unsafe {
                list.CopyBufferRegion(
                    &self.scratch,
                    at,
                    &m.resource,
                    u64::from(m.tile) * TILE,
                    len,
                )
            };
            at += len;
        }
    }
    pub(crate) fn send(&self, q: &ID3D12CommandQueue, list: &ID3D12CommandList) {
        let mut scratch_maps = Vec::new();
        let mut dest = Vec::new();
        let mut off = 0;
        for m in &self.ops {
            scratch_maps.push(Op {
                resource: self.scratch.clone(),
                tile: off,
                tiles: m.tiles,
                heap: m.heap.clone(),
            });
            dest.push(Op {
                resource: m.resource.clone(),
                tile: m.tile,
                tiles: m.tiles,
                heap: m.heap.clone(),
            });
            off += m.tiles;
        }
        update(q, &mut scratch_maps);
        // SAFETY: the owner has closed the private list and put graphics
        // behind earlier COPY and compute users before entering this method.
        unsafe { q.ExecuteCommandLists(&[Some(list.clone())]) };
        update(
            q,
            &mut [Op {
                resource: self.scratch.clone(),
                tile: 0,
                tiles: off,
                heap: None,
            }],
        );
        update(q, &mut dest);
    }
    pub(crate) fn commit(self) -> Vec<crate::heaps::Tiles> {
        let mut old = Vec::with_capacity(self.holds.len());
        let mut r = registry();
        for row in self.holds {
            let e = r
                .buffers
                .get_mut(&row.id)
                .expect("mapped buffer retained until next send");
            let chunk = e
                .chunks
                .get_mut(&row.chunk)
                .expect("mapping removed outside submission lock");
            old.push(std::mem::replace(&mut chunk.tiles, row.target));
        }
        drop(r);
        old
    }
}

#[cfg(test)]
mod test;
