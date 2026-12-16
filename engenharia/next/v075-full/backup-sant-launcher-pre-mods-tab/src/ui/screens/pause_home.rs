//! Menu inicial, com uma ação principal e o estado da próxima partida.

use crate::core::model::{LaunchMode, NextMods, NextSave};
use crate::input::{NavAction, PromptStyle};
use crate::ui::components::*;
use crate::ui::icons::{PauseIcon, PromptGlyph};
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen, console_label};
use eframe::egui::{self, Align, Id, Layout, Rect, Ui, pos2};

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let rail_w = (screen.width() * 0.285).clamp(285.0, 385.0);
    let rail = Rect::from_min_max(screen.min, pos2(screen.left() + rail_w, screen.bottom()));
    let version = app.active_version().clone();
    let fork = version.entry.forks.is_some();
    let next = version.entry.is_sant_vi_next();
    let can_change = next && !app.is_busy() && !app.system.runtime_running && app.portable.dialog.is_none();
    let mut restore = false;
    let selected_warm = app.selected_manifest().warm;
    let must_warm = !fork && !selected_warm && version.entry.supports_preload();
    let mode = if must_warm { LaunchMode::Preload } else { LaunchMode::Play };
    let stopping = app.can_stop();
    let action_label = if stopping { "Encerrar jogo" } else if must_warm { "Aquecer para jogar" } else { "Jogar" };
    let blocked = if stopping { None } else { app.launch_block_reason(mode) };
    let nav = [
        PauseNavItem { icon: PauseIcon::Play, label: "Início / Jogar", badge: None },
        PauseNavItem { icon: PauseIcon::Settings, label: "Gráficos e Vídeo", badge: None },
        PauseNavItem { icon: PauseIcon::Versions, label: "Versões", badge: None },
        PauseNavItem { icon: PauseIcon::Cache, label: "Ferramentas e Diagnóstico", badge: None },
        PauseNavItem { icon: PauseIcon::Cache, label: "Saves e Cache", badge: None },
        PauseNavItem { icon: PauseIcon::Profiles, label: "Perfis", badge: None },
    ];
    let mut activate = None;
    let mut primary = false;
    let mut open_update = None;
    let mut quick_action = None;

    for action in actions {
        match action {
            NavAction::PrevTab if can_change => app.next_save = NextSave::Personal,
            NavAction::NextTab if can_change => app.next_save = NextSave::Test70,
            NavAction::PrevGroup if can_change => app.next_mods = NextMods::Disabled,
            NavAction::NextGroup if can_change => app.next_mods = NextMods::Kerosene,
            NavAction::SquareAction if can_change && app.next_save == NextSave::Test70 => restore = true,
            NavAction::Up | NavAction::Down => {
                let len = nav.len();
                if app.pause_right_focus {
                    app.pause_right_focus = false;
                    app.pause_nav_idx = if *action == NavAction::Down { 1 } else { len - 1 };
                } else {
                    let delta = if *action == NavAction::Down { 1 } else { len - 1 };
                    app.pause_nav_idx = (app.pause_nav_idx + delta) % len;
                }
                app.motion.on_row_change();
            }
            NavAction::Right | NavAction::Left => {
                app.pause_right_focus = *action == NavAction::Right;
                app.motion.on_row_change();
            }
            NavAction::Confirm if app.pause_right_focus => primary = true,
            NavAction::Confirm => activate = Some(app.pause_nav_idx),
            NavAction::TriangleAction => secondary(app),
            NavAction::Back if app.pause_right_focus => app.pause_right_focus = false,
            NavAction::Back if !app.is_busy() => ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close),
            _ => {}
        }
    }

    let (clicked, _) = gta_pause_sidebar(ui, rail, &nav, app.pause_nav_idx, !app.pause_right_focus, "", &app.motion);
    if let Some(index) = clicked {
        app.pause_nav_idx = index;
        app.pause_right_focus = false;
        activate = Some(index);
    }

    let content = Rect::from_min_max(
        pos2(rail.right() + 27.0, screen.top() + 53.0),
        pos2(screen.right() - 38.0, screen.bottom() - 66.0),
    );
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(content), |ui| {
        ui.with_layout(Layout::top_down(Align::RIGHT), |ui| {
            let status = if version.entry.estado == "em-uso" { "VERSÃO DE USO" }
                else if fork { "FORK DE TERCEIROS" } else { "VERSÃO DE TESTE" };
            ui.label(egui::RichText::new(status).font(font_cond_semi(15.5)).color(TEXT_SECONDARY));
            ui.label(egui::RichText::new(&version.entry.nome).font(font_cond_bold(31.0)).color(VICE_MAGENTA));
            let summary = format!("{} · {} · {} · FG {}",
                console_label(&app.active_console), app.display_resolution(),
                app.image_summary(), app.current_fg_summary());
            ui.label(egui::RichText::new(summary).font(font_body(15.0)).color(TEXT_PRIMARY));
            if let Some(warning) = app.environment_warning() {
                ui.add_space(4.0);
                gta_notice_strip(ui, STATE_WARN, "AMBIENTE", warning);
                ui.add_space(4.0);
            } else {
                ui.add_space(26.0);
            }
            let width = content.width().min(425.0);
            ui.allocate_ui_with_layout(egui::vec2(width, 0.0), Layout::top_down(Align::Min), |ui| {
                ui.set_width(width);
                if next {
                    ui.add_enabled_ui(can_change, |ui| {
                        let (save_hint, mods_hint) = match app.prompt_style() {
                            PromptStyle::Keyboard => ("Q / E", "PgUp / PgDn"),
                            PromptStyle::PlayStation => ("L1 / R1", "L2 / R2"),
                            PromptStyle::Xbox => ("LB / RB", "LT / RT"),
                        };
                        ui.spacing_mut().item_spacing.x = 6.0;
                        ui.spacing_mut().button_padding.x = 5.0;
                        ui.horizontal(|ui| {
                            selector_title(ui, "Save:");
                            for profile in [NextSave::Personal, NextSave::Test70] {
                                let selected = app.next_save == profile;
                                let accent = if profile == NextSave::Test70 { STATE_WARN } else { VICE_PINK };
                                if selector_button(ui, profile.label(), selected, accent, profile == NextSave::Test70) {
                                    app.next_save = profile;
                                }
                            }
                            ui.label(egui::RichText::new(save_hint).font(font_cond_semi(14.0)).color(TEXT_SECONDARY));
                        });
                        ui.horizontal(|ui| {
                            selector_title(ui, "Mods / Trainer:");
                            for mods in [NextMods::Disabled, NextMods::Kerosene] {
                                let enabled = mods == NextMods::Kerosene;
                                let accent = if enabled { STATE_WARN } else { VICE_PINK };
                                if selector_button(ui, mods.label(), app.next_mods == mods, accent, enabled) {
                                    app.next_mods = mods;
                                }
                            }
                            ui.label(egui::RichText::new(mods_hint).font(font_cond_semi(14.0)).color(TEXT_SECONDARY));
                        });
                    });
                    ui.add_space(4.0);
                }
                let play = gta_action_row(ui, Id::new("home_play"), action_label, "", Some(VICE_PINK),
                    app.pause_right_focus, blocked.is_none(), &app.motion);
                if play.clicked {
                    app.pause_right_focus = true;
                    primary = true;
                }
                if ui.add_enabled(app.launch_block_reason(LaunchMode::DryRun).is_none(), egui::Button::new("Testar configuração · modo seco")).clicked() { quick_action = Some(3); }
                if next && app.next_save == NextSave::Test70 {
                    let reason = app.launch_block_reason(LaunchMode::Restore70);
                    let button = ui.add_enabled(can_change && reason.is_none(), egui::Button::new("Restaurar save 70% limpo"));
                    if button.clicked() { restore = true; }
                    if let Some(reason) = reason { button.on_hover_text(reason); }
                } else if !next && (fork || app.private_save) {
                    ui.checkbox(&mut app.private_save, "Usar save isolado");
                    if app.private_save {
                        ui.horizontal_wrapped(|ui| {
                            ui.radio_value(&mut app.private_save_70, false, "Cópia do meu save");
                            ui.radio_value(&mut app.private_save_70, true, "Save de 70%");
                        });
                        if ui.button("Configurar Z-ROX").clicked() && app.capture.is_none() {
                            let dir = app.paths.launcher_root.join("mods/Z-ROX-1.17.12");
                            let result = std::process::Command::new(dir.join("Z-ROX.exe"))
                                .arg("--settings").current_dir(dir).spawn();
                            if let Err(err) = result { app.set_notice(Err(err.to_string())); }
                        }
                    }
                }
                if let Some(update) = app.management.first_available() {
                    let name = update.nome.rsplit_once(" v").map_or(update.nome.as_str(), |(name, _)| name);
                    let notice = ui.link(format!("Atualização disponível · {name} {}", update.nova));
                    if notice.clicked() { open_update = Some(update.id.clone()); }
                    crate::ui::help::tooltip(notice, "Atualizar fork");
                }
                ui.add_space(13.0);
                let (cache_title, cache_help, color) = if fork && version.manifest.warm {
                    ("AQUECIMENTO REGISTRADO", "O fork ainda pode compilar pipelines durante a partida.", STATE_OK)
                } else if selected_warm {
                    ("CACHE PRONTO", "A preparação desta configuração está disponível.", STATE_OK)
                } else if must_warm {
                    ("PRECISA AQUECER", "O cache desta configuração precisa ser preparado antes da partida. Consulte Ajuda para ver o tempo e o impacto.", STATE_WARN)
                } else if fork && version.entry.supports_preload() {
                    ("CACHE PRÓPRIO", "Aquecer é opcional. A primeira partida pode levar mais tempo enquanto prepara shaders e pipelines.", TEXT_SECONDARY)
                } else {
                    ("PREPARAÇÃO AUTOMÁTICA", "O runtime prepara o cache durante a primeira partida.", TEXT_SECONDARY)
                };
                gta_notice_strip(ui, color, cache_title, cache_help);
                if fork && !version.manifest.warm
                    && let Ok(warning) = std::fs::read_to_string(version.manifest.cache_dir.join("preload-divergencia.txt"))
                {
                    ui.colored_label(STATE_WARN, warning);
                }
                ui.add_space(10.0);
                ui.label(egui::RichText::new("ACESSO RÁPIDO").font(font_cond_semi(14.0)).color(TEXT_SECONDARY));
                ui.horizontal_wrapped(|ui| {
                    if ui.button("Abrir cache").clicked() { quick_action = Some(0); }
                    if ui.button("Abrir saves").clicked() { quick_action = Some(1); }
                    if ui.add_enabled(app.launch_block_reason(LaunchMode::Backup).is_none(), egui::Button::new("Fazer backup")).clicked() { quick_action = Some(2); }
                });
                ui.add_space(8.0);
                if let Some((error, notice)) = &app.notice {
                    gta_notice_strip(ui, if *error { STATE_ERR } else { STATE_INFO },
                        if *error { "AVISO" } else { "ATUALIZADO" }, notice);
                    ui.add_space(10.0);
                } else if let Some(reason) = &blocked {
                    gta_notice_strip(ui, STATE_WARN, "ANTES DE CONTINUAR", reason);
                    ui.add_space(10.0);
                } else if app.resolution_restart_advisory {
                    gta_notice_strip(ui, VICE_PINK, "RESOLUÇÃO ALTERADA",
                        "Feche o jogo e reabra pelo lançador para aplicar a resolução.");
                    ui.add_space(10.0);
                }
                if let Some(session) = app.snap.sessions.first() {
                    let status = match session.exit_code { Some(0) => "Encerrada sem erro", Some(_) => "Erro na última sessão · consulte os logs", None => "Resultado não registrado" };
                    ui.label(egui::RichText::new(format!("ÚLTIMA SESSÃO · {status}")).font(font_cond_semi(14.0)).color(TEXT_SECONDARY));
                    if ui.button("Ver sessões e logs").clicked() { quick_action = Some(4); }
                }
                ui.label(egui::RichText::new("DESDE A ÚLTIMA PARTIDA").font(font_cond_semi(14.0)).color(TEXT_SECONDARY));
                ui.label(egui::RichText::new(app.changes_since_play()).font(font_body(13.0)).color(TEXT_MUTED));
            });
        });
    });

    let unsaved = app.has_unsaved_changes();
    let offer_warm = version.entry.supports_preload() && app.launch_block_reason(LaunchMode::Preload).is_none();
    let mut prompts = vec![
        FooterPrompt { label: if app.pause_right_focus { action_label } else { "Selecionar" },
            glyph: PromptGlyph::Confirm, enabled: !app.pause_right_focus || blocked.is_none(), id: "confirm" },
        FooterPrompt { label: if app.pause_right_focus { "Menu" } else { "Fechar" },
            glyph: PromptGlyph::Back, enabled: !app.is_busy(), id: "back" },
    ];
    if next && app.next_save == NextSave::Test70 {
        prompts.insert(0, FooterPrompt {
            label: "Restaurar 70%", glyph: PromptGlyph::Square, id: "restore",
            enabled: can_change && app.launch_block_reason(LaunchMode::Restore70).is_none(),
        });
    }
    if unsaved || offer_warm {
        prompts.insert(0, FooterPrompt {
            label: if unsaved { "Salvar" } else { "Aquecer cache" },
            glyph: PromptGlyph::Triangle,
            enabled: if unsaved { app.save_block_reason().is_none() }
                else { app.launch_block_reason(LaunchMode::Preload).is_none() },
            id: "secondary",
        });
    }
    match gta_footer_prompts(ui, screen, &prompts, app.prompt_style()) {
        Some("restore") => restore = true,
        Some("secondary") => secondary(app),
        Some("confirm") if app.pause_right_focus => primary = true,
        Some("confirm") => activate = Some(app.pause_nav_idx),
        Some("back") if app.pause_right_focus => app.pause_right_focus = false,
        Some("back") => ui.ctx().send_viewport_cmd(egui::ViewportCommand::Close),
        _ => {}
    }
    if let Some(action) = quick_action {
        match action {
            0 => { if let Err(error) = app.paths.open_folder(&version.manifest.cache_dir) { app.set_notice(Err(error)); } }
            1 => { if let Err(error) = app.paths.open_folder(&app.selected_save_dir()) { app.set_notice(Err(error)); } }
            2 => app.start_job(LaunchMode::Backup),
            3 => app.start_job(LaunchMode::DryRun),
            4 => app.go_screen(Screen::Sessions),
            _ => {}
        }
    } else if restore {
        if let Some(reason) = app.launch_block_reason(LaunchMode::Restore70) {
            app.set_notice(Err(reason));
        } else {
            app.portable.dialog = Some(crate::ui::portable::ProfileDialog::Restore70);
        }
    } else if let Some(id) = open_update {
        super::versions::open_entry(app, &id);
    } else if primary {
        if stopping {
            app.request_stop();
        } else if mode == LaunchMode::Play {
            app.request_play();
        } else {
            app.start_job(mode);
        }
    } else if let Some(index) = activate {
        match index {
            0 => app.pause_right_focus = true,
            1 => { app.settings_tab = super::settings::DISPLAY; app.settings_row = 0; app.settings_search.clear(); app.go_screen(Screen::Settings); }
            2 => { app.versions_tab = 0; app.go_screen(Screen::Versions); }
            3 => app.go_screen(Screen::Diagnostics),
            4 => app.go_screen(Screen::CacheSaves),
            5 => app.go_screen(Screen::Profiles),
            _ => {}
        }
    }
}

fn selector_title(ui: &mut Ui, title: &str) {
    ui.allocate_ui_with_layout(egui::vec2(100.0, 32.0), Layout::left_to_right(Align::Center), |ui| {
        ui.label(egui::RichText::new(title).font(font_body_semi(14.0)));
    });
}

fn selector_button(ui: &mut Ui, text: &str, selected: bool, accent: egui::Color32, wide: bool) -> bool {
    let label = egui::RichText::new(text).font(font_cond_bold(17.0))
        .color(if selected { TEXT_DARK } else { TEXT_PRIMARY });
    let button = egui::Button::new(label).corner_radius(2)
        .fill(if selected { accent } else { TAB_INACTIVE_BG });
    ui.add_sized([if wide { 140.0 } else { 92.0 }, 32.0], button).clicked()
}

fn secondary(app: &mut LauncherApp) {
    if app.has_unsaved_changes() {
        app.commit_unsaved(!app.ini_drafts.is_empty(), app.has_runtime_changes());
    } else if app.active_version().entry.supports_preload()
        && app.launch_block_reason(LaunchMode::Preload).is_none() {
        app.start_job(LaunchMode::Preload);
    }
}
