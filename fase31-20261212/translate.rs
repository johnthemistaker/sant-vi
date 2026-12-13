use larp_shader::emit::*;
fn main() {
 set_host_max_wave(32);
 set_host_nvidia(true);
 set_view_heap_limit(999999);
 set_view_title_limit(606782);
 for name in std::env::args().skip(1) {
  let data=std::fs::read(&name).unwrap();
  let shader=translate(&data).expect("official translator");
  println!("{} wave={} flags={} bytes={}",name,host_max_wave(),host_float_bits(),shader.dxil.len());
  std::fs::write(std::path::Path::new(&name).with_extension("dxil"),shader.dxil).unwrap();
 }
}
