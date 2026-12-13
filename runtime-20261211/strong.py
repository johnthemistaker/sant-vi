from pathlib import Path
base=Path('src/crates/larp-gpu/src')
def edit(file,fn):
 p=base/file;s=p.read_text(encoding='utf8');q=fn(s);assert s!=q;p.write_bytes(q.encode())
edit('host/table_page.rs',lambda s:s.replace('data: Box<[u32; 256]>','data: Vec<u32>').replace('data: Box::new([0; 256])','data: vec![0; 256]'))
edit('heaps.rs',lambda s:s.replace('mod replay;','pub(crate) mod replay;'))
edit('heaps/replay.rs',lambda s:s.replace('fn tile_map(', 'pub(crate) fn tile_map('))
edit('rt/gpu_test.rs',lambda s:s+'\n#[path="residency.rs"]\nmod residency;\n')
def strengthen(s):
 a=s.index('    uint hash=0;');b=s.index('\n}',a)
 s=s[:a]+'''    for(uint j=0;j<item.y;++j)output.Store(i*64u+j*4u,pages.Load(item.x+j*4u));'''+s[b:]
 s=s.replace('            bytes,\n            D3D12_HEAP_TYPE_DEFAULT','            bytes * 16,\n            D3D12_HEAP_TYPE_DEFAULT',1).replace('            bytes,\n            D3D12_HEAP_TYPE_READBACK','            bytes * 16,\n            D3D12_HEAP_TYPE_READBACK',1)
 s=s.replace('    expected: Vec<u32>,','').replace('        let mut expected = Vec::new();','').replace('            expected.push(w[..len].iter().fold(0u32, |a, x| a.wrapping_mul(31) ^ x));','').replace('            expected,','')
 s=s.replace('                std::ptr::copy_nonoverlapping(w.as_ptr(), ptr, *n as usize);','''                // Every arm and iteration changes the words, detecting stale copies.
                let fresh=w.map(|v|v^(epoch as u32).wrapping_mul(0x85ebca6b));
                std::ptr::copy_nonoverlapping(fresh.as_ptr(), ptr, *n as usize);''')
 s=s.replace('    fn check(&self) {','    fn check(&self,epoch:u64) {')
 s=s.replace('''            let data = std::slice::from_raw_parts(ptr.cast::<u32>(), WORDS);
            assert_eq!(data, self.expected);''','''            let data = std::slice::from_raw_parts(ptr.cast::<u32>(), WORDS*16);
            for (row,(n,w)) in data.chunks_exact(16).zip(&self.words) {
                let fresh=w.map(|v|v^(epoch as u32).wrapping_mul(0x85ebca6b));
                assert_eq!(&row[..*n as usize],&fresh[..*n as usize]);
            }''')
 s=s.replace('t.check();','t.check(k*6+i);')
 return s
edit('rt/composed.rs',strengthen)

