from pathlib import Path
from shutil import copyfile
import tomllib
dst=Path("launcher-test")
dst.mkdir(exist_ok=True)
(dst/"Cargo.toml").write_text("""[package]
name="launcher-settings-test"
version="0.1.0"
edition="2024"
[lib]
path="../src/launcher/src-tauri/src/settings.rs"
[dependencies]
anyhow="1"
tempfile="3"
serde={version="1",features=["derive"]}
""")
copyfile("src/launcher/src-tauri/Cargo.lock","launcher-test/Cargo.lock")
home=Path('C:/Users/joaop/.cargo/registry')
for name in 'serde serde_core serde_derive tempfile anyhow fastrand getrandom cfg-if once_cell rustix windows-sys windows-link windows-targets windows_x86_64_msvc windows_aarch64_msvc windows_i686_msvc windows_x86_64_gnu windows_aarch64_gnullvm windows_i686_gnu windows_i686_gnullvm windows_x86_64_gnullvm libc proc-macro2 quote syn unicode-ident errno linux-raw-sys bitflags r-efi wasip2 wit-bindgen wasip3'.split():
 sub=(str(len(name)) if len(name)<3 else '3/'+name[0] if len(name)==3 else name[:2]+'/'+name[2:4])+'/'+name
 for pattern in ['index/*/.cache/'+sub,'index/*/config.json','cache/*/'+name+'-[0-9]*.crate']:
  for f in home.glob(pattern):
   dst=Path('launcher-deps/registry')/f.relative_to(home)
   dst.parent.mkdir(exist_ok=True,parents=True)
   if not dst.exists():copyfile(f,dst)
