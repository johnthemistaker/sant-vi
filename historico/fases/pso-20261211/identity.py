"""Derive host name candidates from existing metadata. No title execution,
shader translation, device, pipeline creation or writes to the source cache."""
from pathlib import Path
here=Path(__file__).resolve().parent
src=here/'control-src/crates/larp-gpu/src'
def get(s):return (src/s).read_text(encoding='utf8')
def section(s,a,b):
 i=s.index(a); j=s.index(b,i+len(a))
 return s[i:j]
cache=get('shader_cache.rs')
host=get('pipeline/host.rs')
sam=get('pipeline/samplers.rs')
blob=get('pipeline/blobs.rs')
gen='''
use std::{fs,path::Path,collections::{HashSet,HashMap},sync::OnceLock};
use larp_shader::emit::{HostShader,StaticSampler, UserData, ROOT_CBV_SPACE, SAMPLER_SPACE, USER_DATA_SPACE};
use larp_shader::{HwStage,RootType};
use larp_shader::resource::RootIndexedView;
use windows::Win32::Graphics::{Direct3D::ID3DBlob,Direct3D12::*};
'''
gen+=section(cache,'fn hash_source_normalized','/// The translation of a console shader container').replace('include_str!("shader_cache.rs")','include_str!("control-src/crates/larp-gpu/src/shader_cache.rs")').replace('crate::descriptor::host::probe_view_limit();','')
gen+=section(cache,'const MAGIC:', 'fn root_code')+section(cache,'fn root_type','fn encode(')+section(cache,'fn decode(bytes:', '#[cfg(test)]')
gen+=section(blob,'pub(crate) fn name(', '/// The entry')
gen+=section(sam,'type Words =','/// The samplers made, by place')+section(sam,'fn words(', '\n}')+'\n}\n'+section(sam,'fn encode(places:', 'fn run()')
gen+=section(host,'fn root_flags(', '\n}')+'\n}\n'
gen+='''
fn predicted(t:&HostShader,stores:bool)->Option<String> {
 let mut params:Vec<D3D12_ROOT_PARAMETER1>=Vec::new();
 let mut ranges:Vec<Box<D3D12_DESCRIPTOR_RANGE1>>=Vec::new();
 let mut samplers=Vec::new();
 let mut places=Vec::<u8>::new();
 let visibility=D3D12_SHADER_VISIBILITY_ALL;
 let any_stage_stores=stores;
 let is_shared_sys_srv=|s|matches!(s,larp_shader::emit::SLOT_SHIFTS|larp_shader::emit::SLOT_STRIDES|larp_shader::emit::SLOT_MEMORY);
 let mut out=Vec::new();
'''
gen+=section(host,'            let dwords = t.user_data_dwords();','            places.extend(').replace('stage.user_data = Some((params.len() as u32, dwords));','').replace('&mut stage.root_cbvs','()').replace('&mut stage.root_srvs','()').replace('&mut stage.root_uavs','()').replace('slots, kind, out','slots, kind, _').replace('crate::rt::is_positions_slot(slot)','(slot == 254 || slot.wrapping_sub(larp_shader::emit::sites::SLOT_RTAS)<larp_shader::emit::sites::RTAS_VIEWS)')
gen=gen.replace(section(gen,'                    if kind == D3D12_ROOT_PARAMETER_TYPE_SRV && both_use_sys_srv(slot) {','                    let desc_flags'), '')
gen+='''
 let statics=t.static_samplers.iter().map(|s|Some((TITLE.iter().position(|w| *w==words(s))? as u32,None))).collect::<Option<Vec<_>>>()?;
 places.extend(encode(&statics));
'''
gen+=section(host,'            for (n, s) in t.static_samplers.iter().enumerate() {','            bound.push(stage);')
gen+='let flags=root_flags(true,false,false,false,true);\n'
gen+=section(host[host.index('fn root_signature('):],'    let desc = D3D12_VERSIONED_ROOT_SIGNATURE_DESC {','    // SAFETY: the description')
gen+='''
 // Pure CPU serialization of descriptor bytes, no root or device is created.
 unsafe{
  let mut b:Option<ID3DBlob>=None;
  D3D12SerializeVersionedRootSignature(&desc,&mut b,None).ok()?;
  let b=b?;
  let mut root=std::slice::from_raw_parts(b.GetBufferPointer().cast::<u8>(),b.GetBufferSize()).to_vec();
  root.extend(places);
  Some(name("compute",&root,&[&t.dxil],""))
 }
}
fn main(){
 larp_shader::emit::set_view_heap_limit(999999);
 larp_shader::emit::set_view_title_limit(606782);
 larp_shader::emit::set_host_max_wave(32);
 larp_shader::emit::set_host_nvidia(true);
 let catalog=fs::read_to_string("metadata/catalog.tsv").unwrap();
 let mut ids=HashMap::new();
 for l in catalog.lines(){
  let mut w=l.split_ascii_whitespace();
  let k=w.next().unwrap();
  if w.next()==Some("C"){ids.insert(w.next().unwrap(),k);}
 }
 let hist=fs::read_to_string("metadata/later-seed.txt").unwrap();
 let votes:HashSet<_>=hist.lines().collect();
 let files=fs::read_to_string("metadata/blob-names.txt").unwrap();
 let blobs:HashSet<_>=files.lines().collect();
 let cache=Path::new("C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2/cache");
 let input=fs::read(cache.join("pipelines/created-shaders.bin")).unwrap();
 assert_eq!(&input[..8],b"VICPSHD1");
 let mut data=&input[8..];
 let mut found=0;let mut n=0;let mut matched=0;let mut voted=0;
 let mut out=String::from("blob,key,shader,seeded\\n");
 while data.len()>4{
   let len=u32::from_le_bytes(data[..4].try_into().unwrap()) as usize;
   let container=&data[4..4+len];
   data=&data[4+len..];
   let src=blake3::hash(container).to_hex();
   let Some(&k)=ids.get(&src[..16]) else{continue;};
   n+=1;
   let mut h=blake3::Hasher::new();
   h.update(b"shader.dxil\\0");h.update(&2u32.to_le_bytes());
   h.update(build());h.update(&[1,u8::from(larp_shader::emit::differs_by_diagnostics(container))]);
   h.update(&larp_shader::emit::rules_for(container));h.update(container);
   let hex=h.finalize().to_hex();
   let Ok(file)=fs::read(cache.join("shaders").join(&hex[..2]).join(&hex[2..])) else{continue;};
   let Some(t)=decode(&file) else{continue;};
   found+=1;
   for stores in [true,false]{
     if let Some(b)=predicted(&t,stores) && blobs.contains(b.as_str()) {
       let v=votes.contains(k);
       out+=&format!("{b},{k},{},{v}\\n",&src[..16]);
       matched+=1;voted+=usize::from(v);
       break;
     }
   }
 }
 println!("catalog={} containers={n} cached_metadata={found} matches={matched} votes={voted}",ids.len());
 fs::write("evidence/compute-join.csv",out).unwrap();
}
'''
assert not any(x in gen for x in ['D3D12CreateDevice','CreateRootSignature','CreateComputePipelineState','emit::translate(','host::host()','get_or_convert('])
(here/'identity.rs').write_bytes(gen.encode())
cache=Path('C:/Sant-VI-dev/comparativo-20261210/vodka-0.5.2/cache/pipelines/blobs')
(here/'metadata/blob-names.txt').write_text(''.join(x.parent.name+x.name+'\n' for x in sorted(cache.glob('??/'+'?'*30))))

