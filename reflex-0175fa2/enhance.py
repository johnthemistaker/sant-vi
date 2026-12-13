from pathlib import Path
g=Path('S:/Sant-VI-dev/fase3-20261212/p0/crates/larp-gpu/src')
p=g/'framewarp/smoke.rs'
s=p.read_text(encoding='utf8').replace('(768, 384, -1.5), (512, 256, 1.5)','(1920,1080,-1.5),(1920,1080,0.75),(768,384,-1.5),(512,256,1.5)')
s=s.replace('v.aspect = 2.;','v.aspect = w as f32 / h as f32;').replace('v.to_clip[1][1] / 2.;','v.to_clip[1][1] / f64::from(v.aspect);')
s=s.replace('            let mut feature = NgxLatewarpState','            let mut feature = NgxLatewarpState')
s=s.replace('            let dst = orbit_view','            let dst = orbit_view')
s=s.replace('            assert_eq!(mark, 0xff0000ff);','''            assert_eq!(mark, 0xff0000ff);
            let loaded=loaded_module().expect("NGX did not expose the Latewarp module");
            println!("MODULE {}",loaded.display());
            assert_eq!(loaded.canonicalize().unwrap(),latewarp_dll_path().unwrap().canonicalize().unwrap());''')
p.write_text(s,encoding='utf8')
p=g/'framewarp.rs';s=p.read_text(encoding='utf8')
i=s.index('pub fn latewarp_dll_path()')
s=s[:i]+'''fn loaded_module()->Option<PathBuf>{
    use std::os::windows::ffi::OsStringExt;
    use windows_sys::Win32::System::LibraryLoader::{GetModuleFileNameW,GetModuleHandleW};
    let name:Vec<u16>="nvngx_latewarp.dll".encode_utf16().chain(Some(0)).collect();
    // SAFETY: the live NGX feature owns the module. Both buffers are valid.
    let handle=unsafe{GetModuleHandleW(name.as_ptr())};
    if handle.is_null(){return None}
    let mut path=vec![0u16;32768];
    let n=unsafe{GetModuleFileNameW(handle,path.as_mut_ptr(),path.len() as u32)}as usize;
    if n==0||n>=path.len(){return None}
    Some(PathBuf::from(std::ffi::OsString::from_wide(&path[..n])))
}
'''+s[i:]
s=s.replace('            self.handle = handle;','''            self.handle = handle;
            let loaded=loaded_module().and_then(|p|p.canonicalize().ok());
            let expected=latewarp_dll_path().and_then(|p|p.canonicalize().ok());
            if loaded.is_none() || loaded!=expected {
                tracing::warn!(?loaded,?expected,"Sant Reflex 2 module mismatch");
                self.failed=true;
                fail(Phase::Unverified);
                return false;
            }
            tracing::info!(?loaded,"Sant Reflex 2 module verified");''')
s=s.replace('        fail(failure_phase(!ngx.handle.is_null()));','        if !BLOCKED.load(Ordering::Acquire){fail(failure_phase(!ngx.handle.is_null()));}')
p.write_text(s,encoding='utf8')
p=g/'overlay/perf.rs'
s=p.read_text(encoding='utf8')
i=s.index('    #[test]\n    fn framewarp_overlay_rows_fit_columns')
s=s[:i]+'''    #[test]
    fn framewarp_full_panel_reserves_status_and_metrics() {
        let panel = |rows: Vec<Row>| Panel { columns:COLUMNS, rows };
        let mut rows=vec![Row{band:Band::Masthead{compact:false},spans:vec![]},
             Row{band:Band::Head,spans:vec![span(0,"30",Tone::Value)]},
             section("Pipelines","10 prontos"),shortcut("F9")];
        let reference=crate::overlay::sant::size(&panel(rows.clone()),&crate::overlay::Look::perf(1.));
        rows.insert(2,line("Frame Warp","Aplicado",Tone::Fixed));
        rows.insert(3,line("Aval. / Present / falhas","1/1/0",Tone::Value));
        rows.insert(4,line("Entrada / giro","6.1 ms / 1.50°",Tone::Value));
        let p=panel(rows);
        let full=crate::overlay::sant::size(&p,&crate::overlay::Look::perf(1.));
        assert_eq!(full.1,reference.1+66);
        for (w,h) in [(1920,1080),(1280,720),(800,450)] {
            let look=crate::overlay::sant::fit(&p,w,h,1.,6).unwrap();
            let img=crate::overlay::sant::raster(&p,look);
            assert!(img.width<=w && img.height<=h);
        }
    }
'''+s[i:]
p.write_text(s,encoding='utf8')
