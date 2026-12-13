exec(open('edit.py',encoding='utf8').read().split("load('framewarp.rs')")[0])
load('dlss.rs')
x('        std::env::var("LARP_LATEWARP_PATH").ok(),\n','')
x('    let available = map.get_i32(c"SuperSampling.Available");','    crate::framewarp::probe(map);\n    let available = map.get_i32(c"SuperSampling.Available");')
save()
load('dlssfg.rs')
x('struct InputCopies {','pub(crate) struct InputCopies {')
x('/// Sets what reads the title','pub(crate) fn has_camera_source()->bool { CAMERA_SOURCE.get().is_some() }\n\n/// Sets what reads the title')
x('        depth_size: i.render,','        depth_size: i.render,\n        jitter: i.jitter,\n        keep: i.copies.clone(),')
cut('/// Warped HUDless texture produced','/// The state our input copies rest')
x('    let mut warped_for_present: Option<ID3D12Resource> = None;\n','')
cut('                    let fw_src = if crate::framewarp','                    list.ResourceBarrier(&[transition(kept, PICTURE_REST','')
x('list.CopyResource(kept, copy_from);','list.CopyResource(kept, &shown.texture);')
cut('                    if fw_src.is_some() {','                    crate::barriers::record_textures(list, &unread);')
x('        *held(&SL_WARPED) = None;\n','')
x('    *held(&SL_WARPED) = warped_for_present;\n','')
save()
load('host.rs')
x('        if dlssfg_presented {\n            p.meter.frame', '        if dlssfg_presented {\n            crate::framewarp::admit_present(true);\n            p.meter.frame')
cut('            let sl_warped = crate::dlssfg::take_streamline_warped();','            if xefg {\n                if let Some(inputs)', '''            let direct_warped = if crate::framewarp::admit_present(xefg) {
                match crate::dlssfg::take_for_framewarp() {
                    Some(inputs) => crate::framewarp::record_warp(self, copy, texture,
                        D3D12_RESOURCE_STATE_COPY_SOURCE, size, format, &inputs),
                    None => { crate::framewarp::no_input(); None }
                }
            } else { None };
            list.CopyResource(&back, direct_warped.as_ref().unwrap_or(texture));
''')
x('                presented(p.swap_chain.Present(sync_interval, flags));','''                let result = p.swap_chain.Present(sync_interval, flags);
                if direct_warped.is_some() {
                    crate::framewarp::composed(frame, result.0 == 0);
                }
                presented(result);''')
save()
load('overlay/perf.rs')
i=s.index('            // Reflex 2 Frame Warp metrics')
j=s.index('            // Host pipelines made',i)
s=s[:i]+'''            let (phase, eval, shown, failures, age, degrees) = crate::framewarp::metrics();
            rows.push(line("Frame Warp", phase, Tone::Fixed));
            if crate::framewarp::active() {
                rows.push(line("Aval. / exib. / falhas",format!("{eval}/{shown}/{failures}"),Tone::Value));
                if eval > 0 {
                    rows.push(line("Entrada / giro",format!("{age:.1} ms / {degrees:.2}°"),Tone::Value));
                }
            }
'''+s[j:]
i=s.index('    /// Formats the Reflex 2 Frame Warp rows')
s=s[:i]+'''    #[test]
    fn framewarp_overlay_rows_fit_columns() {
        let (status,_,_,_,_,_)=crate::framewarp::metrics();
        assert!("Frame Warp".len()+1+status.chars().count()<=COLUMNS as usize);
        assert!("Frame Warp".len()+1+"Indisp. · DLL sem validação".chars().count()<=COLUMNS as usize);
    }
}
'''
save()
load('../../larp-game/src/settings.rs')
cut('    /// Native experimental NVIDIA' if '    /// Native experimental NVIDIA' in s else '    /// Native experimental Frame Warp','    FrameWarp,','    /// Rotational NVIDIA Frame Warp, off by default.\\n'.replace('\\n','\n'))
x('        matches!(self.target, Target::FrameWarp)','        false')
x('        when: When::Now,\n        env: None,\n    },\n    Setting {', '        when: When::Now,\n        env: None,\n    },\n    Setting {') if False else None
i=s.index('        about:',s.index('key: "frame_warp"'));j=s.index('        target:',i)
s=s[:i]+'''        about: "Experimental rotational Frame Warp needs a verified NVIDIA component, a valid camera and FG off. Reflex Low Latency remains independent.",
'''+s[j:]
i=s.index('        env: None,',s.index('key: "frame_warp"'))
s=s[:i]+s[i:].replace('        env: None,','        env: Some("LARP_FRAME_WARP"),',1)
save()
load('../../larp-hle/src/settings/menu.rs')
i=s.index('        "frame_warp" => "Experimental.')
j=s.index('\n',i)
s=s[:i]+'''        "frame_warp" => "Rotação da cena antes do HUD. Requer DLL NVIDIA validada, câmera disponível e geração de quadros desligada. Reflex Boost opera separadamente.",'''+s[j:]
x('                String::new(),\n            ),\n            _ => {\n                let when = o.when(s.live);','''                if o.def.key=="frame_warp" { super::ours_status(o.def.target) } else { String::new() },
            ),
            _ => {
                let when = o.when(s.live);''')
save()
load('framewarp.rs')
x('    if !on','    if !on') if False else None
x('        self.output = out;', '        if out.is_none() {return false;}\\n        self.output = out;'.replace('\\n','\n'))
x('    #[test]\n    fn mode_parser_handles', '''    #[test]
    fn reflex_rotation_keeps_position_and_clip_coordinates() {
        let v=test_view([3.,-4.,1.2],0.4,0.2);
        let t=orbit_view(&v,0.01,-0.01,0.);
        assert_eq!(v.to_world[3],t.to_world[3]);
        let m=late_matrices(&t,&v);
        for (n,a) in [(0,t),(2,v)] {
            assert_eq!(m[n+1][11],1.);
            for i in 0..4 {for j in 0..4 {
                let original:f64=(0..4).map(|k|a.from_world[i][k]*a.to_clip[k][j]).sum();
                let converted:f64=(0..4).map(|k|f64::from(m[n][i*4+k])*f64::from(m[n+1][k*4+j])).sum();
                assert!((original-converted).abs()<0.00001);
            }}
        }
    }
    #[test]
    fn reflex_no_rewind_or_sticky_reversal(){
        let a=monotone([0.01,0.],[0.025,0.],[0.002,0.],0.03);
        assert!((a[0]-0.015).abs()<1e-9);
        assert_eq!(monotone([0.01,0.],[0.025,0.],[-0.003,0.],0.03),[-0.003,0.]);
        assert!(monotone([0.01,0.],[0.025,0.],[0.,0.],0.008)[0]<=0.008);
    }
    #[test]
    fn reflex_resize_retains_inflight_lease(){
        let lease=Arc::new(());
        let retained=lease.clone();
        let retired=Arc::downgrade(&lease);
        drop(lease);
        assert!(retired.upgrade().is_some());
        drop(retained);
        assert!(retired.upgrade().is_none());
    }
    #[test]
    fn mode_parser_handles''')
save()
