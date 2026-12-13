from snapshot import *
sys.path.insert(0,str(work.parent/'auditoria-upstreams-20261212-0022Z/deps'))
from blake3 import blake3
src=work.parent/'fase3-20261212/p0/crates/larp-gpu/src/pipeline'
corpus=lab/'gpu-matrix/095d38c/mesh-corpus'
matrix=read(lab/'evidence/gpu-matrix.json')
out=src/'mesh_dxil'
out.mkdir(exist_ok=True)
table=[]
for k in ['df4b2c7798c14c90','a6a6702e5c2a8ba9','adc5c689b0552cc2']:
 obj=(corpus/(k+'.container')).read_bytes()
 guest=blake3(obj).hexdigest()
 check(guest.startswith(k),k)
 variants=[];seen={}
 for mode in ['u0-i0','u1-i0','u0-i1','u1-i1']:
  p=corpus/f'{k}.{mode}.dxil'
  check(sha(p)==matrix[k][mode]['sha'],p)
  code=p.read_bytes();b=blake3(code).hexdigest()
  if not variants:orig=b
  if b==orig:variants.append('None');continue
  if b not in seen:
   seen[b]=p.name
   if not (out/p.name).exists():copy(p,out/p.name)
   check(sha(out/p.name)==sha(p),p)
  variants.append(f'Some((include_bytes!("mesh_dxil/{seen[b]}"),"{b}"))')
 table.append(f'"{k}"=>Some(Target{{guest:"{guest}",base:"{orig}",variants:[{",".join(variants)}]}}),')
s=Path('mesh.rs').read_text(encoding='utf8').replace('// INSERT', '\n'.join(table))
(src/'mesh_variant.rs').write_text(s,encoding='utf8')
p=src.parent/'pipeline.rs';s=p.read_text(encoding='utf8');assert 'mod mesh_variant;' not in s
p.write_text(s.replace('pub(crate) mod host;','pub(crate) mod host;\nmod mesh_variant;'),encoding='utf8')
p=src/'host.rs';s=p.read_text(encoding='utf8')
i=s.index('        if mesh.is_some() {\n            // "triangles"')
j=s.index('                Ok(pso) => pso,',i)
s=s[:i]+'''        if let Some(ms) = mesh {
            // Pick only after VSH1 reload and replacement resolution. Hash
            // exactly the bytes passed to the stream, including quad PSOs.
            let original = dxils[0].as_deref()?;
            let replaced = translation(ms, false, fallback)?.replaced;
            let pixel = code(1);
            let made = super::mesh_variant::create(
                &ms.hash, &ms.container, original, replaced, &root_blob,
                code_bytes(&pixel), &state,
                |bytes, name| {
                    let bytecode = D3D12_SHADER_BYTECODE {
                        pShaderBytecode: bytes.as_ptr().cast(),
                        BytecodeLength: bytes.len(),
                    };
                    mesh_pipeline(&host.device, &root, bytecode, pixel, g, sample_mask, depth_bounds, name)
                },
                super::blobs::passed_over,
            );
            let pso = match made {
'''+s[j:]
p.write_text(s,encoding='utf8')
