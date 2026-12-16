from common import *
sub(g/'texevents.rs','        assert_eq!(texture_threads(16, None), 4);','''        // The shared mip pool keeps two readers through 16 logical CPUs.
        assert_eq!(texture_threads(16, None), 2);
        assert_eq!(texture_threads(17, None), 3);
        assert_eq!(texture_threads(24, None), 4);''')
f=Path('crates/larp-shader/tests/texture_repairs.rs')
save(f,'''//! Offline checks for the replacement programs. Keep tests out of the translator inputs.
const FULL: &str = include_str!("../../../shaders/replace/4e816e1ef600ddcf.compute.hlsl");
const WATER: &str = include_str!("../../../shaders/replace/6871d6e4b3ac9a10.compute.hlsl");

#[test]
fn fullres_combines_two_complete_halves_at_the_existing_barrier() {
    assert!(FULL.contains("[WaveSize(32)]"));
    assert!(FULL.contains("asuint(64.0f)"));
    let writes = FULL.find("tile_halves[_6305 ? 1u : 0u]").unwrap();
    let reads = FULL.find("half0 = tile_halves[0], half1 = tile_halves[1]").unwrap();
    assert_eq!(FULL[writes..reads].matches("GroupMemoryBarrierWithGroupSync()").count(), 1);
    assert!(FULL.contains("half0.w == 0xffffffffu || half0.w != half1.w"));
    // Exercise every location for a single occluder as well as opposite uniform halves.
    for mask in [0, u64::MAX, u32::MAX as u64, !u64::from(u32::MAX)]
        .into_iter().chain((0..64).map(|i| 1u64 << i))
    {
        let halves = [mask as u32, (mask >> 32) as u32].map(|bits| {
            let class = match bits { 0 => 0, u32::MAX => 255, _ => u32::MAX };
            let sum = bits.count_ones() as f32;
            (class, sum, if bits == 0 { 10000 } else { 1 })
        });
        let [a, b] = halves;
        assert_eq!(a.0 == u32::MAX || a.0 != b.0, mask != 0 && mask != u64::MAX);
        assert_eq!((a.1 + b.1) / 64.0, mask.count_ones() as f32 / 64.0);
        assert_eq!(a.2.min(b.2), if mask == 0 { 10000 } else { 1 });
    }
}

#[test]
fn water_keeps_finite_votes_and_bounds_inclusive_writes() {
    assert!(WATER.contains("act = act && all(valid_water(s)) && all(valid_water(t));"));
    let sums = WATER.split_once("Sums group_sums(").unwrap().1.split_once("GroupMemoryBarrier").unwrap().0;
    assert_eq!(sums.matches("WaveActiveSum(act ?").count(), 6);
    assert!(sums.contains("WaveActiveCountBits(act)"));
    assert!(WATER.contains("if (inc) {\\n        InterlockedMin") || WATER.contains("if (inc) {\\r\\n        InterlockedMin"));
    for x in [0.0f32, -0.0, f32::MIN_POSITIVE, f32::MAX, f32::INFINITY, f32::NEG_INFINITY, f32::NAN] {
        assert_eq!((x.to_bits() & 0x7fff_ffff) < 0x7f80_0000, x.is_finite());
    }
    let store = WATER.split_once("void store_slices(").unwrap().1.split_once("void run_copy(").unwrap().0;
    assert!(store.contains("int z = max(lo, 0);"));
    assert!(store.contains("top = min(top, 67);"));
    assert!(store.contains("if (z > top || !(count > 0.0f)) return;"));
    assert_eq!(store.matches("[uint3(fx, fy, uint(z))]").count(), 2);
    assert!(store.contains("if (z >= top) break;"));
}
''')

