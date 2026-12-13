from pathlib import Path
import shutil
src=Path('S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src')
p=src/'dlss.rs';s=p.read_text(encoding='utf8')
s=s.replace('    let (module, core) = load_core()?;', '''    prepare_device(&host.device)
}

pub(crate) fn prepare_device(device: &windows::Win32::Graphics::Direct3D12::ID3D12Device) -> Result<String,String> {
    let (module, core) = load_core()?;''').replace('            host.device.as_raw(),\n            NGX_VERSION_API,','            device.as_raw(),\n            NGX_VERSION_API,')
p.write_text(s,encoding='utf8')
p=src/'framewarp.rs';s=p.read_text(encoding='utf8').replace('mod gate;','mod gate;\n#[cfg(test)]\nmod smoke;').replace('    fn test_view(pos:', '    pub(super) fn test_view(pos:')
s=s.replace('    FILE.get_or_init(||{','    FILE.get_or_init(||{').replace('if std::fs::File::open(&p).and_then','if pin!="983e318e47b769edb7c51d572ff8b24f6215d02933857f259cb2bb6db1a45628" || std::fs::File::open(&p).and_then')
p.write_text(s,encoding='utf8')
p=src/'framewarp/gate.rs'
p.write_text(p.read_text(encoding='utf8')+'\n#[cfg(test)]\npub(super) fn capability()->Option<Caps>{CAPS.get().copied()}\n',encoding='utf8')
shutil.copyfile('smoke.rs',src/'framewarp/smoke.rs')
