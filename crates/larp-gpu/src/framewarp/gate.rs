//! Reflex Frame Warp admission and presentation accounting. Never infer
//! successful evaluation from DLL discovery, map allocation or feature creation.
use super::*;
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub(super) enum Phase {
    Off,
    Requested,
    Missing,
    Unverified,
    Driver,
    Unsupported,
    Init,
    Camera,
    Abi,
    Fg,
    Menu,
    Cut,
    Input,
    Calibrating,
    Idle,
    Output,
    Create,
    Evaluate,
    Present,
    Applied,
}
use Phase::*;
impl Phase {
    pub(super) fn label(self) -> &'static str {
        match self {
            Off => "Desligado",
            Requested => "Solicitado",
            Missing => "Indisp. · falta DLL",
            Unverified => "Indisp. · DLL sem validação",
            Driver => "Indisp. · driver",
            Unsupported => "Indisp. · NGX",
            Init => "Indisp. · init NGX",
            Camera => "Indisp. · câmera",
            Abi => "Indisp. · ABI NGX",
            Fg => "Suspenso · FG",
            Menu => "Suspenso · menu",
            Cut => "Suspenso · corte",
            Input => "Suspenso · entrada",
            Calibrating => "Calibrando",
            Idle => "Suspenso · sem giro",
            Output => "Indisp. · textura",
            Create => "Indisp. · criação",
            Evaluate => "Indisp. · avaliação",
            Present => "Suspenso · Present",
            Applied => "Aplicado",
        }
    }
    fn failed(self) -> bool {
        matches!(self, Output | Create | Evaluate | Present)
    }
}
#[derive(Copy, Clone, Debug, Default)]
pub(super) struct Caps {
    pub available: Option<i32>,
    pub old: Option<i32>,
    pub init: Option<i32>,
    pub major: Option<u32>,
    pub minor: Option<u32>,
}
impl Caps {
    pub fn check(self) -> Phase {
        if self.old.is_some_and(|v| v != 0) {
            Driver
        } else if self.init.is_some_and(|n| n != 1) {
            Init
        } else if self.available != Some(1) {
            Unsupported
        } else {
            Requested
        }
    }
}
static CAPS: OnceLock<Caps> = OnceLock::new();
pub(super) fn probe(map: crate::dlss::Map) {
    if latewarp_dll_path().is_none() {
        return;
    }
    let c = Caps {
        available: map.get_i32(c"Latewarp.Available"),
        old: map.get_i32(c"Latewarp.NeedsUpdatedDriver"),
        init: map.get_i32(c"Latewarp.FeatureInitResult"),
        major: map.get_u32(c"Latewarp.MinDriverVersionMajor"),
        minor: map.get_u32(c"Latewarp.MinDriverVersionMinor"),
    };
    tracing::info!(available=?c.available,needs_driver=?c.old,min_major=?c.major,min_minor=?c.minor,init_result=?c.init,"Sant Reflex 2 NGX capabilities");
    let _ = CAPS.set(c);
}
pub(super) fn admission(
    on: bool,
    fg: bool,
    dll: Phase,
    caps: Option<Caps>,
    camera: bool,
    locked: bool,
) -> Phase {
    if !on {
        Off
    } else if fg {
        Fg
    } else if dll != Requested {
        dll
    } else if !camera {
        Camera
    } else if locked {
        Menu
    } else {
        caps.map_or(Unsupported, Caps::check)
    }
}
pub(super) fn check() -> Phase {
    admission(
        active(),
        crate::dlssfg::generated_each() != 0 || crate::xefg::presents(),
        discovery().1,
        CAPS.get().copied(),
        crate::dlssfg::has_camera_source(),
        look_locked(),
    )
}
#[derive(Clone, Copy, Debug)]
pub(super) struct Stats {
    pub phase: Phase,
    pub evaluated: u64,
    pub composed: u64,
    pub presented: u64,
    pub failures: u64,
    pub skipped: u64,
    pub age: f64,
    pub degrees: f64,
    pub last_frame: u64,
}
impl Stats {
    const fn new() -> Self {
        Self {
            phase: Off,
            evaluated: 0,
            composed: 0,
            presented: 0,
            failures: 0,
            skipped: 0,
            age: 0.,
            degrees: 0.,
            last_frame: 0,
        }
    }
    fn update(&mut self, p: Phase) {
        if p.failed() {
            self.failures += 1
        }
        if !matches!(p, Off | Requested | Applied) {
            self.skipped += 1
        }
        self.phase = p;
    }
    fn finish(&mut self, frame: u64, success: bool) {
        self.composed += 1;
        if success {
            self.presented += 1;
            self.last_frame = frame;
            self.update(Applied)
        } else {
            self.update(Present)
        }
    }
}
static STATS: Mutex<Stats> = Mutex::new(Stats::new());
fn state() -> std::sync::MutexGuard<'static, Stats> {
    STATS.lock().unwrap_or_else(|e| e.into_inner())
}
pub(super) fn snapshot() -> Stats {
    *state()
}
pub(super) fn mark(p: Phase) {
    let mut s = state();
    let prior = s.phase;
    s.update(p);
    let log = prior != p
        && (p.failed()
            || s.skipped <= 3
            || !matches!(p, Idle | Input | Calibrating | Cut)
            || s.skipped.is_power_of_two());
    if log {
        tracing::info!(phase=?p,skips=s.skipped,failures=s.failures,"Sant Reflex 2 state");
    }
}
pub(super) fn evaluated(age: f64, deg: f64) {
    let mut s = state();
    s.evaluated += 1;
    s.age = age;
    s.degrees = deg;
}
pub(super) fn finish(frame: u64, ok: bool) {
    let mut s = state();
    s.finish(frame, ok);
    if !ok || s.presented == 1 || s.presented.is_multiple_of(120) || TRACE.load(Ordering::Relaxed) {
        tracing::info!(
            frame,
            present_ok = ok,
            evaluated = s.evaluated,
            composed = s.composed,
            applied = s.presented,
            failures = s.failures,
            skipped = s.skipped,
            watermark_age_ms = s.age,
            rotation_deg = s.degrees,
            gpu_time = "unmeasured",
            "Sant Reflex 2 composition"
        );
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn capability_fails_closed() {
        let ok = Caps {
            available: Some(1),
            init: Some(1),
            ..Default::default()
        };
        for (dll, c, camera, phase) in [
            (Missing, None, true, Missing),
            (Unverified, None, true, Unverified),
            (Requested, None, true, Unsupported),
            (Requested, Some(ok), false, Camera),
            (Requested, Some(ok), true, Requested),
            (Requested, Some(Caps { old: Some(1), ..ok }), true, Driver),
            (
                Requested,
                Some(Caps {
                    init: Some(-1),
                    ..ok
                }),
                true,
                Init,
            ),
            (Requested, Some(Caps::default()), true, Unsupported),
        ] {
            assert_eq!(admission(true, false, dll, c, camera, false), phase);
        }
        assert_eq!(admission(true, true, Requested, Some(ok), true, false), Fg);
        assert_eq!(
            admission(true, false, Requested, Some(ok), true, true),
            Menu
        );
        assert_eq!(
            admission(false, false, Requested, Some(ok), true, false),
            Off
        );
    }
    #[test]
    fn evaluation_is_not_presentation() {
        let mut s = Stats::new();
        s.update(Requested);
        s.update(Calibrating);
        s.update(Create);
        s.update(Evaluate);
        assert_eq!((s.presented, s.failures), (0, 2));
        s.evaluated += 1;
        s.finish(3, false);
        assert_eq!((s.presented, s.composed, s.failures), (0, 1, 3));
        s.evaluated += 1;
        s.finish(4, true);
        assert_eq!(
            (s.evaluated, s.composed, s.presented, s.last_frame),
            (2, 2, 1, 4)
        );
        s.update(Menu);
        assert_eq!(s.phase, Menu);
    }
}

#[cfg(test)]
pub(super) fn capability() -> Option<Caps> {
    CAPS.get().copied()
}
