//! Placed-texture compaction. Selection is advisory and the shim rechecks its placement.

use super::{ALLOCATOR, Allocator};
use std::ffi::c_void;
use std::sync::OnceLock;
use windows::Win32::Graphics::Direct3D12::*;
use windows::core::{HRESULT, Interface};

const SPARSE_HEAPS: usize = 64;

unsafe extern "C" {
    fn larp_d3d12ma_heap_id(heaps: *mut c_void, texture: *mut c_void) -> u64;
    fn larp_d3d12ma_sparse(
        heaps: *mut c_void,
        ids: *mut u64,
        total: *mut u64,
        free: *mut u64,
    ) -> u64;
    fn larp_d3d12ma_relocate(
        heaps: *mut c_void,
        device: *mut c_void,
        old: *mut c_void,
        expected_id: u64,
        limit: u64,
        texture: *mut *mut c_void,
        bytes: *mut u64,
    ) -> HRESULT;
}

pub(crate) fn mode() -> i32 {
    static MODE: OnceLock<i32> = OnceLock::new();
    *MODE.get_or_init(|| match std::env::var("LARP_TEX_COMPACT").as_deref() {
        Ok("1") => 1,
        Ok("adaptive") => 2,
        _ => 0,
    })
}

pub(crate) fn enabled() -> bool {
    mode() != 0
}

const BLOCK_CANDIDATES: usize = 32;
pub(crate) const MOVE_BYTES: u64 = 8 << 20;
pub(crate) const MOVE_TEXTURES: u64 = 12;

#[repr(C)]
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct EvacuationBlock {
    pub id: u64,
    pub used: u64,
    pub capacity: u64,
    pub allocations: u64,
}

unsafe extern "C" {
    fn sant_evacuation_blocks(
        heaps: *mut c_void,
        rows: *mut EvacuationBlock,
        cap: u64,
        max_bytes: u64,
        max_allocations: u64,
        growth: *mut u64,
        after: u64,
    ) -> u64;
    fn sant_evacuation_used(
        heaps: *mut c_void,
        texture: *mut c_void,
        id: u64,
        allocations: u64,
    ) -> u64;
}

pub(crate) fn evacuation_blocks() -> Option<(impl AsRef<[EvacuationBlock]>, u64)> {
    static AFTER: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    use std::sync::atomic::Ordering::Relaxed;
    let (mut page,growth)=ALLOCATOR.get()?.as_ref()?.evacuation_page(AFTER.load(Relaxed));
    if let Some(last)=page.last(){AFTER.store(last.id,Relaxed);}
    page.sort_unstable_by_key(|b| (b.used * 1024 / b.capacity.max(1),b.allocations,b.id));
    Some((page,growth))
}

pub(crate) fn evacuation_unchanged(resource: &ID3D12Resource, block: EvacuationBlock) -> bool {
    ALLOCATOR.get().and_then(Option::as_ref)
        .is_some_and(|allocator| allocator.evacuation_unchanged(resource, block))
}

impl Allocator {
    pub(super) fn evacuation_page(&self, after:u64) -> (smallvec::SmallVec<[EvacuationBlock; BLOCK_CANDIDATES]>, u64) {
        let mut rows = [EvacuationBlock::default(); BLOCK_CANDIDATES];
        let mut growth = 0;
        // SAFETY: the live allocator writes at most the specified number of rows.
        let len = unsafe {
            sant_evacuation_blocks(
                self.raw, rows.as_mut_ptr(), rows.len().min(8) as u64, MOVE_BYTES, MOVE_TEXTURES, &mut growth, after,
            )
        };
        (rows.into_iter().take(len as usize).collect::<smallvec::SmallVec<[_; BLOCK_CANDIDATES]>>(), growth)
    }

    pub(super) fn evacuation_unchanged(&self, resource: &ID3D12Resource, block: EvacuationBlock) -> bool {
        // SAFETY: both allocator and resource are live.
        unsafe { sant_evacuation_used(self.raw, resource.as_raw(), block.id, block.allocations) == block.used }
    }
}

pub(crate) fn candidates() -> Option<impl AsRef<[u64]>> {
    let figures = crate::cardmem::figures()?;
    let target = figures.target();
    if figures.used <= target.saturating_sub(256 << 20) {
        return None;
    }
    let allocator = ALLOCATOR.get()?.as_ref()?;
    let scan = allocator.sparse_textures();
    let over = figures.used > target;
    (scan.len != 0
        && scan.free >= 3 * allocator.block
        && (over || scan.free >= scan.total.div_ceil(4)))
    .then_some(scan)
}

pub(crate) fn heap_id(texture: &ID3D12Resource) -> Option<u64> {
    let allocator = ALLOCATOR.get()?.as_ref()?;
    allocator.texture_heap_id(texture)
}

pub(crate) fn relocate(
    device: &ID3D12Device,
    old: &ID3D12Resource,
    expected_id: u64,
    limit: u64,
) -> Option<(ID3D12Resource, u64)> {
    ALLOCATOR
        .get()?
        .as_ref()?
        .relocate_texture(device, old, expected_id, limit)
}

pub(super) struct SparseTextures {
    ids: [u64; SPARSE_HEAPS],
    len: usize,
    total: u64,
    free: u64,
}

impl AsRef<[u64]> for SparseTextures {
    fn as_ref(&self) -> &[u64] {
        &self.ids[..self.len]
    }
}

impl Allocator {
    pub(super) fn sparse_textures(&self) -> SparseTextures {
        let mut scan = SparseTextures {
            ids: [0; SPARSE_HEAPS],
            len: 0,
            total: 0,
            free: 0,
        };
        // SAFETY: the shim writes at most SPARSE_HEAPS entries, and both totals.
        scan.len = unsafe {
            larp_d3d12ma_sparse(
                self.raw,
                scan.ids.as_mut_ptr(),
                &mut scan.total,
                &mut scan.free,
            )
        } as usize;
        scan
    }

    pub(super) fn texture_heap_id(&self, texture: &ID3D12Resource) -> Option<u64> {
        // SAFETY: both objects are live for this call.
        let id = unsafe { larp_d3d12ma_heap_id(self.raw, texture.as_raw()) };
        (id != 0).then_some(id)
    }

    pub(super) fn relocate_texture(
        &self,
        device: &ID3D12Device,
        old: &ID3D12Resource,
        expected_id: u64,
        limit: u64,
    ) -> Option<(ID3D12Resource, u64)> {
        let mut texture = std::ptr::null_mut();
        let mut bytes = 0;
        // SAFETY: the allocator and source are live on device. The new piece
        // is independent of the source and the out pointers belong to us.
        unsafe {
            larp_d3d12ma_relocate(
                self.raw,
                device.as_raw(),
                old.as_raw(),
                expected_id,
                limit,
                &mut texture,
                &mut bytes,
            )
            .ok()
            .ok()?;
            (!texture.is_null()).then(|| (ID3D12Resource::from_raw(texture), bytes))
        }
    }
}

/// Validate the actual resource and the description used for mip footprints.
/// A driver that cannot report the plane count leaves the texture in place.
pub(crate) fn copyable(
    device: &ID3D12Device,
    old: &ID3D12Resource,
    described: &D3D12_RESOURCE_DESC,
) -> bool {
    // SAFETY: a plain query on a live resource.
    let actual = unsafe { old.GetDesc() };
    if !matches!(
        actual.Dimension,
        D3D12_RESOURCE_DIMENSION_TEXTURE1D
            | D3D12_RESOURCE_DIMENSION_TEXTURE2D
            | D3D12_RESOURCE_DIMENSION_TEXTURE3D
    ) || actual.Dimension != described.Dimension
        || actual.Width != described.Width
        || actual.Height != described.Height
        || actual.DepthOrArraySize != described.DepthOrArraySize
        || actual.MipLevels == 0
        || actual.MipLevels != described.MipLevels
        || actual.Format != described.Format
        || actual.SampleDesc.Count != 1
        || described.SampleDesc.Count != 1
        || actual.Layout != D3D12_TEXTURE_LAYOUT_UNKNOWN
        || actual.Flags != D3D12_RESOURCE_FLAG_NONE
    {
        return false;
    }
    let mut info = D3D12_FEATURE_DATA_FORMAT_INFO {
        Format: actual.Format,
        PlaneCount: 0,
    };
    // SAFETY: the feature's destination has the documented type and size.
    unsafe {
        device
            .CheckFeatureSupport(
                D3D12_FEATURE_FORMAT_INFO,
                (&raw mut info).cast(),
                size_of_val(&info) as u32,
            )
            .is_ok()
            && info.PlaneCount == 1
    }
}

pub(super) fn aliasing_barrier(texture: &ID3D12Resource) -> D3D12_RESOURCE_BARRIER {
    D3D12_RESOURCE_BARRIER {
        Type: D3D12_RESOURCE_BARRIER_TYPE_ALIASING,
        Flags: D3D12_RESOURCE_BARRIER_FLAG_NONE,
        Anonymous: D3D12_RESOURCE_BARRIER_0 {
            Aliasing: std::mem::ManuallyDrop::new(D3D12_RESOURCE_ALIASING_BARRIER {
                pResourceBefore: std::mem::ManuallyDrop::new(None),
                // SAFETY: borrowed for recording, like the transition barriers.
                pResourceAfter: unsafe { std::mem::transmute_copy(texture) },
            }),
        },
    }
}

/// Record an exact whole-resource copy, including every array slice and mip.
/// The caller orders all earlier readers and holds both resources until its fence.
pub(crate) unsafe fn record_copy(
    list: &ID3D12GraphicsCommandList,
    from: &ID3D12Resource,
    into: &ID3D12Resource,
    rest: D3D12_RESOURCE_STATES,
) {
    let transition = crate::host::transition;
    unsafe {
        list.ResourceBarrier(&[
            aliasing_barrier(into),
            transition(from, rest, D3D12_RESOURCE_STATE_COPY_SOURCE),
        ]);
        list.CopyResource(into, from);
        list.ResourceBarrier(&[
            transition(from, D3D12_RESOURCE_STATE_COPY_SOURCE, rest),
            transition(into, D3D12_RESOURCE_STATE_COPY_DEST, rest),
        ]);
    }
}
