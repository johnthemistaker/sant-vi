from pathlib import Path
base=Path('src/crates/larp-gpu/src')
f=base/'rt/gpu_test.rs'
s=f.read_text(encoding='utf8').replace('fn case(dev:', 'fn case(dev:')
s=s.replace('    let mut oracle = None;', '''    let poison = resource(&dev.d,bytes,D3D12_HEAP_TYPE_DEFAULT,D3D12_RESOURCE_STATE_COPY_SOURCE);
    let mut oracle = None;''')
s=s.replace('            let tick = Instant::now();','''            // Never let a missing reader dispatch inherit the previous arm's result.
            unsafe {
                dev.list.ResourceBarrier(&[transition(&result,D3D12_RESOURCE_STATE_UNORDERED_ACCESS,D3D12_RESOURCE_STATE_COPY_DEST)]);
                dev.list.CopyResource(&result,&poison);
                dev.list.ResourceBarrier(&[transition(&result,D3D12_RESOURCE_STATE_COPY_DEST,D3D12_RESOURCE_STATE_UNORDERED_ACCESS)]);
            }
            let tick = Instant::now();''')
s=s.replace('case(&mut dev, "dense"', '''for n in [256,512,1024,2048] {
        case(&mut dev,&format!("geo{n}"),512,n,n*5/8,false,16);
    }
    case(&mut dev, "dense"''')
s=s.replace('let requests = if check {','let requests = if label == "all" { total } else if check {')
s=s.replace('    case(&mut dev, "large",','    case(&mut dev, "all", 64, 4096, 2500, false, 12);\n    case(&mut dev, "large",')
s+='\n#[path="composed.rs"]\nmod composed;\n'
f.write_bytes(s.encode())
f=base/'host/table_page.rs';s=f.read_text(encoding='utf8').replace('pub(super) fn grant','pub(crate) fn grant');f.write_bytes(s.encode())
f=base/'shader_replace.rs'
s=f.read_text(encoding='utf8')+'''
#[cfg(test)]
#[test]
#[ignore="checks package files without opening the host"]
fn indexed_package() {
    let path=std::path::PathBuf::from(std::env::var_os("SANT_READER_DIR").unwrap());
    let mut files=read(&path).unwrap();
    assert!(compatible_readers(&files));
    let key=(ReplacementHash(0x6d7fe7745ab9c6d8),"compute");
    let mut saved=files.remove(&key).unwrap();
    assert!(!compatible_readers(&files));
    saved.bytes[5]^=1;
    files.insert(key,saved);
    assert!(!compatible_readers(&files));
    let stock=std::path::PathBuf::from(std::env::var_os("SANT_STOCK_READERS").unwrap());
    assert!(!compatible_readers(&read(&stock).unwrap()));
}
'''
f.write_bytes(s.encode())

