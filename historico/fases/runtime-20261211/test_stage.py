from pathlib import Path
base=Path('src/crates/larp-gpu/src')
f=base/'rt/composed.rs'
s=f.read_text(encoding='utf8')
a=s.index('        let data = resource(');b=s.index('        let ranges = resource(',a)
s=s[:a]+'''        let mut options=D3D12_FEATURE_DATA_D3D12_OPTIONS16::default();
        let supported=unsafe{dev.d.CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS16,(&raw mut options).cast(),size_of_val(&options) as u32)}.is_ok()
            && options.GPUUploadHeapSupported.as_bool();
        let rebar=supported && std::env::var_os("SANT_FORCE_UPLOAD").is_none();
        println!("TABLEHOST rebar={rebar} supported={supported}");
        let data = if rebar {
            resource(&dev.d,ROOM,D3D12_HEAP_TYPE_GPU_UPLOAD,D3D12_RESOURCE_STATE_COMMON)
        }else{
            resource(&dev.d,ROOM,D3D12_HEAP_TYPE_UPLOAD,D3D12_RESOURCE_STATE_GENERIC_READ)
        };
'''+s[b:]
s=s.replace('fn record(&self, dev: &Device, paged: bool, epoch: u64)', 'fn record(&self, dev: &Device, mode: u64, epoch: u64, busy: bool)')
s=s.replace('let cursor = Mutex::new(0u64);','''let cursor = Mutex::new(0u64);
        let paged=mode!=0;
        let staged=mode==2;
        let noise=AtomicU64::new(0);
        let mut mirror=crate::host::table_page::Writes::default();
        // Keep CPU metadata on WB memory, never interleave it with WC stores.
        let mut ranges=Vec::<[u32;2]>::with_capacity(WORDS);''')
s=s.replace('            let id = epoch','''            if staged && i%176==0 { unsafe{mirror.flush()}; }
            if busy && i%2==0{std::hint::black_box(&noise).fetch_add(1,Ordering::Relaxed);}
            let id = epoch''')
s=s.replace('let addr = self.data_ptr + at as usize;','''let mut addr = self.data_ptr + at as usize;
                if staged{addr=unsafe{mirror.reserve(addr,size)};}''')
a=s.index('                (self.ranges_ptr as *mut');b=s.index('        dev.bind(&self.p);',a)
s=s[:a]+'''            }
            ranges.push([offset as u32,*n]);
        }
        if staged {unsafe{mirror.flush()};}
        unsafe{std::ptr::copy_nonoverlapping(ranges.as_ptr(),self.ranges_ptr as *mut [u32;2],WORDS);}
'''+s[b:]
s=s.replace('    for k in 0..=16 {','''    let busy=std::env::var_os("SANT_INTERLEAVE").is_some();
    println!("WORK busy={busy}");
    for k in 0..=18 {''').replace('for i in 0..4 {','for i in 0..6 {').replace('else { 3 - i }) % 4;', 'else { 5 - i }) % 6;')
s=s.replace('let paged = arm & 2 != 0;','let mode=arm/2;')
s=s.replace('t.record(&dev, paged, k * 4 + i)','t.record(&dev, mode, k * 6 + i,busy)')
f.write_bytes(s.encode())

