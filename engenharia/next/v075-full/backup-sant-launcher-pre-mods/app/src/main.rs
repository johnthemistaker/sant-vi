#![windows_subsystem = "windows"]

mod core;
mod input;
mod ui;
mod window;

use eframe::egui::ViewportBuilder;
use std::path::PathBuf;
use ui::LauncherApp;

#[link(name = "user32")]
unsafe extern "system" {
    fn SystemParametersInfoW(
        action: u32,
        param: u32,
        val: *mut std::ffi::c_void,
        flag: u32,
    ) -> i32;
    fn MessageBoxW(
        hwnd: *mut std::ffi::c_void,
        text: *const u16,
        caption: *const u16,
        kind: u32,
    ) -> i32;
}

fn os_animations_enabled() -> bool {
    let mut enabled = 1i32;
    // SPI_GETCLIENTAREAANIMATION
    let ok = unsafe { SystemParametersInfoW(0x1042, 0, (&mut enabled as *mut i32).cast(), 0) };
    ok != 0 && enabled != 0
}

fn show_startup_error(error: &str) {
    let text: Vec<u16> = error.encode_utf16().chain([0]).collect();
    let title: Vec<u16> = "Falha ao abrir Sant Launcher"
        .encode_utf16()
        .chain([0])
        .collect();
    unsafe {
        MessageBoxW(std::ptr::null_mut(), text.as_ptr(), title.as_ptr(), 0x10);
    }
}

fn main() {
    let args: Vec<String> = std::env::args().skip(1).collect();
    let capture_arg = args.windows(2)
        .find(|w| matches!(w[0].as_str(), "--capturas" | "--capturas-configuracoes"));
    let settings_capture = capture_arg.is_some_and(|w| w[0] == "--capturas-configuracoes");
    let capture = capture_arg.map(|w| PathBuf::from(&w[1]));
    if let Some(dir) = &capture {
        if let Err(e) = std::fs::create_dir_all(dir) {
            show_startup_error(&e.to_string());
            return;
        }
    }

    let width = args
        .windows(2)
        .find(|w| w[0] == "--largura")
        .and_then(|w| w[1].parse::<f32>().ok())
        .unwrap_or(1440.0)
        .clamp(920.0, 1920.0);
    let height = args
        .windows(2)
        .find(|w| w[0] == "--altura")
        .and_then(|w| w[1].parse::<f32>().ok())
        .unwrap_or(810.0)
        .clamp(580.0, 1080.0);

    let reduced = !os_animations_enabled();
    let icon = image::load_from_memory(include_bytes!("../assets/sant-launcher.png"))
        .expect("ícone PNG do Sant Launcher")
        .into_rgba8();
    let (icon_width, icon_height) = icon.dimensions();
    let opts = eframe::NativeOptions {
        viewport: ViewportBuilder::default()
            .with_inner_size([width, height])
            .with_min_inner_size([920.0, 580.0])
            .with_icon(eframe::egui::IconData {
                rgba: icon.into_raw(),
                width: icon_width,
                height: icon_height,
            }),
        centered: true,
        vsync: true,
        ..Default::default()
    };

    let failure_dir = capture.clone();
    if let Err(e) = eframe::run_native(
        "Sant Launcher",
        opts,
        Box::new(move |cc| {
            window::configure(cc);
            LauncherApp::new(cc, capture, reduced)
                .map(|mut app| {
                    if let Some(capture) = &mut app.capture {
                        capture.settings_only = settings_capture;
                    }
                    Box::new(app) as Box<dyn eframe::App>
                })
                .map_err(|e| std::io::Error::other(e).into())
        }),
    ) {
        if let Some(dir) = failure_dir {
            let _ = std::fs::write(dir.join("erro.txt"), e.to_string());
        } else {
            show_startup_error(&e.to_string());
        }
        std::process::exit(1);
    }
}
