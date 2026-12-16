use eframe::CreationContext;
use raw_window_handle::{HasWindowHandle, RawWindowHandle};
use windows_sys::Win32::{
    Foundation::{HWND, RECT},
    Graphics::{
        Dwm::{
            DWMWA_BORDER_COLOR, DWMWA_CAPTION_COLOR, DWMWA_TEXT_COLOR,
            DWMWA_USE_IMMERSIVE_DARK_MODE, DwmSetWindowAttribute,
        },
        Gdi::{GetMonitorInfoW, MONITOR_DEFAULTTONEAREST, MONITORINFO, MonitorFromWindow},
    },
    UI::{
        HiDpi::GetDpiForWindow,
        WindowsAndMessaging::{GetWindowRect, SWP_NOACTIVATE, SWP_NOZORDER, SetWindowPos},
    },
};

use crate::ui::theme::{PLUM_BOT_LEFT, TEXT_PRIMARY};

pub fn configure(cc: &CreationContext<'_>) {
    let Ok(handle) = cc.window_handle() else {
        return;
    };
    let RawWindowHandle::Win32(handle) = handle.as_raw() else {
        return;
    };
    let hwnd = handle.hwnd.get() as HWND;

    // The OS continues to own the title bar, resize handles and caption buttons.
    let color_ref =
        |color: eframe::egui::Color32| u32::from_le_bytes([color.r(), color.g(), color.b(), 0]);
    for (attribute, value) in [
        (DWMWA_USE_IMMERSIVE_DARK_MODE, 1),
        (DWMWA_CAPTION_COLOR, color_ref(PLUM_BOT_LEFT)),
        (DWMWA_TEXT_COLOR, color_ref(TEXT_PRIMARY)),
        (DWMWA_BORDER_COLOR, color_ref(PLUM_BOT_LEFT)),
    ] {
        unsafe {
            DwmSetWindowAttribute(hwnd, attribute as u32, (&value as *const u32).cast(), 4);
        }
    }

    fit_work_area(hwnd);
}

fn fit_work_area(hwnd: HWND) {
    unsafe {
        let monitor = MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST);
        let mut info = MONITORINFO {
            cbSize: size_of::<MONITORINFO>() as u32,
            ..std::mem::zeroed()
        };
        let mut rect: RECT = std::mem::zeroed();
        if GetMonitorInfoW(monitor, &mut info) == 0 || GetWindowRect(hwnd, &mut rect) == 0 {
            return;
        }

        // Work area and current outer bounds are physical pixels, including the caption.
        let margin = (12 * GetDpiForWindow(hwnd) / 96) as i32;
        let work = info.rcWork;
        let available_width = work.right - work.left;
        let available_height = work.bottom - work.top;
        let width = (rect.right - rect.left).min(available_width - 2 * margin);
        let height = (rect.bottom - rect.top).min(available_height - 2 * margin);
        SetWindowPos(
            hwnd,
            std::ptr::null_mut(),
            work.left + (available_width - width) / 2,
            work.top + (available_height - height) / 2,
            width,
            height,
            SWP_NOACTIVATE | SWP_NOZORDER,
        );
    }
}
