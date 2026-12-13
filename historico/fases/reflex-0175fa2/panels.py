"""Offline render of the actual Sant widgets. Fixture rows only, no live menu or input."""
from pathlib import Path
import json, re, shutil, subprocess
home=Path(__file__).resolve().parent
src=home.parent/'fase3-20261212/p0/crates'
g=src/'larp-gpu/src'
stage=home/'temp/panel'
stage.mkdir(exist_ok=True)
def rd(p):return p.read_text(encoding='utf8')
def put(p,t):p.write_text(t,encoding='utf8')
for p in [g/'overlay/font.rs',g/'overlay/sant.rs',*(g/'overlay/sant').glob('*.rs')]:
 d=stage/p.relative_to(g)
 d.parent.mkdir(exist_ok=True,parents=True);shutil.copyfile(p,d)
s=rd(g/'overlay.rs').splitlines()
assert 'mod font;' in s[17] and 'pub mod perf;' in s[19] and 'pub(crate) struct Picture' in s[546]
put(stage/'overlay.rs','\n'.join(s[17:19]+s[20:459]+s[545:551])+'''
pub fn pixels(p:&Panel,w:u32,h:u32)->Vec<[u8;3]> {
 let look=sant::fit(p,w,h,1.,6).unwrap();
 let img=sant::raster(p,look);
 assert!(img.width<=w && img.height<=h); img.pixels
}
''')
menu=src/'larp-hle/src/settings/menu.rs'
shutil.copyfile(menu.parent/'menu/view.rs',stage/'view.rs')
labels=re.findall(r'^\s*\w+ => "([^"]+)",',rd(g/'framewarp/gate.rs'),re.M)
assert len(labels)==20 and 'Aplicado' in labels and 'Desligado' in labels
assert 'LARP_FRAME_WARP' in rd(src/'larp-game/src/settings.rs')
assert 'o.def.key=="frame_warp"' in rd(menu) and 'Aplicados {applied} · Falhas {failed}' in rd(menu)
about=re.search(r'"frame_warp" => "(Rotação[^"]+)"',rd(menu))[1]
put(stage/'panels.rs','''#![allow(dead_code)]
extern crate self as larp_gpu;
mod overlay;
mod view;
use overlay::*;
fn main(){
 let phases=PHASES;
 for (w,h) in [(1920,1080),(1280,720),(800,450)] {
  let mut hashes=std::collections::HashSet::new();
  for phase in phases {
   let status=format!("{phase} · Aplicados 12 · Falhas 0");
   let options=(0..10).map(|i|view::OptionRow{label:if i==8{"Reflex 2 Frame Warp"}else{"Opção"}.into(),value:"1".into(),timing:"Ambiente",tone:Tone::Fixed}).collect();
   let p=view::panel(view::View{page:0,banner:"Imagem",first:0,selected:8,total:18,options,detail:view::Detail{about:ABOUT,effect:"Valor fixado no ambiente: LARP_FRAME_WARP=1. O arquivo não tem efeito nesta opção.".into(),status:status.clone()},mode:view::Mode::Browse,action:"Editar"});
   assert_eq!(p.rows[11].spans[3].text,status);
   let img=overlay::pixels(&p,w,h);
   assert!(!img.is_empty());
   use std::hash::{Hash,Hasher};
   let mut hasher=std::collections::hash_map::DefaultHasher::new();
   img.hash(&mut hasher);assert!(hashes.insert(hasher.finish()),"duplicate image {phase}");
  }
  println!("F10 {w}x{h} distinct_status_rasters={}",hashes.len());
 }
}
'''.replace('PHASES',json.dumps(labels,ensure_ascii=False)).replace('ABOUT',json.dumps(about,ensure_ascii=False)))
subprocess.run(['rustc','--edition=2024','panels.rs','-o','panels.exe'],cwd=stage,check=True)
subprocess.run([stage/'panels.exe'],cwd=stage,check=True)

