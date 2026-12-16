//! Tela 1:1 de `PERFIS` (Vice Sunset Plum) — gerenciamento de conjuntos nomeados
//! de Console (Series S/X) + Pool + `settings.ini` salvos em `perfis.json` com backup atômico.

use crate::core::capabilities::{BuildCapabilities, PROFILE_FIELDS, Support, field_support};
use crate::core::launcher::parse_vars;
use crate::core::model::{SavedProfile, Values};
use crate::core::settings_schema::{NEXT_SETTINGS, SETTINGS};
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen, console_label, pool_label};
use eframe::egui::{self, Id, Rect, ScrollArea, TextEdit, Ui, pos2};

const TABS: [&str; 2] = ["Perfis Salvos", "Guardar Perfil Atual"];

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();

    let badge = Some((
        console_label(&app.active_console),
        VICE_PINK,
    ));

    if let Some(tab) = gta_top_header(ui, screen, "Perfis de Execução", &TABS, app.profiles_tab, style, badge) {
        app.profiles_tab = tab;
        app.profiles_row = 0;
        app.motion.on_tab_change();
    }

    for &act in actions {
        let total = app.snap.profiles.len();
        app.profiles_row = app.profiles_row.min(total.saturating_sub(1));
        match act {
            NavAction::PrevTab | NavAction::NextTab => {
                app.profiles_tab = 1 - app.profiles_tab;
                app.profiles_row = 0;
                app.motion.on_tab_change();
            }
            NavAction::Up if app.profiles_tab == 0 && total > 0 => {
                app.profiles_row = if app.profiles_row == 0 {
                    total - 1
                } else {
                    app.profiles_row - 1
                };
                app.motion.on_row_change();
            }
            NavAction::Down if app.profiles_tab == 0 && total > 0 => {
                app.profiles_row = (app.profiles_row + 1) % total;
                app.motion.on_row_change();
            }
            NavAction::Confirm if app.profiles_tab == 0 && total > 0 => {
                apply_selected_profile(app);
            }
            NavAction::SquareAction if app.profiles_tab == 0 && total > 0 => {
                delete_selected_profile(app);
            }
            NavAction::TriangleAction if app.profiles_tab == 1 => {
                save_new_profile(app);
            }
            NavAction::Back => {
                app.go_screen(Screen::Pause);
                return;
            }
            _ => {}
        }
    }

    let total = app.snap.profiles.len();
    app.profiles_row = app.profiles_row.min(total.saturating_sub(1));

    let content_top = screen.top() + 94.0;
    let content_bot = screen.bottom() - 56.0;
    let left_x = screen.left() + 24.0;
    let left_w = (screen.width() * 0.48).clamp(400.0, 640.0);
    let right_x = left_x + left_w + 46.0;
    let right_w = (screen.right() - 28.0 - right_x).max(260.0);

    let left_rect = Rect::from_min_max(pos2(left_x, content_top), pos2(left_x + left_w, content_bot - 22.0));
    let right_rect = Rect::from_min_max(pos2(right_x, content_top), pos2(right_x + right_w, content_bot));

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left_rect), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        if app.profiles_tab == 0 {
            gta_section_header(ui, "PERFIS NOMEADOS EM PERFIS.JSON", 0.0);
            if app.snap.profiles.is_empty() {
                ui.add_space(12.0);
                gta_notice_strip(
                    ui,
                    TEXT_SECONDARY,
                    "NENHUM PERFIL SALVO AINDA",
                    "Use a aba «Guardar Perfil Atual» (R1 / E) para salvar combinações como «Series X 1080p Q» ou «Series S 1440p FG2».",
                );
            } else {
                ScrollArea::vertical()
                    .id_salt("profiles_list")
                    .auto_shrink([false, false])
                    .show(ui, |ui| {
                        for (idx, p) in app.snap.profiles.iter().enumerate() {
                            let hint = format!(
                                "{} · {}",
                                console_label(&p.runtime.console),
                                p.ini.get("resolution").map(String::as_str).unwrap_or("padrão")
                            );
                            let inter = gta_action_row(
                                ui,
                                Id::new(("prof_row", idx)),
                                &p.nome,
                                &hint,
                                Some(VICE_PINK),
                                idx == app.profiles_row,
                                true,
                                &app.motion,
                            ).with_help("Consultar perfil salvo", idx == app.profiles_row);
                            if inter.clicked {
                                app.profiles_row = idx;
                                app.motion.on_row_change();
                            }
                        }
                    });
            }
        } else {
            gta_section_header(ui, "GUARDAR COMBINAÇÃO ATUAL COMO PERFIL", 0.0);
            ui.add_space(8.0);
            ui.label(
                egui::RichText::new("Nome do perfil (até 80 caracteres)")
                    .font(font_body(13.5))
                    .color(TEXT_MUTED),
            );
            ui.add_space(4.0);
            let name_input = ui.add_sized(
                [ui.available_width(), 36.0],
                TextEdit::singleline(&mut app.new_profile_name)
                    .hint_text("Ex.: Series X · 1080p DLSS Qualidade · FG Off"),
            );
            if name_input.has_focus() { crate::ui::help::focus(ui.ctx(), "Nome do perfil"); }
            crate::ui::help::tooltip(name_input, "Nome do perfil");
            ui.add_space(14.0);
            let can_save = app.save_block_reason().is_none() && !app.new_profile_name.trim().is_empty();
            let inter = gta_action_row(
                ui,
                Id::new("btn_save_new_profile"),
                "Guardar perfil",
                if can_save { "SALVAR COMBINAÇÃO" } else { "INFORME UM NOME" },
                Some(if can_save { STATE_OK } else { TEXT_MUTED }),
                true,
                can_save,
                &app.motion,
            );
            if inter.clicked {
                save_new_profile(app);
            }
        }
    });

    if app.profiles_tab == 0 && total > 0 {
        paint_list_counter(
            ui.painter(),
            pos2(left_x + 4.0, content_bot - 6.0),
            app.profiles_row + 1,
            total,
        );
    }

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right_rect), |ui| {
        if let Some((error, notice)) = &app.notice {
            ui.colored_label(if *error { STATE_ERR } else { TEXT_SECONDARY }, notice);
            ui.add_space(8.0);
        }
        if app.profiles_tab == 0 && let Some(p) = app.snap.profiles.get(app.profiles_row) {
            let version = app.snap.versions.iter().find(|v| v.entry.id == p.versao)
                .map_or(p.versao.as_str(), |v| v.entry.nome.as_str());
            gta_description_header(ui, &p.nome, Some(version));
            let value = |key: &str| p.ini.get(key).map(String::as_str)
                .filter(|value| *value != "default").unwrap_or("Automático");
            ui.label(format!("{} · {}", console_label(&p.runtime.console), value("resolution")));
            let generator = saved_generator(p).unwrap_or("manter atual");
            let multiplier = p.fg.get("frame_generation").or_else(|| p.ini.get("frame_generation"))
                .map_or("manter atual", String::as_str);
            ui.label(format!("{} · {}", value("upscaler"), value("upscaler_mode")));
            ui.label(format!("Gerador {generator} · Multiplicador {multiplier}"));
            ui.add_space(6.0);
            ui.colored_label(TEXT_SECONDARY, "Aplicar com backup carrega esta combinação.");
            crate::ui::help::collapse(ui, "Mais ajustes deste perfil", &p.nome, |ui| {
                gta_kv_line(ui, "Pool de streaming", &pool_label(&p.runtime.budget), TEXT_PRIMARY);
                gta_kv_line(ui, "NVIDIA Reflex", value("reflex"), TEXT_PRIMARY);
                if p.versao == "sant-vi-next" {
                    gta_kv_line(ui, "Reflex 2 · Frame Warp", value("frame_warp"), TEXT_PRIMARY);
                    gta_kv_line(ui, "Ray Reconstruction", value("ray_reconstruction"), TEXT_PRIMARY);
                }
                gta_kv_line(ui, "Limite de FPS", p.runtime.vars.get("LARP_FRAME_RATE").map(String::as_str).unwrap_or_else(|| value("frame_rate")), TEXT_PRIMARY);
            });
        } else {
            gta_description_header(ui, "Configuração atual", Some(&app.active_version().entry.nome));
            ui.label(format!("{} · {}", console_label(&app.active_console), app.display_resolution()));
            ui.label(format!("{} · FG {}", app.image_summary(), app.current_fg_summary()));
            ui.add_space(6.0);
            ui.colored_label(TEXT_SECONDARY, if app.profiles_tab == 0 {
                "Guarde um perfil para repetir estes ajustes."
            } else {
                "O perfil será guardado com os ajustes atuais."
            });
        }
    });

    let can_edit = app.save_block_reason().is_none();
    let can_apply = total > 0 && can_edit;
    let can_create = can_edit && !app.new_profile_name.trim().is_empty();
    let prompts = if app.profiles_tab == 0 {
        vec![
            FooterPrompt {
                label: "Remover",
                glyph: PromptGlyph::Square,
                enabled: can_apply,
                id: "del",
            },
            FooterPrompt {
                label: "Aplicar com Backup",
                glyph: PromptGlyph::Confirm,
                enabled: can_apply,
                id: "apply",
            },
            FooterPrompt {
                label: "Voltar",
                glyph: PromptGlyph::Back,
                enabled: true,
                id: "back",
            },
        ]
    } else {
        vec![
            FooterPrompt {
                label: "Guardar Perfil",
                glyph: PromptGlyph::Triangle,
                enabled: can_create,
                id: "create",
            },
            FooterPrompt {
                label: "Voltar",
                glyph: PromptGlyph::Back,
                enabled: true,
                id: "back",
            },
        ]
    };

    if let Some(pid) = gta_footer_prompts(ui, screen, &prompts, style) {
        match pid {
            "apply" => apply_selected_profile(app),
            "del" => delete_selected_profile(app),
            "create" => save_new_profile(app),
            "back" => app.go_screen(Screen::Pause),
            _ => {}
        }
    }
}

fn save_new_profile(app: &mut LauncherApp) {
    if let Some(reason) = app.save_block_reason() {
        app.set_notice(Err(reason));
        return;
    }
    let res = (|| {
        let entry = &app.active_version().entry;
        let mut runtime = app.current_runtime_draft();
        if entry.is_sant_vi_next() {
            runtime.vars = parse_vars(&app.vars_editor_text)?;
            crate::core::next::validate_runtime(&entry.runtime_config(), &runtime)?;
            runtime.vars.retain(|key, _| crate::core::next::tuning_key(key));
            runtime.cache.clear();
            runtime.fg_nativo = None;
        } else {
            runtime.vars = parse_vars(&app.vars_editor_text)?;
            let (off_b, off_fps) = app.paths.read_options_ini();
            if runtime.official_budget {
                runtime.budget = off_b;
                runtime.official_budget = false;
            }
            if runtime.official_fps {
                runtime.vars.insert("LARP_FRAME_RATE".into(), off_fps);
                runtime.official_fps = false;
            }
        }
        let mut ini: Values = SETTINGS
            .iter()
            .chain(NEXT_SETTINGS.iter().filter(|_| entry.is_sant_vi_next()))
            .map(|d| (d.key.to_owned(), app.ini_draft_value(d.key).to_owned()))
            .collect();
        if entry.is_sant_vi_next() {
            ini.retain(|key, _| crate::core::settings_schema::find_setting(key)
                .is_some_and(|def| def.section != crate::core::settings_schema::SettingSection::CacheLayer));
            crate::core::next::validate(app.snap.capabilities.build(&entry.commit), &entry.exe, &ini)?;
        }
        let profile = SavedProfile {
            nome: app.new_profile_name.clone(),
            versao: app.active_version().entry.id.clone(),
            ini,
            runtime,
            fg: app.requested_fg(),
        };
        let backup = app.paths.save_profile(profile)?;
        app.new_profile_name.clear();
        app.reload_all(None, false)?;
        app.profiles_tab = 0;
        Ok(format!(
            "Perfil guardado em perfis.json (backup em {}).",
            backup.file_name().unwrap_or_default().to_string_lossy()
        ))
    })();
    app.set_notice(res);
}

fn saved_generator(profile: &SavedProfile) -> Option<&str> {
    let legacy = profile.ini.get("frame_generator").map(String::as_str);
    if profile.fg.is_empty() && legacy.is_none_or(|value| matches!(value, "dlss" | "default"))
        && let Some(mode) = profile.runtime.fg_nativo
    {
        return Some(mode.key());
    }
    profile.fg.get("frame_generator").map(String::as_str).or(legacy)
}

fn merge_portable_profile(current: &Values, chosen: &SavedProfile, build: Option<&BuildCapabilities>) -> Values {
    let mut portable = current.clone();
    for (key, value) in &chosen.ini {
        if PROFILE_FIELDS.contains(&key.as_str()) && !matches!(key.as_str(), "frame_generator" | "frame_generation")
            && field_support(build, key, value) == Support::Ready
        {
            portable.insert(key.clone(), value.clone());
        }
    }
    if let Some(value) = saved_generator(chosen) {
        portable.insert("frame_generator".into(), value.into());
    }
    if let Some(value) = chosen.fg.get("frame_generation").or_else(|| chosen.ini.get("frame_generation")) {
        portable.insert("frame_generation".into(), value.clone());
    }
    portable
}

fn apply_selected_profile(app: &mut LauncherApp) {
    if let Some(reason) = app.save_block_reason() {
        app.set_notice(Err(reason));
        return;
    }
    let Some(chosen) = app.snap.profiles.get(app.profiles_row).cloned() else {
        return;
    };
    let res = (|| {
        let version = app.snap.versions.iter().find(|v| v.entry.id == chosen.versao)
            .ok_or("A versão deste perfil está ausente do catálogo.")?;
        let ini = app.settings_for(version)?;
        let old_res = ini.value_or_default("resolution").to_owned();
        let build = app.snap.capabilities.build(&version.entry.commit);
        let next = version.entry.is_sant_vi_next();
        let portable = if next { app.portable.values.clone() } else {
            merge_portable_profile(&app.portable.values, &chosen, build)
        };
        let mut changes = chosen.ini.clone();
        if next {
            for key in ["frame_generator", "frame_generation"] {
                if let Some(value) = chosen.fg.get(key) {
                    changes.insert(key.into(), value.clone());
                }
            }
            for (key, value) in &mut changes {
                *value = crate::core::next::effective(key, value).to_owned();
            }
        }
        let restored = if next {
            crate::core::next::apply_profile(&version.entry.runtime_config(), &chosen.runtime)
        } else { chosen.runtime.clone() };
        let profile_edit = (portable != app.portable.values).then_some((&app.portable.values, &portable));
        let backup = app.paths.save_changes(
            version,
            Some((&changes, &ini.sha256)),
            Some(&restored),
            profile_edit,
            &app.snap.catalog_sha,
        )?;
        app.portable.values = portable;
        app.reload_all(Some(&chosen.versao), true)?;
        if chosen.ini.get("resolution").is_some_and(|value| *value != old_res) {
            app.resolution_restart_advisory = true;
            app.modal_resolution_prompt = true;
        }
        Ok(format!(
            "Perfil «{}» aplicado com backup em {}.",
            chosen.nome,
            backup.file_name().unwrap_or_default().to_string_lossy()
        ))
    })();
    app.set_notice(res);
}

fn delete_selected_profile(app: &mut LauncherApp) {
    if let Some(reason) = app.save_block_reason() {
        app.set_notice(Err(reason));
        return;
    }
    let Some(chosen) = app.snap.profiles.get(app.profiles_row).cloned() else {
        return;
    };
    let res = (|| {
        app.paths.delete_profile(&chosen.nome)?;
        app.reload_all(None, false)?;
        Ok(format!("Perfil «{}» removido (backup preservado).", chosen.nome))
    })();
    app.set_notice(res);
}
