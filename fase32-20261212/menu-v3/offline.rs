#![allow(dead_code)]
extern crate self as larp_gpu;
extern crate self as larp_game;

#[path = "GAME_SETTINGS"]
pub mod settings;
#[path = "OVERLAY"]
pub mod overlay;

pub mod dlss { pub fn live() -> bool { true } }
pub mod dlssfg { pub fn generated_each() -> u32 { 1 } }
pub mod xefg { pub fn status() -> Option<(u32, u32)> { None } }
pub mod firstperson { pub fn on() -> bool { false } }
pub mod pipeline { pub fn host_counts() -> [u32; 4] { [180, 1062, 2, 12] } }

pub mod console {
    use std::sync::atomic::{AtomicBool, Ordering};
    pub static SERIES_S: AtomicBool = AtomicBool::new(false);
    #[derive(PartialEq)]
    pub enum Console { SeriesS, SeriesX }
    pub fn current() -> Console {
        if SERIES_S.load(Ordering::Relaxed) { Console::SeriesS } else { Console::SeriesX }
    }
}

pub mod vehicle {
    #[derive(Clone, Copy, Default, PartialEq)]
    pub enum AutoCenterMode { Off, #[default] Auto, On }
    impl AutoCenterMode { pub fn as_str(self) -> &'static str { "auto" } }
    pub fn auto_center_hook_active() -> bool { true }
}

pub mod host {
    pub(crate) fn private_resident() -> u64 { 11_725 << 20 }
    pub(crate) fn host() -> Option<Host> { Some(Host) }
    pub(crate) struct Host;
    impl Host {
        pub(crate) fn video_memory_groups(&self) -> Option<[[u64; 4]; 2]> {
            Some([[7168 << 20, 6680 << 20, 0, 0], [8192 << 20, 320 << 20, 0, 0]])
        }
    }
}

pub mod cardmem {
    pub(crate) fn figures() -> Option<Figures> { Some(Figures) }
    pub(crate) struct Figures;
    impl Figures { pub(crate) fn target(&self) -> u64 { 6350 << 20 } }
}

pub mod framewarp {
    pub(crate) struct OverlayStats {
        pub missing_dll: bool,
        pub trusted: bool,
        pub gpu_us: u64,
        pub age_ms: f32,
        pub warp_deg: f32,
        pub backend: u32,
        pub warped_frames: u64,
    }
    pub(crate) fn overlay_stats() -> Option<OverlayStats> {
        Some(OverlayStats { missing_dll: false, trusted: true, gpu_us: 350, age_ms: 4.5, warp_deg: 0.8, backend: 1, warped_frames: 1234 })
    }
}

pub mod hostmem {
    use std::sync::atomic::{AtomicBool, Ordering};
    pub static DENSE: AtomicBool = AtomicBool::new(false);
    pub(crate) enum Place { Card }
    #[derive(Clone, Copy)]
    pub(crate) enum Pool {
        Streamed, Textures, Copies, FedHeap, Geometry, RayTracing, Bind, FrameGen, Sharpen,
        RayReconstruction, Upload, ReadBack, Diagnostics, AliasPool,
    }
    pub(crate) struct Memory { pub free: [u64; 1] }
    pub(crate) fn now() -> Memory { Memory { free: [325 << 20] } }
    impl Memory {
        pub(crate) fn largest(&self, _: Place) -> Vec<(Pool, u64)> {
            use Pool::*;
            let samples = [
                (Streamed, 3000), (Textures, 650), (Geometry, 450), (RayTracing, 410),
                (Copies, 230), (AliasPool, 78), (FedHeap, 224), (FrameGen, 178), (Bind, 94),
                (Upload, 70), (Sharpen, 69), (RayReconstruction, 68), (ReadBack, 67), (Diagnostics, 63),
            ];
            let n = if DENSE.load(Ordering::Relaxed) { samples.len() } else { 6 };
            samples[..n].iter().map(|&(pool, mib)| (pool, mib << 20)).collect()
        }
        pub(crate) fn total(&self, _: Place) -> u64 {
            self.free[0] + self.largest(Place::Card).iter().map(|x| x.1).sum::<u64>()
        }
    }
}

pub mod modules {
    pub mod gameinput {
        pub mod mnk {
            use std::path::PathBuf;
            use std::sync::atomic::{AtomicBool, AtomicU8, Ordering};
            use crate::vehicle::AutoCenterMode;

            pub static CAPTURING: AtomicBool = AtomicBool::new(false);
            pub static MOUSE: AtomicU8 = AtomicU8::new(0);
            pub static BINDING: AtomicU8 = AtomicU8::new(b'W');
            pub fn set_capturing_rebind(on: bool) { CAPTURING.store(on, Ordering::Relaxed); }
            pub fn take_rebind_mouse_vk() -> Option<u8> {
                let key = MOUSE.swap(0, Ordering::Relaxed);
                (key != 0).then_some(key)
            }

            include!("CONTROLS");

            pub fn bindings_path() -> Option<PathBuf> {
                Some(PathBuf::from(r"S:\Simulado\Sant-VI\bindings.ini"))
            }
            pub fn format_binding(key: &str) -> String {
                if key == "MoveUp" { vk_name(BINDING.load(Ordering::Relaxed)) } else {
                    CONTROLS.iter().find(|c| c.key == key).unwrap().default_text.to_owned()
                }
            }
            pub fn vk_name(vk: u8) -> String {
                match vk { 0 => "none".into(), 0x05 => "Mouse4".into(), n => char::from(n).to_string() }
            }
            pub fn set_binding(key: &str, vk: Option<u8>) -> Result<PathBuf, String> {
                assert_eq!(key, "MoveUp");
                BINDING.store(vk.unwrap_or(0), Ordering::Relaxed);
                Ok(bindings_path().unwrap())
            }
            pub fn reset_defaults() -> Result<PathBuf, String> { set_binding("MoveUp", Some(b'W')) }
            pub fn enabled() -> bool { true }
            pub fn aim_sensitivity() -> f32 { 0.0012 }
            pub fn stick_sensitivity() -> f32 { 0.135 }
            pub fn invert_y() -> bool { false }
            pub fn keyboard_driving_setting() -> bool { true }
            pub fn native_actions_enabled() -> bool { true }
            pub fn wheel_weapon_switch_enabled() -> bool { true }
            pub fn vehicle_auto_center_mode() -> AutoCenterMode { AutoCenterMode::Auto }
            pub(crate) fn sprint_mode() -> SprintMode { SprintMode::TapA }
            pub fn prompt_mode() -> PromptMode { PromptMode::Auto }

            macro_rules! setters {
                ($($name:ident : $type:ty),* $(,)?) => {$(
                    pub(crate) fn $name(_: $type) -> Result<PathBuf, String> { Ok(bindings_path().unwrap()) }
                )*}
            }

            setters!(
                set_aim_sensitivity: f32, set_stick_sensitivity: f32, set_invert_y: bool,
                set_keyboard_driving: bool, set_native_actions_enabled: bool,
                set_wheel_weapon_switch_enabled: bool, set_vehicle_auto_center_mode: AutoCenterMode,
                set_sprint_mode: SprintMode, set_prompt_mode: PromptMode,
            );
        }
    }
}

mod fixture {
    use std::path::{Path, PathBuf};
    use std::sync::Mutex;
    use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering};
    use crate::settings::{SETTINGS, Setting, Target, When, size_of};
    use crate::overlay::Panel;

    #[path = "MENU"]
    mod menu;

    include!("OPTION");

    struct File(String);
    impl File {
        fn set(&mut self, key: &str, text: &str, _: crate::settings::Page) { self.0 = format!("{key}={text}"); }
        fn text(&self) -> String { self.0.clone() }
    }

    struct State {
        path: PathBuf,
        file: File,
        opts: Vec<Opt>,
        menu: menu::Menu,
        manager: Option<()>,
        live: bool,
    }

    static STATE: Mutex<Option<State>> = Mutex::new(None);
    static QUEUED: AtomicBool = AtomicBool::new(false);
    static SAVES: AtomicUsize = AtomicUsize::new(0);
    fn state() -> std::sync::MutexGuard<'static, Option<State>> { STATE.lock().unwrap() }
    fn save(_: &Path, _: &str) -> std::io::Result<()> {
        SAVES.fetch_add(1, Ordering::Relaxed);
        Ok(())
    }
    fn ours(_: Target, _: Option<f64>) {}
    fn ours_status(_: Target) -> String { String::new() }

    fn initialize() {
        let opts = SETTINGS.iter().map(|def| Opt {
            def,
            wanted: match def.key {
                "frame_rate" => def.choices.iter().position(|c| c.text == "60"),
                "upscaler" => def.choices.iter().position(|c| c.text.eq_ignore_ascii_case("DLSS")),
                "upscaler_mode" => def.choices.iter().position(|c| c.text == "quality"),
                _ => None,
            },
            running: None, queued: None, title: None,
            env: (def.key == "hdr").then(|| ("off".to_owned(), 0.0)),
        }).collect();
        *state() = Some(State {
            path: PathBuf::from("settings.ini"), file: File(String::new()), opts,
            menu: menu::Menu::default(), manager: Some(()), live: true,
        });
    }

    fn press(button: u32) {
        menu::input_with_keys(button, true, &[]);
        menu::input_with_keys(0, false, &[]);
    }

    fn shown() -> Panel { super::overlay::shown_panel().expect("menu visible") }

    #[test]
    fn preview_and_interaction() {
        use menu::{BACK, CONFIRM, DOWN, LEFT, NEXT_PAGE, RIGHT, TOGGLE, UP, input_with_keys};
        use crate::console::SERIES_S;
        use crate::modules::gameinput::mnk::{BINDING, CAPTURING, MOUSE};
        use crate::overlay::{TableFill, Tone, Band};
        let has = |p: &Panel, text: &str| p.rows.iter().flat_map(|r| &r.spans).any(|s| s.text.contains(text));
        let selected = |p: &Panel, fill: TableFill| {
            let matches: Vec<_> = p.rows.iter().filter(|r| matches!(r.band, Band::Option(style) if style == fill)).collect();
            assert_eq!(matches.len(), 1);
            matches[0].spans.iter().find(|s| s.column == 0).unwrap().text.clone()
        };

        initialize();
        press(TOGGLE);
        let picture = shown();
        let labels:Vec<_>=picture.rows.iter().filter(|r|matches!(r.band,Band::Option(_))).map(|r|r.spans[0].text.as_str()).collect();
        assert_eq!(labels,["Modo de janela","HDR10","Limite de FPS","Reconstrução","Qualidade","Nitidez","Ray Reconstruction","Geração de quadros","NVIDIA Reflex","Texturas"]);
        assert_eq!(selected(&picture, TableFill::Focus), "Modo de janela");
        super::overlay::export("f10-imagem-1080p", &picture, (1920, 1080), false);

        super::overlay::export("f10-imagem-450p", &picture, (800, 450), false);
        press(DOWN);
        assert_eq!(selected(&shown(), TableFill::Focus), "HDR10");
        press(CONFIRM);
        assert!(has(&shown(), "Ambiente") && has(&shown(), "fixado"));
        super::overlay::export("f10-bloqueio-720p", &shown(), (1280,720),false);
        assert_eq!(SAVES.load(Ordering::Relaxed), 0);
        assert!(shown().rows.iter().flat_map(|r| &r.spans).any(|s| s.text == "Ambiente" && s.tone == Tone::Fixed));
        press(DOWN);
        let before = SAVES.load(Ordering::Relaxed);
        press(CONFIRM);
        assert_eq!(selected(&shown(), TableFill::Input), "Limite de FPS");
        press(RIGHT);
        assert!(has(&shown(), "EDITANDO VALOR") && has(&shown(), "< "));
        press(BACK);
        assert_eq!(SAVES.load(Ordering::Relaxed), before);
        press(CONFIRM);
        press(RIGHT);
        press(CONFIRM);
        assert_eq!(SAVES.load(Ordering::Relaxed), before + 1);
        assert!(state().as_ref().unwrap().file.0.starts_with("frame_rate="));

        press(DOWN);
        press(DOWN);
        assert_eq!(selected(&shown(), TableFill::Focus), "Qualidade");
        press(CONFIRM);
        press(RIGHT);
        let edited = shown();
        super::overlay::export("f10-edicao-1080p", &edited, (1920, 1080), false);
        press(BACK);

        SERIES_S.store(true, Ordering::Relaxed);
        menu::check_series_s();
        SERIES_S.store(false, Ordering::Relaxed);

        assert!(!has(&shown(), "Reflex 2 Frame Warp") && !has(&shown(), "Resolução"));
        press(RIGHT);
        for _ in 0..18 { press(DOWN); }
        let scrolled = shown();
        assert!(matches!(scrolled.rows[0].band, Band::Tabs { selected: 18, first: 9, .. }));
        super::overlay::export("f10-em-teste-540p", &scrolled, (960, 540), false);
        press(LEFT);
        assert_eq!(selected(&shown(), TableFill::Focus), "Qualidade");
        press(NEXT_PAGE);
        assert_eq!(selected(&shown(), TableFill::Focus), selected(&scrolled, TableFill::Focus));

        press(RIGHT);
        for _ in 0..9 { press(DOWN); }
        assert_eq!(selected(&shown(), TableFill::Focus), "Avançar / Acelerar");
        input_with_keys(CONFIRM, true, &[0x0D]);
        assert!(has(&shown(), "SOLTE O BOTÃO"));
        assert!(!CAPTURING.load(Ordering::Relaxed));
        input_with_keys(0, false, &[]);
        assert!(has(&shown(), "CAPTURANDO TECLA"));
        assert!(CAPTURING.load(Ordering::Relaxed));
        super::overlay::export("f10-vinculo-720p", &shown(), (1280, 720), false);
        MOUSE.store(0x05, Ordering::Relaxed);
        input_with_keys(0, true, &[]);
        assert_eq!(BINDING.load(Ordering::Relaxed), 0x05);
        assert!(has(&shown(), "Mouse4"));
        input_with_keys(0, false, &[]);
        press(CONFIRM);
        input_with_keys(BACK, true, &[0x1B]);
        assert_eq!(BINDING.load(Ordering::Relaxed), 0x05);
        assert!(has(&shown(), "cancelada"));
        input_with_keys(0, false, &[]);
        press(CONFIRM);
        input_with_keys(0, true, &[0x2E]);
        assert_eq!(BINDING.load(Ordering::Relaxed), 0);
        assert!(has(&shown(), "removido"));
        input_with_keys(0, false, &[]);

        // Selection wraps at either end and stays in the window.
        press(RIGHT);
        for _ in 0..4 { press(UP); }
        assert_eq!(selected(&shown(), TableFill::Focus), "Modo de janela");
        press(UP);
        assert_ne!(selected(&shown(), TableFill::Focus), "Modo de janela");
        press(DOWN);
        assert_eq!(selected(&shown(), TableFill::Focus), "Modo de janela");
        input_with_keys(BACK, true, &[]);
        assert!(super::overlay::shown_panel().is_none());
        assert!(input_with_keys(BACK, true, &[]));
        assert!(!input_with_keys(0, false, &[]));

        // Exercise the layout for every live option in all three tabs.
        menu::check_all_rows();
    }
}

