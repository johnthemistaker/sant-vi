// The layer's use of D3D12 Memory Allocator (D3D12MemAlloc.h, D3D12MemAlloc.cpp: AMD's, v3.3.0, as
// released; LICENSE.txt, NOTICES.txt), as C functions for `larp_gpu::texheap`.
//
// A texture is placed in a piece of a heap in one of the allocator's pools. Render and depth
// targets have a separate pool for the lowest resource heap tier. The non-target pools are
// separated by size and alignment.
// The pools have a fixed heap size. That is what keeps the allocator's own budget rule out: in its
// default pools, and in a pool that sizes its heaps itself, an allocation made while the process is
// over the system's budget gets a heap of its own before the heaps there are looked at
// (`CalcAllocationParams`, `AllocateMemory`), so their free space is never taken again and every
// texture is a heap. A pool with a fixed heap size has no such path. Whether a pool may make a heap
// is the caller's word (`grow`).
//
// A small texture is placed on 4 KiB where the host allows it (`on_4k`): at the default alignment
// every texture takes a multiple of 64 KiB, and most streamed textures are smaller than that. The
// allocator asks for it only on its own `CreateResource` path, which would own the texture; here
// the caller's `AllocateMemory` is given the sizes the device answers. These textures have heaps of
// their own: tens of thousands of pieces of a few KiB, taken and given back among pieces of
// megabytes, leave free space in which no large texture fits, and a heap is then made for one with
// hundreds of megabytes free (a drive as a Series S: 12 heaps made so with 600 to 870 MB free).
//
// The piece is the texture's private data, so it goes back to the allocator when the host destroys
// the texture, whoever held it last.
#include "D3D12MemAlloc.h"

#include <atomic>
#include <new>

// {5C2E8E1B-93F4-4B0C-A6D1-3E7F0B2A9C44}
static const GUID PIECE = { 0x5c2e8e1b, 0x93f4, 0x4b0c, { 0xa6, 0xd1, 0x3e, 0x7f, 0x0b, 0x2a, 0x9c, 0x44 } };

// Tracked allocations use a separate private-data key from the baseline path.
static const GUID TRACKED_PIECE = { 0xca5d4ce1, 0xbf52, 0x4515, { 0x8c, 0xf8, 0x09, 0x1c, 0x53, 0x17, 0xcd, 0xa1 } };

struct HeapUsage {
    ID3D12Heap* heap;
    UINT64 id;
    UINT64 bytes;
    UINT64 allocations;
    int pool;
    HeapUsage* next;
};

struct Heaps {
    D3D12MA::Allocator* allocator;
    // Size-segregated pools to bound external fragmentation:
    // [0] medium non-RT (<= 1 MiB, 64 KiB aligned)       -> block / 2 (16 MiB on 8 GB, 32 MiB on 12+ GB)
    // [1] RT / DS targets (<= block)                      -> block     (32 MiB on 8 GB, 64 MiB on 12+ GB)
    // [2] tiny 4 KiB-aligned non-RT (<= 128 KiB)          -> block / 4 (8 MiB on 8 GB, 16 MiB on 12+ GB)
    // [3] large non-RT (1 MiB < size <= 4 MiB)            -> block / 2 (16 MiB on 8 GB, 32 MiB on 12+ GB)
    // [4] xlarge non-RT (> 4 MiB)                       -> block     (32 MiB on 8 GB, 64 MiB on 12+ GB)
    // In compact mode the xlarge pool still covers a full 4K BC7 mip chain (~21 MiB).
    // With larger blocks, non-RT textures above 16 MiB use dedicated heaps.
    D3D12MA::Pool* pools[5];
    UINT64 block;
    UINT64 sizes[5];
    bool tracking;
    bool adaptive;
    bool disabled;
    volatile LONG64 growth;
    SRWLOCK lock = SRWLOCK_INIT;
    static constexpr unsigned bucket_count = 128;
    HeapUsage* buckets[bucket_count];
    UINT64 next_id;
};

static HeapUsage** usage_link(Heaps* heaps, ID3D12Heap* heap) {
    HeapUsage** link = &heaps->buckets[(reinterpret_cast<UINT_PTR>(heap) >> 4) % Heaps::bucket_count];
    while (*link && (*link)->heap != heap) link = &(*link)->next;
    return link;
}

// Keeps the metadata and allocation alive until the placed resource's last Release.
struct Piece final : IUnknown {
    Heaps* const heaps;
    D3D12MA::Allocation* const allocation;
    HeapUsage* const usage;
    std::atomic<ULONG> refs{1};

    Piece(Heaps* h, D3D12MA::Allocation* a, HeapUsage* u) noexcept : heaps(h), allocation(a), usage(u) {}

    HRESULT STDMETHODCALLTYPE QueryInterface(REFIID what, void** out) override {
        *out = nullptr;
        if (!IsEqualIID(what, __uuidof(IUnknown))) return E_NOINTERFACE;
        *out = static_cast<IUnknown*>(this);
        AddRef();
        return S_OK;
    }

    ULONG STDMETHODCALLTYPE AddRef() override { return ++refs; }

    ULONG STDMETHODCALLTYPE Release() override {
        const ULONG left = --refs;
        if (left != 0) return left;
        AcquireSRWLockExclusive(&heaps->lock);
        usage->bytes -= allocation->GetSize();
        --usage->allocations;
        if (usage->bytes == 0) {
            *usage_link(heaps, usage->heap) = usage->next;
            delete usage;
        }
        ReleaseSRWLockExclusive(&heaps->lock);
        allocation->Release();
        delete this;
        return 0;
    }
};

// Does not take ownership on failure. Disable compaction for this allocator if
// metadata cannot be kept complete; normal placement can still use PIECE.
static Piece* track(Heaps* heaps, D3D12MA::Allocation* allocation, int pool) {
    Piece* piece = nullptr;
    AcquireSRWLockExclusive(&heaps->lock);
    if (!heaps->disabled) {
        ID3D12Heap* heap = allocation->GetHeap();
        HeapUsage** link = usage_link(heaps, heap);
        HeapUsage* usage = *link;
        if (!usage) usage = new (std::nothrow) HeapUsage{ heap, ++heaps->next_id, 0, 0, pool, nullptr };
        if (usage) piece = new (std::nothrow) Piece(heaps, allocation, usage);
        if (piece) {
            *link = usage;
            usage->bytes += allocation->GetSize();
            ++usage->allocations;
        } else {
            if (!*link) delete usage;
            heaps->disabled = true;
        }
    }
    ReleaseSRWLockExclusive(&heaps->lock);
    return piece;
}

static Piece* piece_of(ID3D12Resource* texture) {
    IUnknown* held = nullptr;
    UINT size = sizeof(held);
    if (FAILED(texture->GetPrivateData(TRACKED_PIECE, &size, &held)) || !held) return nullptr;
    return static_cast<Piece*>(held);
}

static HRESULT made_at(ID3D12Device* device, D3D12MA::Allocation* allocation, int pool, Heaps* heaps,
                       const D3D12_RESOURCE_DESC* desc, D3D12_RESOURCE_STATES state,
                       ID3D12Resource** texture, bool relocating = false) {
    HRESULT hr = device->CreatePlacedResource(allocation->GetHeap(), allocation->GetOffset(),
                                               desc, state, nullptr, IID_PPV_ARGS(texture));
    Piece* piece = nullptr;
    if (SUCCEEDED(hr) && heaps->tracking && pool >= 0 && pool != 1)
        piece = track(heaps, allocation, pool);
    if (SUCCEEDED(hr)) {
        if (piece) hr = (*texture)->SetPrivateDataInterface(TRACKED_PIECE, piece);
        else if (relocating) hr = E_OUTOFMEMORY;
        else hr = (*texture)->SetPrivateDataInterface(PIECE, allocation);
    }
    if (FAILED(hr) && *texture) {
        (*texture)->Release();
        *texture = nullptr;
    }
    if (piece) piece->Release();
    else allocation->Release();
    return hr;
}

static const UINT64 MEDIUM_MOST = 1ULL << 20;   // 1 MiB
static const UINT64 LARGE_MOST  = 4ULL << 20;   // 4 MiB
static const UINT64 XLARGE_MOST = 16ULL << 20;  // 16 MiB

static D3D12_HEAP_FLAGS holds(int target) {
    return target ? D3D12_HEAP_FLAG_ALLOW_ONLY_RT_DS_TEXTURES : D3D12_HEAP_FLAG_ALLOW_ONLY_NON_RT_DS_TEXTURES;
}

// The allocator and its size-segregated pools of heaps.
extern "C" HRESULT larp_d3d12ma_create(ID3D12Device* device, IDXGIAdapter* adapter, UINT64 block, BOOL track_moves, Heaps** heaps) {
    *heaps = nullptr;
    D3D12MA::ALLOCATOR_DESC desc = {};
    desc.pDevice = device;
    desc.pAdapter = adapter;
    // A heap is not zeroed at its making: a piece holds what the texture before it held anyway.
    desc.Flags = D3D12MA::ALLOCATOR_FLAG_DEFAULT_POOLS_NOT_ZEROED;
    Heaps made = {};
    made.block = block;
    made.tracking = track_moves != FALSE;
    made.adaptive = track_moves == 2;
    const UINT64 tiny_block = block >= (16ULL << 20) ? (block / 4) : block;
    const UINT64 med_block  = block >= (16ULL << 20) ? (block / 2) : block;
    made.sizes[0] = med_block;
    made.sizes[1] = block;
    made.sizes[2] = tiny_block;
    made.sizes[3] = med_block;
    made.sizes[4] = block;
    HRESULT hr = D3D12MA::CreateAllocator(&desc, &made.allocator);
    for (int i = 0; SUCCEEDED(hr) && i < 5; ++i) {
        D3D12MA::POOL_DESC pool = {};
        pool.Flags = D3D12MA_RECOMMENDED_POOL_FLAGS;
        pool.HeapProperties.Type = D3D12_HEAP_TYPE_DEFAULT;
        pool.HeapFlags = holds(i == 1) | D3D12MA_RECOMMENDED_HEAP_FLAGS;
        pool.BlockSize = made.sizes[i];
        hr = made.allocator->CreatePool(&pool, &made.pools[i]);
    }
    if (SUCCEEDED(hr)) {
        *heaps = new (std::nothrow) Heaps(made);
        if (!*heaps) hr = E_OUTOFMEMORY;
    }
    if (FAILED(hr)) {
        for (D3D12MA::Pool* pool : made.pools)
            if (pool) pool->Release();
        if (made.allocator) made.allocator->Release();
        return hr;
    }
    return S_OK;
}

// The most a texture takes at the default alignment for the small alignment to be asked for it.
// The host allows 4 KiB for a texture whose most detailed level is 64 KiB at most, and such a
// texture with all its levels takes under 128 KiB; the device says whether one asked is allowed.
static const UINT64 SMALL_MOST = 128 << 10;

// What `desc` takes placed on 4 KiB, where that is allowed and is less than `whole` (what it takes
// at the default alignment): `desc` then names that alignment, as the placed texture's description
// must. Not for a target (the host allows those only the default) nor a texture of several samples.
// A host that cannot place on 4 KiB answers with the default alignment, with a size made larger so
// that it can align the texture itself (vkd3d-proton, where the driver wants more), or with no
// size: each leaves `desc` as it was.
static bool on_4k(ID3D12Device* device, D3D12_RESOURCE_DESC* desc, D3D12_RESOURCE_ALLOCATION_INFO* whole) {
    if (whole->SizeInBytes > SMALL_MOST || desc->Alignment != 0 || desc->SampleDesc.Count != 1 ||
        desc->Layout != D3D12_TEXTURE_LAYOUT_UNKNOWN || desc->Dimension == D3D12_RESOURCE_DIMENSION_BUFFER ||
        (desc->Flags & (D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET | D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL)))
        return false;
    desc->Alignment = D3D12_SMALL_RESOURCE_PLACEMENT_ALIGNMENT;
    const D3D12_RESOURCE_ALLOCATION_INFO on = device->GetResourceAllocationInfo(0, 1, desc);
    if (on.SizeInBytes != UINT64_MAX && on.Alignment == D3D12_SMALL_RESOURCE_PLACEMENT_ALIGNMENT &&
        on.SizeInBytes < whole->SizeInBytes) {
        *whole = on;
        return true;
    }
    desc->Alignment = 0;
    return false;
}

// A texture of `desc` in `state`, placed in a piece of `info`'s size and alignment (what the device
// answered for `desc`) of a heap, of the pool of the textures on 4 KiB with `on_small`; `how` as
// `larp_d3d12ma_texture`'s, without the 4.
static HRESULT place(Heaps* heaps, ID3D12Device* device, const D3D12_RESOURCE_DESC* desc,
                     const D3D12_RESOURCE_ALLOCATION_INFO* info, bool on_small, D3D12_RESOURCE_STATES state, BOOL grow,
                     ID3D12Resource** texture, UINT32* how) {
    *texture = nullptr;
    *how = 0;
    const int target = (desc->Flags & (D3D12_RESOURCE_FLAG_ALLOW_RENDER_TARGET | D3D12_RESOURCE_FLAG_ALLOW_DEPTH_STENCIL)) != 0;
    D3D12MA::Allocation* piece = nullptr;
    HRESULT hr;
    int pool_idx = -1;
    const UINT64 compact_block = 32ULL << 20;
    const UINT64 committed_over = target || heaps->block <= compact_block ? heaps->block : XLARGE_MOST;
    if (info->SizeInBytes > committed_over || desc->SampleDesc.Count > 1) {
        D3D12MA::ALLOCATION_DESC own = {};
        own.HeapType = D3D12_HEAP_TYPE_DEFAULT;
        own.ExtraHeapFlags = holds(target);
        own.Flags = D3D12MA::ALLOCATION_FLAG_COMMITTED;
        hr = heaps->allocator->AllocateMemory(&own, info, &piece);
        *how = 2;
    } else {
        if (target) {
            pool_idx = 1;
        } else if (on_small) {
            pool_idx = 2;
        } else if (info->SizeInBytes <= MEDIUM_MOST) {
            pool_idx = 0;
        } else if (info->SizeInBytes <= LARGE_MOST) {
            pool_idx = 3;
        } else {
            pool_idx = 4;
        }
        D3D12MA::ALLOCATION_DESC in = {};
        in.CustomPool = heaps->pools[pool_idx];
        const bool watch_growth = heaps->adaptive && !target;
        in.Flags = D3D12MA::ALLOCATION_FLAG_STRATEGY_MIN_MEMORY |
                   (grow && !watch_growth ? D3D12MA::ALLOCATION_FLAG_NONE : D3D12MA::ALLOCATION_FLAG_NEVER_ALLOCATE);
        hr = heaps->allocator->AllocateMemory(&in, info, &piece);
        if (FAILED(hr) && (!grow || watch_growth)) {
            in.Flags = D3D12MA::ALLOCATION_FLAG_STRATEGY_MIN_MEMORY;
            hr = heaps->allocator->AllocateMemory(&in, info, &piece);
            if (watch_growth && SUCCEEDED(hr)) InterlockedIncrement64(&heaps->growth);
            if (!grow) *how = 1;
        }
    }
    if (FAILED(hr)) return hr;
    return made_at(device, piece, pool_idx, heaps, desc, state, texture);
}

// A texture of `asked` in `state`, placed in a piece of a heap; `bytes` is the piece's size. With
// `grow` its pool may make a heap for it; without, it is placed in the heaps there are, and only
// where none has room is a heap made all the same (`how` 1: the texture is needed). A texture
// larger than a heap gets a heap of its own (`how` 2). `how` has 4 added for a texture placed on
// 4 KiB, and `saved` is what that took less than the default alignment would have. A texture the
// device said it places on 4 KiB and then does not is placed at the default alignment.
extern "C" HRESULT larp_d3d12ma_texture(Heaps* heaps, ID3D12Device* device, const D3D12_RESOURCE_DESC* asked,
                                           D3D12_RESOURCE_STATES state, BOOL grow, ID3D12Resource** texture,
                                           UINT64* bytes, UINT32* how, UINT64* saved) {
    *texture = nullptr;
    *how = 0;
    *saved = 0;
    D3D12_RESOURCE_DESC desc = *asked;
    const D3D12_RESOURCE_ALLOCATION_INFO whole = device->GetResourceAllocationInfo(0, 1, &desc);
    if (whole.SizeInBytes == UINT64_MAX) return E_INVALIDARG;
    D3D12_RESOURCE_ALLOCATION_INFO info = whole;
    if (on_4k(device, &desc, &info)) {
        *bytes = info.SizeInBytes;
        if (SUCCEEDED(place(heaps, device, &desc, &info, true, state, grow, texture, how))) {
            *how += 4;
            *saved = whole.SizeInBytes - info.SizeInBytes;
            return S_OK;
        }
        desc.Alignment = 0;
    }
    *bytes = whole.SizeInBytes;
    return place(heaps, device, &desc, &whole, false, state, grow, texture, how);
}

// The bytes of the allocator's heaps of the card's own memory, and those of them in pieces taken (the
// allocator's own counts; no pass over its heaps).
extern "C" void larp_d3d12ma_bytes(Heaps* heaps, UINT64* all, UINT64* taken) {
    D3D12MA::Budget own = {};
    heaps->allocator->GetBudget(&own, nullptr);
    *all = own.Stats.BlockBytes;
    *taken = own.Stats.AllocationBytes;
}

// The pools' heaps: their count and bytes (a pass over them, for a line said now and then). What
// `larp_d3d12ma_bytes` counts beyond these bytes is in heaps of one texture.
extern "C" void larp_d3d12ma_blocks(Heaps* heaps, UINT64* count, UINT64* bytes) {
    *count = 0;
    *bytes = 0;
    for (D3D12MA::Pool* pool : heaps->pools) {
        D3D12MA::Statistics s = {};
        pool->GetStatistics(&s);
        *count += s.BlockCount;
        *bytes += s.BlockBytes;
    }
}

// Each custom pool has fixed-size blocks, MinBlockCount=0. BlockVector::Free
// retains at most one empty block. Count only an actual whole unused range.
extern "C" void sant_pool_stats(Heaps* heaps, UINT64* out) {
    for (unsigned i=0; i<5; ++i) {
        D3D12MA::DetailedStatistics s = {};
        heaps->pools[i]->CalculateStatistics(&s);
        const UINT64 block = heaps->pools[i]->GetDesc().BlockSize;
        *out++ = s.Stats.BlockCount;
        *out++ = s.Stats.BlockBytes;
        *out++ = s.Stats.AllocationBytes;
        *out++ = s.UnusedRangeSizeMax;
        *out++ = (block && s.UnusedRangeSizeMax == block) ? 1 : 0;
        *out++ = s.Stats.AllocationCount;
    }
}

// Standalone replay only: all the allocator's resources must already be gone.
extern "C" void larp_d3d12ma_destroy(Heaps* heaps) {
    for (D3D12MA::Pool* pool : heaps->pools) pool->Release();
    heaps->allocator->Release();
    delete heaps;
}

extern "C" UINT64 larp_d3d12ma_heap_id(Heaps* heaps, ID3D12Resource* texture) {
    Piece* piece = piece_of(texture);
    if (!piece) return 0;
    const UINT64 id = piece->heaps == heaps ? piece->usage->id : 0;
    piece->Release();
    return id;
}

// Find the least occupied streaming blocks at or below half capacity. Total
// and free include only tracked, nonempty streaming blocks. Pool sizes differ.
extern "C" UINT64 larp_d3d12ma_sparse(Heaps* heaps, UINT64* ids, UINT64* total, UINT64* free) {
    constexpr unsigned cap = 64;
    UINT64 used[cap];
    unsigned count = 0;
    *total = 0;
    *free = 0;
    AcquireSRWLockShared(&heaps->lock);
    if (!heaps->disabled) {
        for (const HeapUsage* first : heaps->buckets) {
            for (const HeapUsage* block = first; block; block = block->next) {
                const UINT64 capacity = heaps->sizes[block->pool];
                *total += capacity;
                *free += capacity - block->bytes;
                if (block->bytes > capacity / 2) continue;
                unsigned at = count;
                while (at > 0 && (used[at - 1] > block->bytes ||
                       (used[at - 1] == block->bytes && ids[at - 1] > block->id))) {
                    if (at < cap) {
                        used[at] = used[at - 1];
                        ids[at] = ids[at - 1];
                    }
                    --at;
                }
                if (at == cap) continue;
                used[at] = block->bytes;
                ids[at] = block->id;
                if (count < cap) ++count;
            }
        }
    }
    ReleaseSRWLockShared(&heaps->lock);
    return count;
}

// Compact entire low-occupancy blocks. These rows include every native
// allocation, including ones with no movable Rust owner (for example linger).
struct EvacuationBlock {
    UINT64 id, used, capacity, allocations;
};

static bool better_block(const EvacuationBlock& a, const EvacuationBlock& b) {
    const UINT64 lhs = a.used * b.capacity;
    const UINT64 rhs = b.used * a.capacity;
    if (lhs != rhs) return lhs < rhs;
    if (a.allocations != b.allocations) return a.allocations < b.allocations;
    return a.id < b.id;
}

extern "C" UINT64 sant_evacuation_blocks(Heaps* heaps, EvacuationBlock* rows, UINT64 cap,
                                        UINT64 max_bytes, UINT64 max_allocations, UINT64* growth) {
    *growth = InterlockedCompareExchange64(&heaps->growth, 0, 0);
    if (!TryAcquireSRWLockShared(&heaps->lock)) return 0;
    UINT64 count = 0;
    if (!heaps->disabled) {
        for (const HeapUsage* first : heaps->buckets) {
            for (const HeapUsage* block = first; block; block = block->next) {
                const UINT64 capacity = heaps->sizes[block->pool];
                if (block->bytes > max_bytes || block->bytes > capacity / 2 ||
                    block->allocations > max_allocations) continue;
                const EvacuationBlock item{ block->id, block->bytes, capacity, block->allocations };
                UINT64 at = count;
                while (at > 0 && better_block(item, rows[at - 1])) {
                    if (at < cap) rows[at] = rows[at - 1];
                    --at;
                }
                if (at == cap) continue;
                rows[at] = item;
                if (count < cap) ++count;
            }
        }
    }
    ReleaseSRWLockShared(&heaps->lock);
    return count;
}

extern "C" UINT64 sant_evacuation_used(Heaps* heaps, ID3D12Resource* texture,
                                      UINT64 id, UINT64 allocations) {
    Piece* piece = piece_of(texture);
    if (!piece) return 0;
    AcquireSRWLockShared(&heaps->lock);
    const HeapUsage* block = piece->usage;
    const UINT64 bytes = piece->heaps == heaps && !heaps->disabled &&
        block->id == id && block->allocations == allocations ? block->bytes : 0;
    ReleaseSRWLockShared(&heaps->lock);
    piece->Release();
    return bytes;
}

extern "C" HRESULT larp_d3d12ma_relocate(Heaps* heaps, ID3D12Device* device, ID3D12Resource* from,
                                       UINT64 expected_id, UINT64 limit,
                                       ID3D12Resource** texture, UINT64* bytes) {
    *texture = nullptr;
    *bytes = 0;
    Piece* source = piece_of(from);
    if (!source) return E_FAIL;
    // The caller holds from, which keeps this allocation and its heap alive.
    const bool ours = source->heaps == heaps && source->usage->id == expected_id;
    HeapUsage* old = source->usage;
    D3D12MA::Allocation* placement = source->allocation;
    source->Release();
    if (!ours || placement->GetSize() > limit) return E_FAIL;

    AcquireSRWLockShared(&heaps->lock);
    const bool sparse = !heaps->disabled && old->bytes <= heaps->sizes[old->pool] / 2;
    ReleaseSRWLockShared(&heaps->lock);
    if (!sparse) return E_FAIL;

    const D3D12_RESOURCE_DESC desc = from->GetDesc();
    // Relocation repeats the original resource description verbatim, so the
    // native placement already carries its validated size and alignment.
    const D3D12_RESOURCE_ALLOCATION_INFO info = heaps->adaptive
        ? D3D12_RESOURCE_ALLOCATION_INFO{ placement->GetSize(), placement->GetAlignment() }
        : device->GetResourceAllocationInfo(0, 1, &desc);
    if (info.SizeInBytes != placement->GetSize() || !info.Alignment) return E_FAIL;
    D3D12MA::ALLOCATION_DESC request = {};
    request.CustomPool = heaps->pools[old->pool];
    request.Flags = D3D12MA::ALLOCATION_FLAG_NEVER_ALLOCATE | D3D12MA::ALLOCATION_FLAG_STRATEGY_MIN_MEMORY;
    D3D12MA::Allocation* allocation = nullptr;
    HRESULT hr = heaps->allocator->AllocateMemory(&request, &info, &allocation);
    if (FAILED(hr)) return hr;

    AcquireSRWLockShared(&heaps->lock);
    const HeapUsage* dest = *usage_link(heaps, allocation->GetHeap());
    const UINT64 half = heaps->sizes[old->pool] / 2;
    const bool denser = !heaps->disabled && old->bytes <= half &&
                        dest && dest != old && dest->pool == old->pool &&
                        (heaps->adaptive ? dest->bytes > old->bytes : dest->bytes > half);
    ReleaseSRWLockShared(&heaps->lock);
    if (!denser) {
        allocation->Release();
        return E_FAIL;
    }
    hr = made_at(device, allocation, old->pool, heaps, &desc, D3D12_RESOURCE_STATE_COPY_DEST, texture, true);
    if (SUCCEEDED(hr)) *bytes = info.SizeInBytes;
    return hr;
}
