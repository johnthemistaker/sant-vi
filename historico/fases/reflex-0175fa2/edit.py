from pathlib import Path
import shutil
src=Path('S:/Sant-VI-dev/fase3-20261212/p0/crates')
gpu=src/'larp-gpu/src'
(gpu/'framewarp').mkdir(exist_ok=True)
shutil.copyfile('gate.rs',gpu/'framewarp/gate.rs')
def load(f):
 global p,s
 p=gpu/f;s=p.read_text(encoding='utf8')
def x(a,b,n=1):
 global s
 assert a in s,a
 s=s.replace(a,b,n)
def cut(a,b,replacement=''):
 global s
 i=s.index(a);j=s.index(b,i);s=s[:i]+replacement+s[j:]
def save():p.write_text(s,encoding='utf8')
load('framewarp.rs')
x('budget and an orbit inferred from recent camera positions. Keep UI unwarped.', 'budget. Only rotate the view. Keep UI unwarped.')
x('use std::path::{Path, PathBuf};','use std::path::PathBuf;\nuse std::sync::Arc;\nmod gate;\nuse gate::Phase;')
x('static WITH_FG: AtomicBool = AtomicBool::new(false);','static SESSION: AtomicU64 = AtomicU64::new(1);')
for flag in ('VEHICLE','FIRST_PERSON'):
 x(flag+'.store(on, Ordering::Relaxed);','if '+flag+'.swap(on, Ordering::AcqRel)!=on { GENERATION.fetch_add(1,Ordering::AcqRel); }')
cut('/// Live telemetry counters','/// Initializes optional')
cut('        if let Ok(v) = std::env::var("LARP_FRAME_WARP_WITH_FG")','        if let Ok(v) = std::env::var("LARP_FRAME_WARP_MAX_DEG")')
x('deg.clamp(0.5, 15.0)','deg.clamp(0.5, 1.9)')
x('/// Selected only by the manual frame_warp entry in settings.ini.','/// Selected by the private profile or the in-game menu.')
cut('        if mode == Mode::Off {','    }\n}\n\n/// Current Frame Warp','''        SESSION.fetch_add(1,Ordering::AcqRel);
        gate::mark(if mode==Mode::Off {Phase::Off} else {Phase::Requested});
''')
cut('    active()\n}\n\n/// Whether Frame Warp','// ============================================================================','''    active() && gate::check()==Phase::Requested && !BLOCKED.load(Ordering::Acquire)
}

static BLOCKED:AtomicBool=AtomicBool::new(false);
pub(crate) fn probe(map:crate::dlss::Map){gate::probe(map)}
pub(crate) fn metrics()->(String,u64,u64,u64,f64,f64){
    let st=gate::snapshot();
    (status(),st.evaluated,st.presented,st.failures,st.age,st.degrees)
}
pub fn status()->String{
    if !active(){return Phase::Off.label().into()}
    let st=gate::snapshot();
    let p=gate::check();
    if p==Phase::Requested||p==Phase::Menu && BLOCKED.load(Ordering::Acquire){st.phase.label().into()}else{p.label().into()}
}
pub(crate) fn admit_present(fg:bool)->bool{
    if !active(){return false}
    if BLOCKED.load(Ordering::Acquire){return false}
    let p=if fg{Phase::Fg}else{gate::check()};
    if p!=Phase::Requested{gate::mark(p);return false}
    true
}
pub(crate) fn no_input(){gate::mark(Phase::Input);}
pub(crate) fn composed(frame:u64,ok:bool){
    gate::finish(frame,ok);
    if !ok {GENERATION.fetch_add(1,Ordering::AcqRel);}
}
fn fail(p:Phase){
    BLOCKED.store(true,Ordering::Release);
    gate::mark(p);
    tracing::warn!(reason=?p,"Sant Reflex 2 unavailable; native presentation retained");
}

''')
x('SESSION.fetch_add(1,Ordering::AcqRel);','SESSION.fetch_add(1,Ordering::AcqRel);\n        BLOCKED.store(false,Ordering::Release);')
cut('/// Searches standard','/// Directory containing','''// The private launcher must attest the licensed, local DLL. Never search
// unrelated game directories or treat presence as feature availability.
fn discovery()->&'static (Option<PathBuf>,Phase){
    static FILE:OnceLock<(Option<PathBuf>,Phase)>=OnceLock::new();
    FILE.get_or_init(||{
        let Some(p)=std::env::current_exe().ok().and_then(|p|Some(p.parent()?.join("latewarp/nvngx_latewarp.dll"))) else{return (None,Phase::Missing)};
        if !p.is_file(){return (None,Phase::Missing)}
        let Ok(pin)=std::env::var("LARP_FRAME_WARP_DLL_BLAKE3") else{return (None,Phase::Unverified)};
        let mut h=blake3::Hasher::new();
        if std::fs::File::open(&p).and_then(|f|h.update_reader(f).map(|_|())).is_err()||h.finalize().to_hex().as_str()!=pin{return (None,Phase::Unverified)}
        (Some(p),Phase::Requested)
    })
}
pub fn latewarp_dll_path()->Option<PathBuf>{discovery().0.clone()}

''')
x('if !crate::dlss::succeeded(r) || params.is_null()','if r!=1 || params.is_null()')
x('        tracing::info!(\n            dll =','''        let abi=crate::dlss::Map{params,layout:ngx.layout};
        abi.set_i32(c"sant.latewarp.signed",-71);
        if abi.get_i32(c"sant.latewarp.signed")!=Some(-71){
            // SAFETY: this private map has not been used by a feature.
            unsafe{(ngx.destroy)(params)};
            fail(Phase::Abi);
            return None;
        }
        tracing::info!(
            dll =''')
x('NVIDIA Reflex 2 NGX backend initialized (feature 15, 4-matrix gather path)','parameter map allocated, feature not created')
x('        depth_inverted: bool,\n        target:', '        depth_inverted: bool,\n        jitter: [f32;2],\n        target:')
cut('        if self.handle.is_null() || self.width','            map.set_u32(c"Latewarp.Output.Width"','''        if !self.handle.is_null() && [self.width,self.height]!=out_size {return false}
        if self.handle.is_null() {
''')
x('if !crate::dlss::succeeded(r) || handle.is_null()', 'if r!=1 || handle.is_null()')
cut('        // Populate the 4','        map.set_resource(c"Latewarp.HudlessColor"', '''        // Change handedness in both factors, leaving world-to-clip invariant.
        self.mats=late_matrices(target,rendered);
        map.set_f32(c"Jitter.Offset.X",jitter[0]);
        map.set_f32(c"Jitter.Offset.Y",jitter[1]);

''')
x('if !crate::dlss::succeeded(r) {','if r!=1 {')
cut('// 4. GPU Timestamp','/// Inputs captured', '''// 4. Frame Warp Engine. No unfenced reads of GPU timestamps.
fn late_matrices(target:&View,rendered:&View)->[[f32;16];4]{
    let convert=|v:&View|{
        let mut world=v.from_world;
        let mut clip=v.to_clip;
        for row in &mut world {row[2]= -row[2];}
        for n in &mut clip[2]{*n= -*n;}
        (to_f32_16(&world),to_f32_16(&clip))
    };
    let (a,b)=convert(target);let(c,d)=convert(rendered);[a,b,c,d]
}

// Only protect the component of an ongoing pan. Reversals, cuts and
// discarded frames cannot drag the camera towards a stale orientation.
fn monotone(step:[f64;2],old:[f64;2],mut next:[f64;2],limit:f64)->[f64;2]{
    let dot=|a:[f64;2],b:[f64;2]|a[0]*b[0]+a[1]*b[1];
    let len=dot(step,step).sqrt();
    if len>1e-6 && dot(step,old)>0. && dot(step,next)>=0. {
        let unit=step.map(|x|x/len);
        let missing=dot(unit,old)-len-dot(unit,next);
        if missing>0. {for i in 0..2{next[i]+=unit[i]*missing;}}
    }
    radial_clamp(next,limit)
}

''')
x('    pub(crate) depth_size: [u32; 2],','''    pub(crate) depth_size: [u32; 2],
    pub(crate) jitter:[f32;2],
    pub(crate) keep:Arc<crate::dlssfg::InputCopies>,''')
cut('    ngx: Option<NgxLatewarpState>,','    output: Option','''    ngx: Option<Arc<Mutex<NgxLatewarpState>>>,
    session:u64,
    last:Option<(View,ConsumedInput,[f64;2])>,
''')
cut('    timer: Option<GpuTimer>,','}\n\n// SAFETY: Accessed strictly under \u0060ENGINE\u0060 mutex.')
x('            ngx_tried: false,','            session:SESSION.load(Ordering::Acquire),last:None,')
cut('            timer: None,','        }\n    }\n\n    fn ensure_output')
cut('    fn before_resize(&mut self) {','fn engine()', '''}

''')
cut('pub(crate) fn before_resize() {','fn uav_compatible_format','''pub(crate) fn before_resize(){
    GENERATION.fetch_add(1,Ordering::AcqRel);
    SESSION.fetch_add(1,Ordering::AcqRel);
    BLOCKED.store(false,Ordering::Release);
    let prior=std::mem::replace(&mut *engine().lock().unwrap_or_else(|e|e.into_inner()),FrameWarpEngine::new());
    drop(prior);
    if active(){gate::mark(Phase::Requested);}
}

''')
x('    list: &ID3D12GraphicsCommandList,\n    hudless_tex:', '    copy: &crate::host::HostList,\n    hudless_tex:')
cut('    fg_active: bool,','    let now = now_ns();',''') -> Option<ID3D12Resource> {
    let list=&copy.list;
    if !admit_present(false){return None}
    let session=SESSION.load(Ordering::Acquire);
    // SAFETY: both references belong to this copy list's frame.
    let (color,depth)=unsafe{(hudless_tex.GetDesc(),inputs.depth.GetDesc())};
    if out_size.contains(&0)||inputs.depth_size.contains(&0)||color.Width!=out_size[0] as u64||color.Height!=out_size[1]
       ||color.SampleDesc.Count!=1||depth.SampleDesc.Count!=1||depth.Width<(inputs.depth_size[0] as u64)||depth.Height<inputs.depth_size[1]
       ||!inputs.jitter.iter().all(|v|v.is_finite()) {gate::mark(Phase::Input);return None}
''')
x('    TRUSTED_NOW.store(pred.trusted, Ordering::Relaxed);','''    let mut eng=engine().lock().unwrap_or_else(|e|e.into_inner());
    if session!=SESSION.load(Ordering::Acquire)|| !active() {return None}
    if eng.session!=session || (eng.output.is_some()&&(eng.out_size!=out_size||eng.out_fmt!=color_fmt)){
        *eng=FrameWarpEngine::new();
    }
    if inputs.reset||c.generation!=GENERATION.load(Ordering::Acquire)||now.saturating_sub(c.frame_ns)>100_000_000||look_locked(){
        eng.last=None;gate::mark(Phase::Cut);return None;
    }
    if !pred.trusted{eng.last=None;gate::mark(Phase::Calibrating);return None}
    let mut pred=pred;
    if let Some((last,watermark,angle))=eng.last.take()
        && c.compatible(watermark) && c.frame_ns>watermark.frame_ns && c.frame_ns-watermark.frame_ns<100_000_000 {
        let (x,y,_)=observed_camera_delta(&last,&inputs.view);
        pred.turn=monotone([x,y],angle,pred.turn,pred.limit);
    }''')
x('Prediction { turn: self.correction, radius:', 'Prediction { limit, turn: self.correction, radius:')
x('struct Prediction {','struct Prediction {\\n    limit:f64,'.replace('\\n','\n'))
cut('    LAST_AGE_MS_X10.store','    if TRACE.load')
cut('    if turn_deg < 0.02 {','    let src_needs_barrier', '''    if !turn_deg.is_finite()||turn_deg<0.02||age_ms>=100.0 {gate::mark(Phase::Idle);return None}
    let target_view=orbit_view(&inputs.view,dyaw,dpitch,0.);
    if !late_matrices(&target_view,&inputs.view).iter().flatten().all(|x|x.is_finite()){
        gate::mark(Phase::Input);return None;
    }
    if eng.ngx.is_none(){
        let Some(feature)=NgxLatewarpState::new() else{if !BLOCKED.load(Ordering::Acquire){fail(Phase::Init)}return None};
        eng.ngx=Some(Arc::new(Mutex::new(feature)));
    }
    if !eng.ensure_output(&host.device,out_size,color_fmt){fail(Phase::Output);return None}
    let output=eng.output.as_ref()?.clone();
    let feature=eng.ngx.as_ref()?.clone();
    // Keep the pool lease itself. A COM clone alone permits early slot reuse.
    // Feature, parameters and output survive errors and generation changes.
    copy.hold(Box::new((feature.clone(),output.clone(),inputs.keep.clone(),hudless_tex.clone())));
''')
cut('        if time_this && let Some(ref timer)', '        ngx.evaluate(','''    }
    let mut ngx=feature.lock().unwrap_or_else(|e|e.into_inner());
    let ok=
''')
x('            inputs.depth_inverted,\n            &target_view,','            inputs.depth_inverted,\n            inputs.jitter,\n            &target_view,')
x('        )\n    });\n\n    // SAFETY: restore states','        );\n\n    // SAFETY: restore states')
cut('        if time_this && let Some(ref mut timer)','        let mut post')
cut('    if !ok {\n        SKIPPED_FRAMES','    Some(output)', '''    if !ok{
        fail(if ngx.handle.is_null(){Phase::Create}else{Phase::Evaluate});return None
    }
    gate::evaluated(age_ms,turn_deg);
    if c.generation!=GENERATION.load(Ordering::Acquire)||!active()||look_locked(){gate::mark(Phase::Cut);return None}
    eng.last=Some((inputs.view,c,pred.turn));
''')
save()
