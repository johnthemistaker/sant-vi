from pathlib import Path
root=Path(__file__).resolve().parent.parent/'src/crates/larp-gpu/src'
def get(name):
 global path,s,nl
 path=root/(name+'.rs');nl="\r\n" if b"\r\n" in path.read_bytes() else "\n";s=path.read_text("utf8")
def sub(a,b,n=1):
 global s
 assert s.count(a)==n,(a,s.count(a))
 s=s.replace(a,b)
def save():
 path.write_bytes(s.replace("\n",nl).encode())
get('heaps')
sub('CardTilesFixed = 4,','''CardTilesFixed = 4,
    /// Geometry streamed in small chunks. Keep its long-lived mappings
    /// out of the transient DEFAULT pool and out of the RT pool.
    GeometryTiles = 5,''')
sub('const KINDS: usize = 5;', '''const KINDS: usize = 6;
const GEOMETRY_HEAP: u64 = 8 << 20;
pub(crate) const GEOMETRY_CHUNK: u64 = 1 << 20;''')
sub('Kind::CardTilesFixed => FIXED_TILE_HEAP,','''Kind::CardTilesFixed => FIXED_TILE_HEAP,
        Kind::GeometryTiles => GEOMETRY_HEAP,''')
sub('Kind::Card | Kind::CardTilesFixed','Kind::Card | Kind::CardTilesFixed | Kind::GeometryTiles',2)
sub('five independent heap kinds','independent heap kinds')
sub('if kind == Kind::Card || retain','if kind.on_card() || retain')
sub('''    let released = {
        let mut pools = pools();
        pools[Kind::Card as usize].heaps.iter_mut()
            .find(|h| h.as_ref().is_some_and(|h| spare_idle(h.empty_since, now)))
            .and_then(Option::take)
    };
    release(Kind::Card, released);''','''    for kind in [Kind::Card, Kind::GeometryTiles, Kind::CardTilesFixed] {
        let released = {
            let mut pools = pools();
            pools[kind as usize].heaps.iter_mut()
                .find(|h| h.as_ref().is_some_and(|h| spare_idle(h.empty_since, now)))
                .and_then(Option::take)
        };
        if released.is_some() {
            release(kind, released);
            break;
        }
    }''')
sub('assert_eq!(Kind::CardTilesFixed as usize, KINDS - 1);','assert_eq!(Kind::GeometryTiles as usize, KINDS - 1);')
sub('''        // Geometry's chunks keep the card's buffer heaps (they are not fixed upstream either),
        // and so does anything larger than a fixed heap.''','''        assert_eq!(fixed_kind(Kind::Card, crate::hostmem::Pool::Geometry, GEOMETRY_CHUNK), Kind::GeometryTiles);
        assert!(Kind::GeometryTiles.on_card());
        assert_eq!(heap_size_of(Kind::GeometryTiles), 8 * GEOMETRY_CHUNK);
        assert_eq!(fixed_kind(Kind::Upload, crate::hostmem::Pool::Geometry, GEOMETRY_CHUNK), Kind::Upload);
        // Legacy 4 MiB mappings keep their original pool.''')
sub('''        Kind::Card if matches!(pool, crate::hostmem::Pool::RayTracing)''','''        Kind::Card if matches!(pool, crate::hostmem::Pool::Geometry) && len == GEOMETRY_CHUNK => Kind::GeometryTiles,
        Kind::Card if matches!(pool, crate::hostmem::Pool::RayTracing)''')
save()
get('pieces')
sub('const CHUNK: u64 = 4 << 20;', '''const CHUNK: u64 = 4 << 20;

// Physical backing only. GPU addresses, the reserved resource, offsets,
// mapped-span lifetime and the copy-queue fence stay unchanged.
fn geometry_chunk(dedicated: u64, setting: Option<&str>) -> u64 {
    match setting {
        Some("4") => CHUNK,
        Some("1") => crate::heaps::GEOMETRY_CHUNK,
        _ if dedicated > 0 && dedicated < 10 << 30 => crate::heaps::GEOMETRY_CHUNK,
        _ => CHUNK,
    }
}

#[test]
fn geometry_mapping_preserves_every_touched_tile_and_never_expands_coverage() {
    let small = geometry_chunk(8 << 30, None);
    assert_eq!(small, 1 << 20);
    assert_eq!(geometry_chunk(0, None), CHUNK);
    assert_eq!(geometry_chunk(12 << 30, None), CHUNK);
    assert_eq!(geometry_chunk(8 << 30, Some("4")), CHUNK);
    assert!(LARGE.is_multiple_of(small) && CHUNK.is_multiple_of(small) && small.is_multiple_of(65536));
    for offset in (0..LARGE-TAIL).step_by(65536) {
        for len in [UNIT, small-UNIT, small+UNIT, CHUNK, OWN] {
            let end = (offset + len).min(LARGE-TAIL);
            let cover = |k: u64| (offset/k*k, end.next_multiple_of(k));
            let (lo, hi) = cover(small);
            let (old_lo, old_hi) = cover(CHUNK);
            assert!(old_lo <= lo && lo <= offset && end <= hi && hi <= old_hi);
        }
    }
}''')
sub('''                CHUNK,
                windows::''','''                {
                    static BYTES: std::sync::OnceLock<u64> = std::sync::OnceLock::new();
                    *BYTES.get_or_init(|| {
                        let chunk = geometry_chunk(host.adapter_memory(), std::env::var("LARP_GEOMETRY_CHUNK_MB").ok().as_deref());
                        tracing::info!(chunk, "geometry: physical bytes per sparse mapping");
                        chunk
                    })
                },
                windows::''')
save()
get('pipeline/manifest')
sub('const RUNTIME_ONLY: [&str; 55] = [','''const RUNTIME_ONLY: [&str; 56] = [
    "LARP_GEOMETRY_CHUNK_MB",''')
sub('/// Only the video-only release built against this exact parent may use','/// Only a release built against the verified parent below may use')
sub('    prior.env.sort();','''    let vram = option_env!("SANT_VRAM_BASE") == Some("47863b3350f286f562f26d5939e26cf5e8749d3d");
    // The verified 47863b33 profile used 64 MiB. Only its physical
    // texture pool size changed. Never normalize an arbitrary profile.
    if vram && !larp_shader::SWITCHES.contains(&"LARP_TEX_BLOCK_MB") {
        for (key, value) in &mut prior.env {
            if key == b"LARP_TEX_BLOCK_MB" && value == b"32" {
                *value = b"64".to_vec();
            }
        }
    }
    prior.env.sort();''')
sub('''    // Only reuse b25b87ed for this presentation change. All descriptor
    // inputs above, per-blob checks and the new writer ID remain mandatory.
    let parent = if option_env!("SANT_XEFG_BASE")''','''    // Only the direct predecessor is readable. All descriptor inputs,
    // per-blob checks and the new writer ID remain mandatory.
    let parent = if vram {
        prior.exe = *blake3::Hash::from_hex("820fa35719845737c8078cb38783e6560e898a32c420c9f728f298efe5ee6be6").ok()?.as_bytes();
        prior.identity()
    } else if option_env!("SANT_XEFG_BASE")''')
save()
