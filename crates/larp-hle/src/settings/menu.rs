//! The settings menu over the game: toggled with F10, driven by a pad's
//! d-pad or left stick, A and B and the shoulders, or by the keyboard's
//! arrows, Enter, Escape, Tab and the page keys (`crate::modules::gameinput`
//! gives the buttons held at each of its polls). While it is open, and
//! until everything is let go after it closes, the title is given no pad
//! or keyboard input. Drawn by `larp_gpu::overlay`.

use std::time::{Duration, Instant};

use larp_game::settings::{Page, Setting, Target, When};
use larp_gpu::overlay::{self, Tone};

use crate::modules::gameinput::mnk;
use crate::vehicle::AutoCenterMode;

use super::{Pick, QUEUED, State, save, state};

mod view;
mod pt;
use view::{Detail, Mode, OptionRow, VISIBLE, View};

/// The menu's actions, as bits of what is held.
pub const UP: u32 = 1;
pub const DOWN: u32 = 2;
pub const LEFT: u32 = 4;
pub const RIGHT: u32 = 8;
pub const CONFIRM: u32 = 0x10;
pub const BACK: u32 = 0x20;
pub const PREV_PAGE: u32 = 0x40;
pub const NEXT_PAGE: u32 = 0x80;
pub const TOGGLE: u32 = 0x100;
/// F7 switches the `first_person` option even when the menu is closed.
pub const FIRST_PERSON: u32 = 0x200;

const DIRECTIONS: u32 = UP | DOWN | LEFT | RIGHT;
/// A direction held repeats after this, then this often.
const REPEAT_AFTER: Duration = Duration::from_millis(350);
const REPEAT_EVERY: Duration = Duration::from_millis(90);

const PAGES: [Page; 2] = [Page::Picture, Page::Untested];
const CONTROLS_PAGE: usize = 2;
const PAGE_COUNT: usize = 3;

const AIM_SENS_STEPS: &[f32] = &[
    0.0004, 0.0006, 0.0008, 0.0010, 0.0012, 0.0015, 0.0018, 0.0022, 0.0026, 0.0030, 0.0040, 0.0050,
    0.0060,
];

const STICK_SENS_STEPS: &[f32] = &[0.045, 0.075, 0.100, 0.135, 0.175, 0.220, 0.280, 0.350];

#[derive(Clone, Copy, Debug)]
enum ControlRow {
    AimSensitivity,
    StickSensitivity,
    InvertY,
    SprintMode,
    KeyboardDriving,
    VehicleAutoCenter,
    NativeActions,
    WheelWeaponSwitch,
    PromptStyle,
    Bind(usize),
    ResetDefaults,
}

fn control_rows() -> Vec<ControlRow> {
    let mut rows = vec![
        ControlRow::AimSensitivity,
        ControlRow::StickSensitivity,
        ControlRow::InvertY,
        ControlRow::SprintMode,
        ControlRow::KeyboardDriving,
        ControlRow::VehicleAutoCenter,
        ControlRow::NativeActions,
        ControlRow::WheelWeaponSwitch,
        ControlRow::PromptStyle,
    ];
    for i in 0..mnk::CONTROLS.len() {
        rows.push(ControlRow::Bind(i));
    }
    rows.push(ControlRow::ResetDefaults);
    rows
}

fn nearest_idx(steps: &[f32], cur: f32) -> usize {
    steps
        .iter()
        .enumerate()
        .min_by(|(_, a), (_, b)| (*a - cur).abs().total_cmp(&(*b - cur).abs()))
        .map_or(0, |(i, _)| i)
}

#[derive(Clone, Copy, Debug)]
struct Rebind {
    control_idx: usize,
    /// Wait for the Enter/A press that started rebinding to be released first.
    wait_release: bool,
}

#[derive(Default)]
pub(super) struct Menu {
    open: bool,
    page: usize,
    /// Per page: the option the cursor is on and the first one shown.
    cursor: [usize; PAGE_COUNT],
    top: [usize; PAGE_COUNT],
    /// While a value is being chosen: its index in the option's picks
    /// (0 the default on settings pages).
    edit: Option<usize>,
    /// While listening for a key or Mouse1..Mouse5 click to rebind.
    rebind: Option<Rebind>,
    /// Swallow keys until all keys are released after a rebind finishes.
    rebind_swallow: bool,
    /// What was held at the last poll.
    held: u32,
    /// The direction repeating and when it repeats next.
    repeat: Option<(u32, Instant)>,
    /// Closed, and the title gets nothing until all is let go.
    swallow: bool,
    /// A line for the next panel (status / feedback note).
    note: Option<String>,
}

/// The options of settings page `page`, by index into the state's: not one given
/// at the launch alone.
fn on_page(s: &State, page: usize) -> Vec<usize> {
    let next = super::next_ini();
    let mut list: Vec<_> = (0..s.opts.len())
        .filter(|&i| {
            let def = s.opts[i].def;
            def.page == PAGES[page]
                && (next || def.target != Target::PerformanceHud)
                && (next || !def.at_launch())
                && (!def.ini_only() || next && def.target == Target::FrameWarp)
        })
        .collect();
    if page==0 {
        const MAIN: [&str; 14] = ["resolution","display_mode","hdr","frame_rate","upscaler","upscaler_mode",
            "upscaler_sharpening","ray_reconstruction","frame_generator","frame_generation","reflex","frame_warp",
            "performance_hud","texture_detail"];
        list.sort_by_key(|&i| MAIN.iter().position(|&k|k==s.opts[i].def.key).unwrap_or(MAIN.len()));
    }
    list
}

fn index(pick: Pick) -> usize {
    pick.map_or(0, |i| i + 1)
}

fn pick(index: usize) -> Pick {
    index.checked_sub(1)
}

/// Whether the menu leaves out choice `index` (as [`index`] counts) of
/// `def`: Native / DLAA on a Series S, where the title asserts at a native
/// render size (`larp_gpu::dlss` answers it as Quality there anyway).
fn hidden(def: &larp_game::settings::Setting, index: usize) -> bool {
    if super::next_ini() && matches!(def.target, Target::Upscaler | Target::FrameGenerator)
        && pick(index).is_some_and(|i| def.choices[i].text == "fsr") {
        return true;
    }
    matches!(def.target, Target::UpscalerScale)
        && pick(index).is_some_and(|i| def.choices[i].value >= 0.98)
        && larp_gpu::console::current() == larp_gpu::console::Console::SeriesS
}

/// The next choice from `from` by `step` (1 or `n - 1`) of `n`, past those
/// the menu leaves out.
fn step_choice(def: &larp_game::settings::Setting, from: usize, step: usize, n: usize) -> usize {
    let mut at = from;
    for _ in 0..n {
        at = (at + step) % n;
        if !hidden(def, at) {
            break;
        }
    }
    at
}

/// The menu's share of a poll of the input (without raw keyboard keys).
pub fn input(held: u32, anything: bool) -> bool {
    input_with_keys(held, anything, &[])
}

/// The menu's share of a poll of the input: `held` actions, `anything` pressed,
/// and `raw_vks` (currently held keyboard virtual keys for live key rebinding).
/// Returns true if the title is to get no input from this poll.
pub fn input_with_keys(held: u32, anything: bool, raw_vks: &[u8]) -> bool {
    let mut guard = state();
    let Some(s) = guard.as_mut() else {
        return false;
    };

    // While listening for a rebind, capture the next keyboard key or Mouse1..Mouse5 click.
    if s.menu.open
        && let Some(mut rb) = s.menu.rebind
    {
        if rb.wait_release {
            mnk::set_capturing_rebind(false);
            let _ = mnk::take_rebind_mouse_vk();
            if (held & CONFIRM) == 0 && raw_vks.is_empty() {
                rb.wait_release = false;
                s.menu.rebind = Some(rb);
                mnk::set_capturing_rebind(true);
                show(s);
            }
            s.menu.held = held;
            return true;
        }
        let is_modifier = |vk: u8| matches!(vk, 0x10..=0x12 | 0xA0..=0xA5);
        let key_vk = mnk::take_rebind_mouse_vk()
            .or_else(|| raw_vks.iter().copied().find(|&vk| vk != 0 && !is_modifier(vk)))
            .or_else(|| raw_vks.iter().copied().find(|&vk| vk != 0));
        if let Some(vk) = key_vk {
            mnk::set_capturing_rebind(false);
            if vk == 0x79 /* VK_F10 */ {
                close(s);
                s.menu.held = held;
                return true;
            }
            s.menu.rebind = None;
            s.menu.rebind_swallow = true;
            let meta = mnk::CONTROLS[rb.control_idx];
            if vk == 0x1B /* Esc */ {
                s.menu.note = Some("Alteração de tecla cancelada.".to_owned());
            } else if vk == 0x2E /* Delete */ {
                s.menu.note = Some(match mnk::set_binding(meta.key, None) {
                    Ok(path) => format!(
                        "Vínculo removido para {} (salvo em {}).",
                        binding_label(meta.key, meta.label),
                        path.file_name().and_then(|n| n.to_str()).unwrap_or("bindings.ini")
                    ),
                    Err(e) => format!("Vínculo de {} removido, mas falha ao salvar ({e}).", binding_label(meta.key, meta.label)),
                });
            } else {
                let name = mnk::vk_name(vk);
                s.menu.note = Some(match mnk::set_binding(meta.key, Some(vk)) {
                    Ok(path) => format!(
                        "{} vinculada a {name} ({}).",
                        binding_label(meta.key, meta.label),
                        path.file_name().and_then(|n| n.to_str()).unwrap_or("bindings.ini")
                    ),
                    Err(e) => format!("Falha ao vincular {} a {name} ({e}).", binding_label(meta.key, meta.label)),
                });
            }
            show(s);
        }
        s.menu.held = held;
        return true;
    }

    if s.menu.open && s.menu.rebind_swallow {
        let _ = mnk::take_rebind_mouse_vk();
        if raw_vks.is_empty() && held == 0 {
            s.menu.rebind_swallow = false;
        }
        s.menu.held = held;
        return true;
    }

    let pressed = held & !s.menu.held;
    s.menu.held = held;
    if pressed & FIRST_PERSON != 0
        && let Some(o) = s.opts.iter().position(|o| o.def.target == Target::FirstPerson)
    {
        change(s, o, Some(usize::from(!crate::firstperson::on())));
        if s.menu.open {
            show(s);
        }
    }
    if pressed & TOGGLE != 0 {
        if s.menu.open {
            close(s);
        } else {
            s.menu.open = true;
            s.menu.swallow = false;
            show(s);
        }
        return true;
    }
    if !s.menu.open {
        if s.menu.swallow && anything {
            return true;
        }
        s.menu.swallow = false;
        return false;
    }
    let now = Instant::now();
    let mut act = pressed;
    match s.menu.repeat {
        _ if pressed & DIRECTIONS != 0 => {
            let d = pressed & DIRECTIONS;
            s.menu.repeat = Some((d & d.wrapping_neg(), now + REPEAT_AFTER));
        }
        Some((d, _)) if held & d == 0 => s.menu.repeat = None,
        Some((d, at)) if now >= at => {
            act |= d;
            s.menu.repeat = Some((d, now + REPEAT_EVERY));
        }
        _ => {}
    }
    if act != 0 {
        act_on(s, act);
        if s.menu.open {
            show(s);
        }
    }
    true
}

fn close(s: &mut State) {
    mnk::set_capturing_rebind(false);
    s.menu.open = false;
    s.menu.edit = None;
    s.menu.rebind = None;
    s.menu.rebind_swallow = false;
    s.menu.repeat = None;
    s.menu.note = None;
    s.menu.swallow = true;
    overlay::hide();
}

fn control_choice_count(row: ControlRow) -> usize {
    match row {
        ControlRow::AimSensitivity => AIM_SENS_STEPS.len(),
        ControlRow::StickSensitivity => STICK_SENS_STEPS.len(),
        ControlRow::InvertY
        | ControlRow::KeyboardDriving
        | ControlRow::NativeActions
        | ControlRow::WheelWeaponSwitch => 2,
        ControlRow::SprintMode => mnk::SprintMode::ALL.len(),
        ControlRow::VehicleAutoCenter => 3,
        ControlRow::PromptStyle => mnk::PromptMode::ALL.len(),
        ControlRow::Bind(_) | ControlRow::ResetDefaults => 0,
    }
}

fn control_current_idx(row: ControlRow) -> usize {
    match row {
        ControlRow::AimSensitivity => nearest_idx(AIM_SENS_STEPS, mnk::aim_sensitivity()),
        ControlRow::StickSensitivity => nearest_idx(STICK_SENS_STEPS, mnk::stick_sensitivity()),
        ControlRow::InvertY => usize::from(mnk::invert_y()),
        ControlRow::SprintMode => mnk::SprintMode::ALL
            .iter()
            .position(|&m| m == mnk::sprint_mode())
            .unwrap_or(0),
        ControlRow::KeyboardDriving => usize::from(mnk::keyboard_driving_setting()),
        ControlRow::VehicleAutoCenter => match mnk::vehicle_auto_center_mode() {
            AutoCenterMode::Off => 0,
            AutoCenterMode::Auto => 1,
            AutoCenterMode::On => 2,
        },
        ControlRow::NativeActions => usize::from(mnk::native_actions_enabled()),
        ControlRow::WheelWeaponSwitch => usize::from(mnk::wheel_weapon_switch_enabled()),
        ControlRow::PromptStyle => mnk::PromptMode::ALL
            .iter()
            .position(|&m| m == mnk::prompt_mode())
            .unwrap_or(0),
        ControlRow::Bind(_) | ControlRow::ResetDefaults => 0,
    }
}

fn control_choice_text(row: ControlRow, idx: usize) -> String {
    match row {
        ControlRow::AimSensitivity => {
            format!("{:.4}", AIM_SENS_STEPS[idx.min(AIM_SENS_STEPS.len() - 1)])
        }
        ControlRow::StickSensitivity => {
            format!("{:.3}", STICK_SENS_STEPS[idx.min(STICK_SENS_STEPS.len() - 1)])
        }
        ControlRow::InvertY
        | ControlRow::KeyboardDriving
        | ControlRow::NativeActions
        | ControlRow::WheelWeaponSwitch => {
            if idx != 0 { "on" } else { "off" }.to_owned()
        }
        ControlRow::SprintMode => mnk::SprintMode::ALL
            .get(idx)
            .copied()
            .unwrap_or_default()
            .as_str()
            .to_owned(),
        ControlRow::VehicleAutoCenter => match idx {
            0 => "off",
            1 => "auto (1.5s)",
            _ => "on",
        }
        .to_owned(),
        ControlRow::PromptStyle => mnk::PromptMode::ALL
            .get(idx)
            .copied()
            .unwrap_or_default()
            .as_str()
            .to_owned(),
        ControlRow::Bind(_) | ControlRow::ResetDefaults => String::new(),
    }
}

fn apply_control_choice(s: &mut State, row: ControlRow, idx: usize) {
    let file_label = |p: &std::path::Path| {
        p.file_name()
            .and_then(|n| n.to_str())
            .unwrap_or("bindings.ini")
            .to_owned()
    };
    let res = match row {
        ControlRow::AimSensitivity => {
            let v = AIM_SENS_STEPS[idx.min(AIM_SENS_STEPS.len() - 1)];
            mnk::set_aim_sensitivity(v).map(|p| format!("AimSensitivity -> {v:.4} ({})", file_label(&p)))
        }
        ControlRow::StickSensitivity => {
            let v = STICK_SENS_STEPS[idx.min(STICK_SENS_STEPS.len() - 1)];
            mnk::set_stick_sensitivity(v).map(|p| format!("Sensitivity -> {v:.3} ({})", file_label(&p)))
        }
        ControlRow::InvertY => {
            let on = idx != 0;
            mnk::set_invert_y(on).map(|p| {
                format!("InvertY -> {} ({})", if on { "on" } else { "off" }, file_label(&p))
            })
        }
        ControlRow::SprintMode => {
            let mode = mnk::SprintMode::ALL.get(idx).copied().unwrap_or_default();
            mnk::set_sprint_mode(mode)
                .map(|p| format!("SprintMode -> {} ({})", mode.as_str(), file_label(&p)))
        }
        ControlRow::KeyboardDriving => {
            let on = idx != 0;
            mnk::set_keyboard_driving(on).map(|p| {
                format!("KeyboardDriving -> {} ({})", if on { "on" } else { "off" }, file_label(&p))
            })
        }
        ControlRow::VehicleAutoCenter => {
            let mode = match idx {
                0 => AutoCenterMode::Off,
                1 => AutoCenterMode::Auto,
                _ => AutoCenterMode::On,
            };
            mnk::set_vehicle_auto_center_mode(mode)
                .map(|p| format!("VehicleAutoCenter -> {} ({})", mode.as_str(), file_label(&p)))
        }
        ControlRow::NativeActions => {
            let on = idx != 0;
            mnk::set_native_actions_enabled(on).map(|p| {
                format!("NativeActions -> {} ({})", if on { "on" } else { "off" }, file_label(&p))
            })
        }
        ControlRow::WheelWeaponSwitch => {
            let on = idx != 0;
            mnk::set_wheel_weapon_switch_enabled(on).map(|p| {
                format!(
                    "WheelWeaponSwitch -> {} ({})",
                    if on { "on" } else { "off" },
                    file_label(&p)
                )
            })
        }
        ControlRow::PromptStyle => {
            let mode = mnk::PromptMode::ALL.get(idx).copied().unwrap_or_default();
            mnk::set_prompt_mode(mode).map(|p| {
                format!("Ícones: {} (próxima inicialização, {})", mode.as_str(), file_label(&p))
            })
        }
        ControlRow::Bind(_) | ControlRow::ResetDefaults => return,
    };
    s.menu.note = Some(match res {
        Ok(msg) => msg,
        Err(e) => format!("Falha ao salvar bindings.ini ({e})."),
    });
}

fn act_on_controls(s: &mut State, act: u32) {
    let list = control_rows();
    let at = s.menu.cursor[CONTROLS_PAGE].min(list.len().saturating_sub(1));
    let Some(&row) = list.get(at) else { return };
    s.menu.note = None;

    if let Some(e) = s.menu.edit {
        let n = control_choice_count(row).max(1);
        if act & (UP | LEFT) != 0 {
            s.menu.edit = Some((e + n - 1) % n);
        } else if act & (DOWN | RIGHT) != 0 {
            s.menu.edit = Some((e + 1) % n);
        } else if act & CONFIRM != 0 {
            s.menu.edit = None;
            apply_control_choice(s, row, e);
        } else if act & BACK != 0 {
            s.menu.edit = None;
        }
        return;
    }

    if act & UP != 0 {
        s.menu.cursor[CONTROLS_PAGE] = (at + list.len() - 1) % list.len();
    } else if act & DOWN != 0 {
        s.menu.cursor[CONTROLS_PAGE] = (at + 1) % list.len();
    } else if act & (LEFT | PREV_PAGE) != 0 {
        s.menu.page = (s.menu.page + PAGE_COUNT - 1) % PAGE_COUNT;
    } else if act & (RIGHT | NEXT_PAGE) != 0 {
        s.menu.page = (s.menu.page + 1) % PAGE_COUNT;
    } else if act & CONFIRM != 0 {
        if !mnk::enabled() {
            s.menu.note = Some("Mouse e teclado inativos. Confira Enabled=1 e a sintaxe de bindings.ini.".to_owned());
            return;
        }
        match row {
            ControlRow::Bind(i) => {
                s.menu.rebind = Some(Rebind { control_idx: i, wait_release: true });
                return;
            }
            ControlRow::ResetDefaults => {
                s.menu.note = Some(match mnk::reset_defaults() {
                    Ok(p) => format!(
                        "Controles padrão restaurados ({}).",
                        p.file_name().and_then(|n| n.to_str()).unwrap_or("bindings.ini")
                    ),
                    Err(e) => format!("Falha ao restaurar bindings.ini ({e})."),
                });
            }
            _ => s.menu.edit = Some(control_current_idx(row)),
        }
    } else if act & BACK != 0 {
        close(s);
        return;
    }

    let page = s.menu.page;
    let at = s.menu.cursor[page];
    let top = &mut s.menu.top[page];
    if at < *top {
        *top = at;
    } else if at >= *top + VISIBLE {
        *top = at + 1 - VISIBLE;
    }
}

fn act_on(s: &mut State, act: u32) {
    let page = s.menu.page;
    if page == CONTROLS_PAGE {
        act_on_controls(s, act);
        return;
    }
    let list = on_page(s, page);
    let at = s.menu.cursor[page].min(list.len().saturating_sub(1));
    let Some(&o) = list.get(at) else { return };
    s.menu.note = None;
    if let Some(e) = s.menu.edit {
        let def = s.opts[o].def;
        let n = def.choices.len() + 1;
        if act & (UP | LEFT) != 0 {
            s.menu.edit = Some(step_choice(def, e, n - 1, n));
        } else if act & (DOWN | RIGHT) != 0 {
            s.menu.edit = Some(step_choice(def, e, 1, n));
        } else if act & CONFIRM != 0 {
            s.menu.edit = None;
            if !hidden(def, e) {
                change(s, o, pick(e));
            }
        } else if act & BACK != 0 {
            s.menu.edit = None;
        }
        return;
    }
    if act & UP != 0 {
        s.menu.cursor[page] = (at + list.len() - 1) % list.len();
    } else if act & DOWN != 0 {
        s.menu.cursor[page] = (at + 1) % list.len();
    } else if act & (LEFT | PREV_PAGE) != 0 {
        s.menu.page = (page + PAGE_COUNT - 1) % PAGE_COUNT;
    } else if act & (RIGHT | NEXT_PAGE) != 0 {
        s.menu.page = (page + 1) % PAGE_COUNT;
    } else if act & CONFIRM != 0 {
        match s.opts[o].def.env.filter(|_| s.opts[o].env.is_some()) {
            Some(var) => {
                s.menu.note = Some(format!(
                    "Valor fixado pela variável de ambiente {var}."
                ))
            }
            None => s.menu.edit = Some(index(s.opts[o].wanted)),
        }
    } else if act & BACK != 0 {
        close(s);
        return;
    }
    let page = s.menu.page;
    let at = s.menu.cursor[page];
    let top = &mut s.menu.top[page];
    if at < *top {
        *top = at;
    } else if at >= *top + VISIBLE {
        *top = at + 1 - VISIBLE;
    }
}

/// The file's value of option `o` becomes `to`: written to the file at
/// once, and given to the title at once or at the next start.
pub(super) fn change(s: &mut State, o: usize, to: Pick) {
    let opt = &mut s.opts[o];
    if opt.wanted == to {
        return;
    }
    let (was, def) = (opt.text(opt.wanted), opt.def);
    let text = to.map_or("default", |i| def.choices[i].text);
    // Merge with the latest contents. A failed read or replace must not
    // apply an unsaved value or overwrite an unreadable file.
    let current = match std::fs::read_to_string(&s.path) {
        Ok(current) => current,
        Err(e) if e.kind() == std::io::ErrorKind::NotFound => s.file.text(),
        Err(e) => {
            s.menu.note = Some(format!("Falha ao ler settings.ini: {e}"));
            return;
        }
    };
    let mut latest = super::file::File::parse(current.trim_start_matches('\u{feff}'));
    latest.set(def.key, text, def.page);
    let mut updated = latest.text();
    if current.contains("\r\n") { updated = updated.replace('\n', "\r\n"); }
    if current.starts_with('\u{feff}') { updated.insert(0, '\u{feff}'); }
    if let Err(e) = save(&s.path, &updated) {
        tracing::warn!("settings: failed to write {} ({e})", s.path.display());
        s.menu.note = Some(format!("Falha ao salvar settings.ini: {e}"));
        return;
    }
    s.file = latest;
    let saved = format!("written to {}", s.path.display());
    let opt = &mut s.opts[o];
    opt.wanted = to;
    let when = match opt.when(s.live) {
        w @ (When::Now | When::Reset) if !def.target.in_block() => {
            opt.running = to;
            super::ours(def.target, to.map(|i| def.choices[i].value));
            if w == When::Now { "at once, by the layer" } else { "at the title's frame reset, which the layer asks for" }
                .to_owned()
        }
        w @ (When::Now | When::Reset) => {
            opt.queued = Some(to);
            QUEUED.store(true, std::sync::atomic::Ordering::Release);
            if w == When::Now { "at once" } else { "at once, by the title's frame reset" }.to_owned()
        }
        When::Start(why) => format!("at the next start ({why})"),
    };
    if def.ini_only() {
        return;
    }
    println!(
        "settings       menu: {} {} -> {}, {when}; {saved}",
        def.key,
        was,
        opt.text(to)
    );
}

fn timing(when: When) -> (&'static str, Tone) {
    match when {
        When::Now => ("Agora", Tone::Now),
        When::Reset => ("Agora*", Tone::Now),
        When::Start(_) => ("Ao iniciar", Tone::Later),
    }
}

fn when_help(when: When) -> String {
    match when {
        When::Now => "Aplica imediatamente.".into(),
        When::Reset => "* Entra em vigor imediatamente. O jogo recria os recursos do renderizador.".into(),
        When::Start(why) => {
            let why = match why {
                "the title makes its window and back buffers at this size once, at start" => "o jogo cria a janela e os buffers de apresentação nessa resolução na inicialização",
                "the title queries HDR capability once at startup" => "o jogo verifica a disponibilidade de HDR na inicialização",
                "the title's shaders are translated with it once, at start" => "a tradução dos shaders acontece na inicialização",
                "the title's code is patched for it once, before it runs" => "o código do jogo recebe a alteração antes de iniciar",
                "no hook of the condition of the settings manager's update" => "a atualização do gerenciador de configurações não foi interceptada",
                "none of DLSS, FSR and XeSS is there, or no hook of the title's frame reset" => "nenhum de DLSS, FSR e XeSS está disponível ou a reinicialização de quadros não foi interceptada",
                "requires renderer initialization at startup" => "a configuração do renderizador ocorre na inicialização",
                _ => why,
            };
            format!("Entra em vigor na próxima inicialização ({why}).")
        }
    }
}

fn display_value(value: &str) -> String {
    match value {
        "compact" => "Compacto",
        "detailed" => "Detalhado",
        "on" => "Ligado",
        "off" => "Desligado",
        "title" => "Padrão do jogo",
        "DLSS where the card has it, else FSR" => "DLSS ou FSR",
        "full" => "Completo",
        "1 level down" => "1 nível abaixo",
        "2 levels down" => "2 níveis abaixo",
        "low" => "Baixa",
        "medium" => "Média",
        "high" => "Alta",
        "ultra" => "Ultra",
        "boost" => "Boost",
        "native" => "Nativa",
        "rcas" => "RCAS",
        "cas" => "CAS",
        "dlss" => "DLSS",
        "xess" => "XeSS",
        "fsr" => "FSR",
        "tap" => "Repetir A",
        "holda" => "Manter A",
        "click" => "Pressionar LS",
        "hold" => "Manter LS",
        "auto" => "Automático",
        "xbox" => "Xbox",
        "playstation" => "PlayStation",
        "keys" => "Teclado",
        "none" | "(unbound)" => "Sem vínculo",
        "(off)" => "Inativo",
        "press Enter" => "Use A ou Enter",
        "auto (1.5s)" => "Auto (1,5 s)",
        "borderless" => "Sem bordas",
        "windowed" => "Em janela",
        "ultra quality" => "Ultraqualidade",
        "quality" => "Qualidade",
        "balanced" => "Equilibrado",
        "performance" => "Desempenho",
        "ultra performance" => "Ultradesempenho",
        _ => {
            for (prefix, label) in [("title (", "Padrão do jogo"), ("default (", "Padrão")] {
                if let Some(inner) = value.strip_prefix(prefix).and_then(|v| v.strip_suffix(')')) {
                    return format!("{label} ({})", display_value(inner));
                }
            }
            if value.contains('.') && value.parse::<f64>().is_ok() {
                return value.replace('.', ",");
            }
            return value.to_owned();
        }
    }
    .to_owned()
}

fn setting_label(def: &Setting) -> &'static str {
    match def.key {
        "performance_hud" => "HUD de desempenho",
        "resolution" => "Resolução",
        "display_mode" => "Modo de janela",
        "frame_rate" => "Limite de FPS",
        "upscaler" => "Reconstrução",
        "upscaler_mode" => "Qualidade",
        "upscaler_sharpening" => "Nitidez",
        "upscaler_sharpener" => "Filtro de nitidez DLSS",
        "frame_generation" => "Geração de quadros",
        "frame_generator" => "Gerador de quadros",
        "frame_warp" => "Reflex 2 Frame Warp",
        "texture_detail" => "Texturas",
        "depth_of_field" => "Profundidade de campo",
        "vignette" => "Vinheta",
        "aim_vignette" => "Vinheta de mira e velocidade",
        "dark_edges" => "Bordas escuras",
        "heat_haze" => "Distorção de calor",
        "draw_scale" => "Distância de desenho",
        "crowd_density" => "Densidade de pedestres",
        "traffic_density" => "Densidade de tráfego",
        "scaling_mode" => "Escala de renderização",
        "taa" => "Antisserrilhamento temporal",
        "motion_blur" => "Desfoque de movimento",
        "motion_blur_limit" => "Limite do desfoque",
        "motion_blur_scale" => "Intensidade do desfoque",
        "sync_interval" => "Intervalo de sincronização",
        _ => pt::experimental(def.key).map_or(def.label, |t| t.0),
    }
}

fn setting_help(def: &Setting) -> &'static str {
    match def.key {
        "performance_hud" => "Exibe o HUD de desempenho. F9 alterna entre desligado, compacto e detalhado.",
        "resolution" => "Resolução de saída da janela, dos buffers de apresentação e dos alvos que usam esse tamanho. A resolução interna é uma fração da saída.",
        "display_mode" => "Alterna entre janela e tela inteira sem bordas com Alt+Enter.",
        "hdr" => "Saída HDR10 (BT.2020 PQ). Requer HDR ativado no Windows para a tela em uso. Usa SDR se o HDR estiver indisponível.",
        "frame_rate" => "Quadros por segundo que o jogo tenta atingir. Define o intervalo de quadro solicitado e o passo mínimo do relógio do jogo.",
        "upscaler" => "Por padrão, usa DLSS se a placa for compatível e FSR nas demais. A reconstrução pode usar NVIDIA DLSS ou AMD FSR (FSR 4 nas placas AMD compatíveis, FSR 3.1 nas demais). Desligado usa a reconstrução do jogo, com resolução interna de 2/3 da saída.",
        "upscaler_mode" => "Escala de cada lado da imagem com DLSS ou FSR: nativa 1,0 (DLAA no DLSS, Native AA no FSR, só Series X e com maior uso de VRAM), Ultraqualidade 0,77, Qualidade 0,667, Equilibrado 0,58, Desempenho 0,5 e Ultradesempenho 0,333. Arredonda para o múltiplo de 16 pixels mais próximo.",
        "upscaler_sharpening" => "Nitidez da imagem reconstruída (desligada a 1,0). DLSS usa AMD RCAS ou CAS, FSR usa o próprio RCAS e a reconstrução do jogo não aplica esse filtro.",
        "upscaler_sharpener" => "Filtro de nitidez do DLSS. AMD RCAS reduz halos e ruído (padrão). AMD CAS ajusta o microcontraste. Muda durante o jogo.",
        "ray_reconstruction" => "Usa DLSS para reduzir ruído em reflexos e sombras com ray tracing. Requer nvngx_dlssd.dll. Os filtros espaciais do jogo são definidos na inicialização.",
        "frame_generation" => "Insere de um a três quadros entre os quadros do jogo (2x a 4x). XeFG suporta 2x nesta configuração. Requer um reconstrutor ativo.",
        "frame_generator" => "Escolhe DLSS, FSR ou XeSS para gerar quadros. XeSS precisa de libxess_fg.dll e libxell.dll na pasta xess.",
        "reflex" => "Em placas NVIDIA, o driver adia o início de cada quadro até a GPU poder processá-lo, reduzindo o atraso dos comandos. Boost também mantém a GPU no clock mais alto.",
        "frame_warp" => "Experimental. Reflex 2 Frame Warp requer nvngx_latewarp.dll em dlss/ ou streamline/. Ajusta o quadro 3D à mira mais recente antes de exibi-lo e preserva o HUD. Funciona melhor com FPS alto e sem geração de quadros. Desligado por padrão.",
        "texture_detail" => "Usa texturas carregadas um ou dois níveis abaixo dos que o jogo solicita, em qualquer distância. Cada nível a menos poupa cerca de 3/4 da memória das texturas mais próximas. Veja a VRAM no F9.",
        "depth_of_field" => "Experimental. Desligado remove o desfoque de profundidade de campo e mantém tudo em foco.",
        "vignette" => "Experimental. Desligado mantém os cantos claros e deixa o passe final um pouco mais lento.",
        "aim_vignette" => "Experimental, apenas na versão 1.0.2.1. Desligado remove a vinheta escura ao mirar ou se mover rápido. A exposição permanece como está.",
        "dark_edges" => "Experimental e parcial. Religue se aparecerem blocos quadrados. Desligado mantém claras as bordas superior, inferior e laterais.",
        "heat_haze" => "Experimental. Desligado remove a distorção do ar quente e preserva o céu e a atmosfera.",
        "draw_scale" => "Ajusta as distâncias de detalhe de objetos e vegetação. Abaixo de 100%, descarta mais objetos pequenos para reduzir chamadas de desenho na CPU em tempo real.",
        "crowd_density" => "Ajusta em tempo real a densidade de pedestres e de eventos de ambiente (0% a 150%) para controlar o custo de IA e desenho na CPU. Versão 1.0.2.1.",
        "traffic_density" => "Ajusta em tempo real a densidade de veículos em circulação e estacionados (0% a 150%) para controlar o custo de simulação e desenho na CPU. Versão 1.0.2.1.",
        "scaling_mode" => "Resolução interna do jogo como fração da resolução de saída. DLSS e FSR usam a escala do modo de reconstrução.",
        "taa" => "Antisserrilhamento temporal do jogo. 0 desliga. Acima de 0 liga. O padrão do jogo é 1.",
        "motion_blur" => "Controla o desfoque de movimento do jogo.",
        "motion_blur_limit" => "Limita o comprimento máximo do rastro de desfoque. O padrão do jogo é 16.",
        "motion_blur_scale" => "Multiplica o comprimento do rastro de desfoque. O padrão do jogo é 1.",
        "gamma" => "Gamma da imagem. O valor padrão do jogo, 15, equivale a 2,4 (gamma x 0,0533 + 1,6).",
        "sync_interval" => "Número de atualizações da tela por quadro. Só define o FPS com Limite de FPS em 0.",
        _ => pt::experimental(def.key).map_or(def.about, |t| t.1),
    }
}

fn binding_label(key: &str, label: &'static str) -> &'static str {
    match key {
        "MoveUp" => "Avançar / Acelerar",
        "MoveDown" => "Recuar / Frear",
        "MoveLeft" => "Mover / Virar à esquerda",
        "MoveRight" => "Mover / Virar à direita",
        "Sprint" => "Corrida automática",
        "RT" => "Atirar / Gatilho direito",
        "LT" => "Mirar / Gatilho esquerdo",
        "A" => "Correr / Confirmar (A)",
        "B" => "Recarregar / Voltar (B)",
        "X" => "Pular / Golpear (X)",
        "Y" => "Entrar / Sair do veículo (Y)",
        "LB" => "Roda de armas (LB)",
        "RB" => "Cobertura / Tiro no carro",
        "LS" => "Agachar / Buzinar (LS)",
        "RS" => "Olhar para trás (RS)",
        "Focus" => "Foco / Ação especial (LS+RS)",
        "Menu" => "Pausar / Menu (Start)",
        "View" => "Câmera / Mapa (View)",
        "DpadUp" => "Direcional ↑ / Celular",
        "DpadDown" => "Direcional ↓",
        "DpadLeft" => "Direcional esquerdo",
        "DpadRight" => "Direcional direito / Ação",
        "Handbrake" => "Freio de mão (A)",
        "AircraftYawLeft" => "Guinada à esquerda (X)",
        "AircraftYawRight" => "Guinada à direita (B)",
        "Headlights" => "Faróis",
        "QuickThrow" => "Arremesso rápido / Detonar",
        "SwitchShoulder" => "Trocar ombro da câmera",
        "Dive" => "Mergulhar",
        "VehicleAim" => "Mirar em veículo",
        "RightStickMouse" => "Mouse no analógico direito",
        "LookUp" => "Analógico direito ↑",
        "LookDown" => "Analógico direito ↓",
        "LookLeft" => "Analógico direito à esq.",
        "LookRight" => "Analógico direito à dir.",
        _ => label,
    }
}

fn control_view(r: ControlRow) -> (&'static str, String, &'static str, Tone, &'static str) {
    let (label, value, about) = match r {
        ControlRow::AimSensitivity => (
            "Sensibilidade de mira",
            display_value(&format!("{:.4}", mnk::aim_sensitivity())),
            "Sensibilidade nativa do mouse em 1:1 (rad/contagem). [ e ] ajustam durante o jogo.",
        ),
        ControlRow::StickSensitivity => (
            "Sensibilidade do analógico",
            display_value(&format!("{:.3}", mnk::stick_sensitivity())),
            "Velocidade do mouse ao emular o analógico direito na roda de armas e com Alt (RightStickMouse).",
        ),
        ControlRow::InvertY => (
            "Inverter eixo Y",
            display_value(if mnk::invert_y() { "on" } else { "off" }),
            "Inverte a mira vertical do mouse em 1:1.",
        ),
        ControlRow::SprintMode => (
            "Modo de corrida",
            display_value(mnk::sprint_mode().as_str()),
            "A corrida automática pode repetir ou manter o botão A. As opções do analógico esquerdo (LS) usam o perfil Standard FPS.",
        ),
        ControlRow::KeyboardDriving => (
            "Dirigir pelo teclado",
            display_value(if mnk::keyboard_driving_setting() { "on" } else { "off" }),
            "W/S acelera e freia, Shift/Ctrl inclina, Espaço aciona o freio de mão (pula em barcos) e Q/E faz a guinada no ar. F5 alterna.",
        ),
        ControlRow::VehicleAutoCenter => (
            "Centralizar câmera",
            match mnk::vehicle_auto_center_mode() {
                AutoCenterMode::Off => "Desligado",
                AutoCenterMode::Auto => "Auto (1,5 s)",
                AutoCenterMode::On => "Ligado",
            }.to_owned(),
            "Câmera de veículos: automático pausa por 1,5 s após mover o mouse, desligado não centraliza e ligado segue o padrão do jogo. F8 alterna.",
        ),
        ControlRow::NativeActions => (
            "Ações nativas de PC",
            display_value(if mnk::native_actions_enabled() { "on" } else { "off" }),
            "Ações nativas de PC: roda troca arma, H faróis, G arremesso rápido, X troca de ombro, Ctrl mergulho e botão direito mira no carro.",
        ),
        ControlRow::WheelWeaponSwitch => (
            "Roda do mouse troca arma",
            display_value(if mnk::wheel_weapon_switch_enabled() { "on" } else { "off" }),
            "A roda do mouse alterna armas a pé e itens na roda de armas, preservando o zoom do mapa e os comandos dos menus.",
        ),
        ControlRow::PromptStyle => (
            "Ícones dos comandos",
            display_value(mnk::prompt_mode().as_str()),
            "Escolha os ícones de teclado, Xbox ou PlayStation. No modo automático, o jogo exibe teclas de PC com bindings.ini.",
        ),
        ControlRow::Bind(i) => {
            let m = mnk::CONTROLS[i];
            return (binding_label(m.key, m.label), display_value(&mnk::format_binding(m.key)), "Vínculo", Tone::Dim, pt::binding(m.key, m.about));
        }
        ControlRow::ResetDefaults => (
            "Restaurar controles padrão",
            display_value("press Enter"),
            "Restaura os ajustes de mouse e teclado e as teclas padrão em bindings.ini.",
        ),
    };
    let when = if matches!(r, ControlRow::PromptStyle)
        || matches!(r, ControlRow::VehicleAutoCenter) && !crate::vehicle::auto_center_hook_active()
    {
        When::Start("")
    } else {
        When::Now
    };
    let (timing, tone) = timing(when);
    (label, value, timing, tone, about)
}

fn controls_panel(s: &State) -> overlay::Panel {
    let list = control_rows();
    let at = s.menu.cursor[CONTROLS_PAGE].min(list.len().saturating_sub(1));
    let top = s.menu.top[CONTROLS_PAGE];
    let mode = match (s.menu.rebind, s.menu.edit) {
        (Some(Rebind { wait_release: true, .. }), _) => Mode::Release,
        (Some(_), _) => Mode::Capture,
        (None, Some(_)) => Mode::Edit,
        _ => Mode::Browse,
    };
    let options = list
        .iter()
        .enumerate()
        .skip(top)
        .take(VISIBLE)
        .map(|(i, &item)| {
            let (label, mut value, mut timing, mut tone, _) = control_view(item);
            if i == at {
                match mode {
                    Mode::Release | Mode::Capture => {
                        value = if mode == Mode::Release { "Solte o botão" } else { "Pressione a tecla" }.to_owned();
                        timing = "Captura";
                        tone = Tone::Later;
                    }
                    Mode::Edit => {
                        let choice = display_value(&control_choice_text(item, s.menu.edit.unwrap()));
                        value = format!("< {choice} >");
                    }
                    Mode::Browse => {}
                }
            }
            OptionRow { label: label.into(), value, timing, tone }
        })
        .collect();
    let selected = list.get(at).copied();
    let about = selected.map_or("", |item| control_view(item).4);
    let effect = if s.menu.rebind.is_some() {
        "Use uma tecla ou um botão do mouse (Mouse1 a Mouse5). Esc cancela. Delete limpa o vínculo.".to_owned()
    } else if let Some(ControlRow::Bind(i)) = selected {
        format!("Padrão: {}. Aplica na hora e salva em bindings.ini.", display_value(mnk::CONTROLS[i].default_text))
    } else {
        let timing = if selected.is_some_and(|item| control_view(item).3 == Tone::Later) {
            "Aplica na próxima inicialização"
        } else {
            "Aplica na hora"
        };
        format!("{timing} e salva em bindings.ini. Atalhos: F5 (a pé), F6 (cursor), F8 (câmera), [ e ] (mira).")
    };
    let status = s.menu.note.clone().unwrap_or_else(|| match mnk::bindings_path() {
        Some(p) => format!("Arquivo: {}", p.display()),
        None => "Mouse e teclado inativos (LARP_MNK=0, Enabled=0 ou bindings.ini inválido).".to_owned(),
    });
    view::panel(View {
        page: CONTROLS_PAGE,
        banner: "Mouse e teclado · Use o perfil Clássico no jogo",
        first: top,
        selected: at,
        total: list.len(),
        options,
        detail: Detail { about, effect, status },
        mode,
        action: match selected {
            Some(ControlRow::Bind(_)) => "Vincular",
            Some(ControlRow::ResetDefaults) => "Restaurar",
            _ => "Editar",
        },
    })
}

fn incompatibility(s: &State) -> Option<&'static str> {
    if !super::next_ini() { return None; }
    let value = |target| s.opts.iter().find(|o| o.def.target == target)
        .and_then(|o| o.wanted.map(|i| o.def.choices[i].value));
    let up = value(Target::Upscaler);
    let fg = value(Target::FrameGeneration).unwrap_or(0.0);
    let generator = value(Target::FrameGenerator);
    if value(Target::FrameWarp) == Some(1.0)
        && (up.is_some_and(|v|v!=1.0) || value(Target::Reflex)==Some(0.0)) {
        return Some("Frame Warp requer DLSS e Reflex ligado ou Boost.");
    }
    combination_warning(up, generator, fg, value(Target::RayReconstruction) == Some(1.0))
}

fn combination_warning(up: Option<f64>, generator: Option<f64>, fg: f64, rr: bool) -> Option<&'static str> {
    if rr && up.is_some_and(|v| v != 1.0) {
        Some("Ray Reconstruction requer DLSS. Escolha DLSS ou desligue RR.")
    } else if fg > 0.0 && up == Some(0.0) {
        Some("Geração de quadros requer um reconstrutor ativo.")
    } else if fg > 1.0 && generator == Some(3.0) {
        Some("XeFG suporta apenas 2x nesta configuração. Escolha 2x ou outro gerador.")
    } else { None }
}

fn settings_panel(s: &State, page: usize) -> overlay::Panel {
    let list = on_page(s, page);
    let at = s.menu.cursor[page].min(list.len().saturating_sub(1));
    let top = s.menu.top[page];
    let options = list
        .iter()
        .enumerate()
        .skip(top)
        .take(VISIBLE)
        .map(|(i, &o)| {
            let opt = &s.opts[o];
            let (value, timing, tone) = if let Some((text, _)) = &opt.env {
                (display_value(text), "Ambiente", Tone::Fixed)
            } else {
                let (timing, tone) = timing(opt.when(s.live));
                let value = match s.menu.edit.filter(|_| i == at) {
                    Some(edit) => format!("< {} >", display_value(&opt.text(pick(edit)))),
                    None => display_value(&opt.text(opt.wanted)),
                };
                (value, timing, tone)
            };
            OptionRow { label: setting_label(opt.def).into(), value, timing, tone }
        })
        .collect();
    let selected = list.get(at).map(|&o| &s.opts[o]);
    let (effect, state_line) = match selected {
        Some(o) => match (&o.env, o.def.env) {
            (Some((text, _)), Some(var)) => (
                format!("Valor fixado no ambiente: {var}={text}. O arquivo não tem efeito nesta opção."),
                String::new(),
            ),
            _ => {
                let when = o.when(s.live);
                let running = if o.wanted != o.running && matches!(when, When::Start(_)) {
                    format!("Em uso nesta execução: {}.", display_value(&o.text(o.running)))
                } else {
                    super::ours_status(o.def.target)
                };
                let hint = when_help(when);
                (hint, running)
            }
        },
        None => (String::new(), String::new()),
    };
    let status = if s.manager.is_none() && selected.is_some_and(|o| o.def.target.in_block()) {
        "Esta versão não tem hooks para aplicar as configurações do jogo.".to_owned()
    } else {
        s.menu.note.clone().or_else(|| incompatibility(s).map(str::to_owned)).unwrap_or(state_line)
    };
    view::panel(View {
        page,
        banner: match PAGES[page] {
            Page::Picture => "Ajustes de imagem e renderização",
            Page::Untested => "O efeito destas opções pode variar neste PC.",
        },
        first: top,
        selected: at,
        total: list.len(),
        options,
        detail: Detail { about: selected.map_or("", |o| setting_help(o.def)), effect, status },
        mode: if s.menu.edit.is_some() { Mode::Edit } else { Mode::Browse },
        action: if selected.is_some_and(|o| o.env.is_some()) { "Ver bloqueio" } else { "Editar" },
    })
}

pub(super) fn show_if_open(s: &State) {
    if s.menu.open { show(s); }
}

/// Publishes a fresh panel from the current selection and edit state.
pub(super) fn show(s: &State) {
    overlay::show(if s.menu.page == CONTROLS_PAGE {
        controls_panel(s)
    } else {
        settings_panel(s, s.menu.page)
    });
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    #[ignore = "run separately with LARP_NEXT_INI=1 and a disposable profile"]
    fn next_ini_round_trip() {
        assert!(super::super::next_ini());
        let path = std::env::temp_dir().join(format!("sant-ini-{}.ini", std::process::id()));
        let txt = "\u{feff}[picture]\r\nresolution = 1920x1080\r\nframe_rate = 60\r\nupscaler = dlss\r\nupscaler_mode = ultra quality\r\nframe_generator = xess\r\nframe_generation = 2x\r\nray_reconstruction = on\r\nframe_warp = on\r\nreflex = boost\r\nperformance_hud = compact ; manter\r\n[other]\r\nperformance_hud = foreign\r\n";
        std::fs::write(&path, txt).unwrap();
        super::super::load(path.clone());
        assert_eq!(super::super::output_size(),Some((1920,1080)));
        assert_eq!(larp_gpu::overlay::perf::size(),larp_gpu::overlay::perf::Size::Simple);
        std::fs::write(&path,format!("{txt}unknown = keep\r\n")).unwrap();
        super::super::toggle_performance_hud();
        {
            let mut guard=state();
            let s=guard.as_mut().unwrap();
            for (key,value) in [("resolution","2560x1440"),("upscaler","xess"),("frame_rate","40"),
                ("upscaler_mode","quality"),("ray_reconstruction","off"),("frame_warp","off"),
                ("frame_generator","dlss"),("frame_generation","3x"),("reflex","on"),("performance_hud","off")] {
                let i=on_page(s,0).into_iter().find(|&i|s.opts[i].def.key==key).expect(key);
                assert!(s.opts[i].env.is_none(),"{key}");
                let pick=super::super::parse(s.opts[i].def,value).unwrap();
                change(s,i,pick);
                assert_eq!(s.opts[i].wanted,pick,"{key}");
                assert!(std::fs::read_to_string(&path).unwrap().contains(&format!("{key} = {value}")));
            }
        }
        let final_text=std::fs::read_to_string(&path).unwrap();
        assert!(final_text.starts_with("\u{feff}[picture]\r\n"));
        assert!(final_text.contains("performance_hud = off ; manter"));
        assert!(final_text.contains("performance_hud = foreign\r\nunknown = keep"));
        super::super::load(path.clone());
        assert_eq!(super::super::output_size(),Some((2560,1440)));
        assert_eq!(larp_gpu::overlay::perf::size(),larp_gpu::overlay::perf::Size::Off);
        println!("F9/F10 round-trip: {}",path.display());
    }

    #[test]
    fn next_combination_warnings_allow_recovery() {
        assert!(combination_warning(Some(3.0), Some(3.0), 1.0, true).is_some());
        assert!(combination_warning(Some(1.0), Some(3.0), 1.0, true).is_none());
        assert!(combination_warning(Some(0.0), Some(1.0), 1.0, false).is_some());
        assert!(combination_warning(Some(3.0), Some(3.0), 2.0, false).is_some());
        assert!(combination_warning(Some(3.0), Some(3.0), 1.0, false).is_none());
        assert!(combination_warning(Some(1.0), Some(1.0), 3.0, false).is_none());
    }

    #[test]
    fn the_screen_effects_keep_their_experimental_warning() {
        for key in ["depth_of_field", "vignette", "aim_vignette", "dark_edges", "heat_haze"] {
            let def = larp_game::settings::SETTINGS.iter().find(|s| s.key == key).expect(key);
            assert!(setting_help(def).starts_with("Experimental"), "{key}");
        }
    }

    #[test]
    fn hidden_camera_keeps_legacy_state_and_hotkey() {
        let _camera = crate::firstperson::TEST_CAMERA.lock().unwrap();
        let path = std::env::temp_dir().join(format!("sant-camera-{}.ini", std::process::id()));
        let original = "[picture]\nfirst_person = 1 ; saved\nunknown = keep\n";
        assert!(!super::super::file::default_text().contains("first_person"));
        std::fs::write(&path, original).unwrap();
        super::super::load(path.clone());
        assert!(crate::firstperson::on());
        assert_eq!(std::fs::read_to_string(&path).unwrap(), original);
        let press = |key| {
            input(key, true);
            input(0, false);
        };
        press(TOGGLE);
        {
            let mut guard = state();
            let s = guard.as_mut().unwrap();
            let list = on_page(s, 0);
            assert_eq!(list.len(), 27);
            assert!(list.iter().all(|&i| s.opts[i].def.target != Target::FirstPerson));
            assert_eq!(on_page(s, 1).len() + list.len(), s.opts.len() - 4);
            act_on(s, UP);
            assert_eq!(s.menu.cursor[0], list.len() - 1);
            act_on(s, DOWN);
            assert_eq!(s.menu.cursor[0], 0);
            act_on(s, PREV_PAGE);
            assert_eq!(s.menu.page, CONTROLS_PAGE);
            s.menu.rebind = Some(Rebind { control_idx: 0, wait_release: true });
        }
        assert!(input_with_keys(FIRST_PERSON, true, &[0x76]));
        input(0, false);
        assert!(input_with_keys(BACK, true, &[0x1b]));
        input(0, false);
        assert!(crate::firstperson::on());
        input(FIRST_PERSON, true);
        input(FIRST_PERSON, true);
        input(0, false);
        assert!(!crate::firstperson::on());
        press(TOGGLE);
        press(FIRST_PERSON);
        assert!(crate::firstperson::on());
        let saved = std::fs::read_to_string(&path).unwrap();
        assert!(saved.contains("unknown = keep"));
        assert_eq!(saved.matches("first_person").count(), 1);
        assert!(saved.contains("first_person = on"));
        press(FIRST_PERSON);
        assert!(!crate::firstperson::on());
        *state() = None;
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn localized_defaults_and_help() {
        assert_eq!(display_value("default (borderless)"), "Padrão (Sem bordas)");
        assert_eq!(display_value("title (medium)"), "Padrão do jogo (Média)");
        for item in larp_game::settings::SETTINGS {
            if item.page == Page::Untested && !item.at_launch() && !item.ini_only() {
                assert!(pt::experimental(item.key).is_some(), "{}", item.key);
            }
        }
        for item in mnk::CONTROLS {
            assert!(!pt::binding(item.key, "").is_empty(), "{}", item.key);
        }
    }
}
