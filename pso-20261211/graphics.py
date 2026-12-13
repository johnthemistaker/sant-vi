"""CPU-only join of an existing hint's graphics states to historical blob names.
Only hashes data already cached. No missing translations or replacements made."""
from identity import gen,section,here,host
code=section(gen,'fn predicted(', 'fn main()')
code=code.replace('fn predicted(t:&HostShader,stores:bool)', 'fn graphics(first:&HostShader,pixel:Option<&HostShader>,mesh:bool,has_inputs:bool,stores:bool,state:&str)')
code=code.replace(' let visibility=D3D12_SHADER_VISIBILITY_ALL;', ''' let mut stages=vec![(first,if mesh{D3D12_SHADER_VISIBILITY_MESH}else{D3D12_SHADER_VISIBILITY_VERTEX})];
 if let Some(ps)=pixel{stages.push((ps,D3D12_SHADER_VISIBILITY_PIXEL));}
 let mut shared_sys_srvs:Vec<(u8,u32)>=Vec::new();
 let both_use_sys_srv=|s|stages.len()==2 && stages.iter().all(|(shader,_)|shader.root_srvs.contains(&s)) && matches!(s,larp_shader::emit::SLOT_SHIFTS|larp_shader::emit::SLOT_STRIDES|larp_shader::emit::SLOT_MEMORY);
 for &(t,visibility) in &stages {''')
code=code.replace('                    let desc_flags',section(host,'                    if kind == D3D12_ROOT_PARAMETER_TYPE_SRV && both_use_sys_srv(slot) {','                    let desc_flags')+'                    let desc_flags')
code=code.replace('let flags=root_flags(true,false,false,false,true);','}\nlet flags=root_flags(false,mesh,pixel.is_some(),has_inputs,true);')
code=code.replace('Some(name("compute",&root,&[&t.dxil],""))','''Some(name(if mesh{"mesh triangles"}else{"graphics"},&root,&[&first.dxil,pixel.map_or(&[],|s|s.dxil.as_slice())],state))''')
gen=gen[:gen.index('fn predicted(')]+code+gen[gen.index('fn main()'):]
gen=gen[:gen.index(' let catalog=')]+gen[gen.index(' let hist='):]
gen=gen.replace(' let cache=Path::new',r''' let states=fs::read_to_string("metadata/states.tsv").unwrap();
 let mut ids=HashSet::new();
 let mut records=vec![];
 for line in states.lines(){
   let mut it=line.split('\t');
   let k=it.next().unwrap();
   if !votes.contains(k){continue}
   let mut mesh=false;let mut first=None;let mut pixel=None;
   for item in it.next().unwrap().split(','){
       let Some((s,h))=item.split_once(':') else{continue};
       match s{"vertex"=>first=Some(h),"mesh"=>{mesh=true;first=Some(h)},"pixel"=>pixel=Some(h),_=>continue}
       ids.insert(h);
   }
   if let Some(h)=first{records.push((k,h,pixel,mesh,it.next().unwrap()));}
 }
 let mut programs=HashMap::new();
 let cache=Path::new''')
gen=gen.replace('let Some(&k)=ids.get(&src[..16]) else{continue;};','if !ids.contains(&src[..16]) {continue;}')
gen=gen[:gen.index('   for stores in [true,false]')]+r'''   programs.insert(src[..16].to_string(),t);
 }
 let mut ready=0;
 for (k,h,ps,mesh,state) in records{
   let Some(first)=programs.get(h) else{continue};
   let pixel=match ps{Some(p)=>{let Some(t)=programs.get(p) else{continue};Some(t)},None=>None};
   ready+=1;
   'found:for stores in [true,false]{
     for inputs in [false,true] {
       if mesh && inputs {continue;}
       if let Some(b)=graphics(first,pixel,mesh,inputs,stores,state) && blobs.contains(b.as_str()) {
           out+=&format!("{b},{k},{h},true\n");
           matched+=1; break 'found;
       }
     }
   }
 }
 println!("programs={} containers={n} cached_metadata={found} desc={ready} matches={matched}",ids.len());
 fs::write("evidence/graphics-join.csv",out).unwrap();
}
'''
gen=gen.replace('let mut voted=0;','')
assert not any(x in gen for x in ['D3D12CreateDevice','CreateRootSignature','CreateComputePipelineState','emit::translate(','host::host()','get_or_convert('])
(here/'graphics.rs').write_bytes(gen.encode())

