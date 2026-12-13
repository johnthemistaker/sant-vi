exec(open('edit.py',encoding='utf8').read().split("shutil.copyfile")[0]+open('edit.py',encoding='utf8').read().split("gate.rs')\n",1)[1].split("load('framewarp.rs')")[0])
load('framewarp.rs')
x('applied = ?pred.turn','candidate = ?pred.turn')
x('        gate::mark(if mode==Mode::Off','''        if mode==Mode::Off {
            // In-flight copies independently own a strong reference.
            let retired=std::mem::replace(&mut *engine().lock().unwrap_or_else(|e|e.into_inner()),FrameWarpEngine::new());
            drop(retired);
        }
        gate::mark(if mode==Mode::Off''')
x('pub(crate) fn no_input(){gate::mark(Phase::Input);}', '''pub(crate) fn no_input(){
    GENERATION.fetch_add(1,Ordering::AcqRel);
    gate::mark(Phase::Input);
}''')
x('if p!=Phase::Requested{gate::mark(p);return false}', 'if p!=Phase::Requested{if p==Phase::Fg{GENERATION.fetch_add(1,Ordering::AcqRel);}gate::mark(p);return false}')
x('if !self.handle.is_null() && [self.width,self.height]!=out_size {return false}', 'if !self.handle.is_null() && [self.width,self.height]!=out_size {return false}')
x('    let mut pred=pred;','''    if pred.age_ms>=100.0 || (!pred.newer && c.mouse_ts==0 && c.stick_ts==0) {
        eng.last=None;gate::mark(Phase::Input);return None;
    }
    let mut pred=pred;''')
x('if !turn_deg.is_finite()||turn_deg<0.02||age_ms>=100.0','if !turn_deg.is_finite()||turn_deg<0.02')
x('    let mut ngx=feature.lock()', '    let mut ngx=feature.lock()')
x('        fail(if ngx.handle.is_null(){Phase::Create}else{Phase::Evaluate});return None','        fail(failure_phase(!ngx.handle.is_null()));return None')
x('// 4. Frame Warp Engine.','''fn failure_phase(created:bool)->Phase {
    if created { Phase::Evaluate } else { Phase::Create }
}

fn in_flight<T:Clone,U:Clone,V:Clone,W:Clone>(feature:&T,out:&U,lease:&V,scene:&W)->(T,U,V,W){
    (feature.clone(),out.clone(),lease.clone(),scene.clone())
}

// 4. Frame Warp Engine.''')
x('copy.hold(Box::new((feature.clone(),output.clone(),inputs.keep.clone(),hudless_tex.clone())));','copy.hold(Box::new(in_flight(&feature,&output,&inputs.keep,hudless_tex)));')
x('        let retained=lease.clone();','''        assert_eq!(failure_phase(false),Phase::Create);
        assert_eq!(failure_phase(true),Phase::Evaluate);
        let first=Arc::new(1);
        let retained=in_flight(&first,&lease,&lease,&lease);
        let second=in_flight(&first,&lease,&lease,&lease);
        let old=Arc::downgrade(&first);
        drop(first);
        drop(second);
        assert!(old.upgrade().is_some());''')
x('        drop(retained);\n        assert!(retired','        drop(retained);\n        assert!(old.upgrade().is_none());\n        assert!(retired')
x('    fn reflex_rotation_keeps_position_and_clip_coordinates() {','''    fn reflex_cut_and_control_change_do_not_apply_stale_prediction(){
        let v=test_view([0.;3],0.,0.);
        let mut t=PoseTracker::new();
        let c=ConsumedInput{frame_ns:10_000_000,generation:1,..Default::default()};
        t.predict(&v,c,c.frame_ns,0,false);
        for (step,first,vehicle,cut) in [(1,true,false,false),(2,true,true,false),(3,true,true,true)]{
            let next=ConsumedInput{frame_ns:c.frame_ns+step*20_000_000,first,vehicle,..c};
            t.correction=[0.011,0.];
            let p=t.predict(&v,next,next.frame_ns,0,cut);
            assert!(!p.trusted);assert_eq!(p.turn,[0.;2]);
        }
    }
    #[test]
    fn reflex_rotation_keeps_position_and_clip_coordinates() {''')
save()
load('host.rs')
cut('    /// Graphics queue timestamp frequency in Hz for GPU timing passes','    fn presenter(')
save()
load('overlay/perf.rs')
x('Aval. / exib. / falhas','Aval. / Present / falhas')
save()
load('../../larp-hle/src/settings/menu.rs')
x('    let status = if s.manager.is_none() && selected.is_some_and','''    let status = if selected.is_some_and(|o|o.def.key=="frame_warp") {
        let (phase,_,applied,failed,_,_)=larp_gpu::framewarp::metrics();
        format!("{phase} · Aplicados {applied} · Falhas {failed}")
    } else if s.manager.is_none() && selected.is_some_and''')
save()
load('framewarp.rs')
x('pub(crate) fn metrics()', 'pub fn metrics()')
save()
