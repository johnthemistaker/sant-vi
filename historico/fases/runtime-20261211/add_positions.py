from pathlib import Path
from struct import unpack
import re
base=Path('src/crates/larp-gpu/src')
rp=base/'rt.rs'
s=rp.read_text()
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
sub('    triangles: Pass,','    triangles: Pass,\n    indexed: Option<Pass>,')
sub('    Some(Copies { _pool: pool, gpu, triangles, copy, instances })','''    // Only enable the tagged layout when every possible reader is known. Reader
    // files are immutable in shader_replace::FOLDER for the life of the process.
    let indexed = if std::env::var("LARP_RT_INDEXED").as_deref() == Ok("1") {
        let pass = crate::shader_replace::indexed_readers()
            .then(|| pass(device, "indexed positions", INDEXED, &TRIANGLES_ROOT))
            .flatten();
        if pass.is_some() {
            tracing::info!("Sant-VI RT: indexed FP32 positions enabled, compatible readers");
        } else {
            tracing::warn!("Sant-VI RT: indexed readers or pass unavailable, using expanded positions");
        }
        pass
    } else {
        None
    };
    Some(Copies { _pool: pool, gpu, triangles, indexed, copy, instances })''')
sub('/// A copy: dword 0','''/// Indexed copies set bit 31 of G. Each geometry has (relative offset, triangle count),
/// three u16 indices and a u16 distance to the vertices per triangle, then float3 vertices.
/// No address in a copy depends on its pool offset. See shaders/replace/rt_positions.hlsli.
/// An expanded copy: dword 0''')
sub('/// The bytes of a copy of ','/// The bytes of an expanded copy of ')
a=s.index('fn copy_len(');b=s.index("/// Positions' counts",a)
s=s[:a]+'''fn copy_plan(geometries: &[D3D12_RAYTRACING_GEOMETRY_DESC], allow_indexed: bool) -> (u64, u64, bool) {
    let count = geometries.len() as u64;
    let mut triangles = 0u64;
    let mut compact = 4 + 8 * count;
    let mut eligible = allow_indexed && count < (1 << 31);
    for g in geometries {
        let n = triangles_of(g);
        triangles += u64::from(n);
        if eligible && n > 0 {
            // SAFETY: only triangle descriptions reach record_jobs.
            let t = unsafe { g.Anonymous.Triangles };
            eligible = n <= 65535 && t.VertexCount <= 65536 && t.IndexBuffer != 0
                && matches!(t.IndexFormat, DXGI_FORMAT_R16_UINT | DXGI_FORMAT_R32_UINT);
            compact += 8 * u64::from(n) + 12 * u64::from(t.VertexCount);
        }
    }
    let expanded = 4 * (count + 2) + 36 * triangles;
    // Account for 16-byte rounding and require 25% headroom to pay for the extra read.
    let indexed = eligible && triangles != 0 && compact <= u64::from(u32::MAX)
        && compact.next_multiple_of(16) * 4 <= expanded.next_multiple_of(16) * 3;
    (if indexed { compact } else { expanded }, triangles, indexed)
}

'''+s[b:]
sub('let mut writes: Vec<(usize, Arc<Range>)>', 'let mut writes: Vec<(usize, Arc<Range>, bool)>')
sub('let (len, triangles) = copy_len(&job.geometries);','let (len, triangles, indexed) = copy_plan(&job.geometries, ready.copies.indexed.is_some());')
sub('writes.push((k, r.clone()));','writes.push((k, r.clone(), indexed));')
sub('writes: &[(usize, Arc<Range>)]','writes: &[(usize, Arc<Range>, bool)]')
sub('''    copies.triangles.bind(l);
    let align''','''    let mut bound = None;
    let align''')
sub('    for (k, range) in writes {','''    for (k, range, indexed) in writes {
        if bound != Some(*indexed) {
            let pass = if *indexed { copies.indexed.as_ref().expect("indexed pass selected") } else { &copies.triangles };
            pass.bind(l);
            bound = Some(*indexed);
            previous_views = None;
        }''')
sub('''        let mut first = 0u32;
        for (g, d)''','''        let mut first = 0u32;
        let mut payload = 4 + 8 * geometries;
        for (g, d)''')
sub('''            let groups = triangles.div_ceil(64).clamp(1, MOST_GROUPS);
            let constants = [
                triangles,
                first,''','''            let groups = position_groups(triangles, t.VertexCount, *indexed);
            let constants = [
                triangles,
                if *indexed { payload } else { first },''')
sub('            first += triangles;','''            if *indexed && triangles != 0 {
                payload += 8 * triangles + 12 * t.VertexCount;
                debug_assert!(u64::from(payload) <= range.len);
            }
            first += triangles;''')
sub('fn changed_position_views(','''fn position_groups(triangles: u32, vertices: u32, indexed: bool) -> u32 {
    let work = if indexed && triangles != 0 { triangles.max(vertices) } else { triangles };
    work.div_ceil(64).clamp(1, MOST_GROUPS)
}

fn changed_position_views(''')
a=s.index('const TRIANGLES: &str = r"')
b=s.index('";',a)
src=s[a+len('const TRIANGLES: &str = r"'):b]
a1=src.index('[numthreads')
common=src[:a1]
(base/'rt').mkdir(exist_ok=True)
(base/'rt/vertex.hlsli').write_bytes(common.encode())
s=s[:a]+'''const TRIANGLES: &str = concat!(include_str!("rt/vertex.hlsli"), r"'''+src[a1:]+'''");

const INDEXED: &str = concat!(include_str!("rt/vertex.hlsli"), r"
[numthreads(64, 1, 1)]
void main(uint3 id : SV_DispatchThreadID) {
    uint i = id.x;
    if (i == 0u) {
        if (geometry == 0u) outb.Store(0u, geometries | 0x80000000u);
        outb.Store2(4u + 8u * geometry, uint2(first, triangles));
    }
    if (triangles == 0u) return;
    if (i < triangles) {
        uint3 idx = min(uint3(index_of(3u*i), index_of(3u*i+1u), index_of(3u*i+2u)), vertices - 1u);
        outb.Store2(first + i * 8u, uint2(idx.x | (idx.y << 16u), idx.z | ((triangles - i) << 16u)));
    }
    if (i < vertices) {
        float4 r0 = 0, r1 = 0, r2 = 0;
        if (transform != 0u) {
            r0 = asfloat(tf.Load4(tbias));
            r1 = asfloat(tf.Load4(tbias + 16u));
            r2 = asfloat(tf.Load4(tbias + 32u));
        }
        outb.Store3(first + triangles * 8u + i * 12u, asuint(placed(vertex(i), r0, r1, r2)));
    }
}
");'''+s[b+2:]
rp.write_bytes(s.encode())
p=base/'shader_replace.rs';s=p.read_text()
pairs=[]
for f in sorted(Path('reader-dxil').glob('*.dxil')):
 pairs.append('        (0x'+f.name.split('.')[0]+', 0x'+f.read_bytes()[4:20][::-1].hex()+'),')
assert len(pairs)==6
a=s.index("/// vkd3d-proton's hash")
s=s[:a]+'''/// DXC 10.0.26100.0 digests of the six dual-layout readers. load() validates
/// or recomputes the container digest. A changed compiler, a partial update,
/// or a foreign reader keeps every writer on the legacy representation.
pub(crate) fn indexed_readers() -> bool {
    FOLDER.get().and_then(|r| r.as_ref().ok()).is_some_and(compatible_readers)
}

fn compatible_readers(files: &HashMap<ReplacementKey, File>) -> bool {
    const KNOWN: [(u64, u128); 6] = [
'''+ '\n'.join(pairs)+'''
    ];
    let mut seen = 0;
    for ((key, stage), file) in files {
        if !reads_positions(file) { continue; }
        if *stage != "compute" || !file.views.iter().any(|v| v.positions) || file.digest_set
            || !KNOWN.iter().any(|(hash, digest)| *hash == key.0 && file.bytes.get(4..20) == Some(&digest.to_le_bytes()[..])) {
            return false;
        }
        seen += 1;
    }
    seen == KNOWN.len()
}

'''+s[a:]
p.write_bytes(s.encode())

