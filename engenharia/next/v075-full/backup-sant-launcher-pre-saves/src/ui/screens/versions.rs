//! Catálogo por finalidade, com dados técnicos separados do perfil do console.

use crate::core::model::{LaunchMode, VersionStatus};
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::management::{OFFICIAL_ID, OFFICIAL_REPO};
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen};
use eframe::egui::{self, Id, Rect, ScrollArea, Ui, pos2};


const GROUPS: [&str; 4] = ["NOSSAS VERSÕES E OFICIAIS", "FORKS DE TERCEIROS", "TESTES DE GERAÇÃO DE QUADROS", "LARPCITY OFICIAL"];

fn group(version: &VersionStatus) -> usize {
    if version.entry.forks.as_ref().is_some_and(|fork| fork.oficial) { 3 }
    else if version.entry.forks.is_some() { 1 }
    else if matches!(version.entry.estado.as_str(), "em-uso" | "oficial") { 0 }
    else { 2 }
}

fn select(app: &mut LauncherApp, index: usize) {
    if app.selected_version == index || app.is_busy() { return; }
    app.select_version(index);
    let v = app.active_version();
    let next = if v.manifest.warm { "O cache está pronto." }
        else if v.entry.forks.is_some() { "O fork usa cache próprio." }
        else { "Escolha Aquecer cache antes da partida." };
    app.set_notice(Ok(format!("Versão selecionada: {}. {next}", v.entry.nome)));
}

pub fn catalog_position(app: &LauncherApp, id: &str) -> Option<usize> {
    let mut versions: Vec<_> = app.snap.versions.iter().collect();
    versions.sort_by_key(|version| group(version));
    versions.iter().position(|version| version.entry.id == id)
}

pub fn open_entry(app: &mut LauncherApp, id: &str) {
    if let Some(row) = catalog_position(app, id) {
        app.versions_tab = 0;
        app.versions_row = row;
        app.go_screen(Screen::Versions);
    }
}

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    if app.versions_tab == 0 {
        app.management.ensure_inventory(&app.paths.launcher_root);
    }
    let mut indexes: Vec<_> = (0..app.snap.versions.len()).collect();
    indexes.sort_by_key(|&i| group(&app.snap.versions[i]));
    let active_name = app.active_version().entry.nome.clone();
    let mut auto_scroll = false;
    let mut release_actions = Vec::new();
    let focus_id = |index: Option<&usize>, app: &LauncherApp| {
        index.map_or_else(|| OFFICIAL_ID.to_owned(), |&i| app.snap.versions[i].entry.id.clone())
    };
    let style = app.prompt_style();
    let badge = (active_name.as_str(), VICE_PINK);

    gta_top_header(ui, screen, if app.versions_tab == 0 { "Versões" } else { "Binários em disco" },
        &[], 0, style, Some(badge));
    for action in actions {
        let total = if app.versions_tab == 0 { indexes.len() + 1 } else { app.snap.binaries.len() };
        let showing = app.versions_tab == 0 &&
            app.management.release_browser.as_deref() == Some(focus_id(indexes.get(app.versions_row), app).as_str());
        if showing && matches!(action, NavAction::Up | NavAction::Down | NavAction::Confirm | NavAction::TriangleAction) {
            release_actions.push(*action);
            continue;
        }
        match action {
            NavAction::Up | NavAction::Down if total > 0 => {
                let delta = if *action == NavAction::Down { 1 } else { total - 1 };
                app.versions_row = (app.versions_row.min(total - 1) + delta) % total;
                app.motion.on_row_change();
                auto_scroll = true;
            }
            NavAction::Confirm if app.versions_tab == 0 => {
                if let Some(&index) = indexes.get(app.versions_row) { select(app, index); }
                else { app.management.show_releases(OFFICIAL_ID); }
            }
            NavAction::NextTab if app.versions_tab == 0 && !app.is_busy() => {
                let id = focus_id(indexes.get(app.versions_row), app);
                if indexes.get(app.versions_row).is_none_or(|&i| app.snap.versions[i].entry.forks.is_some()) {
                    app.management.show_releases(&id);
                }
            }
            NavAction::TriangleAction if app.versions_tab == 0 => {
                if indexes.get(app.versions_row) == Some(&app.selected_version) {
                    app.start_job(LaunchMode::Preload);
                }
            }
            NavAction::SquareAction if app.versions_tab == 0 => {
                app.go_screen(Screen::Storage);
                return;
            }
            NavAction::Back => {
                if showing {
                    app.management.release_browser = None;
                    break;
                }
                app.go_screen(if app.versions_tab == 0 { Screen::Pause } else { Screen::Diagnostics });
                return;
            }
            _ => {}
        }
    }

    let total = if app.versions_tab == 0 { indexes.len() + 1 } else { app.snap.binaries.len() };
    app.versions_row = app.versions_row.min(total.saturating_sub(1));
    let left_x = screen.left() + 24.0;
    let left_w = (screen.width() * 0.48).clamp(400.0, 640.0);
    let top = screen.top() + 94.0;
    let bottom = screen.bottom() - 56.0;
    let left = Rect::from_min_max(pos2(left_x, top), pos2(left_x + left_w, bottom - 22.0));
    let right = Rect::from_min_max(pos2(left.right() + 46.0, top), pos2(screen.right() - 28.0, bottom));

    let mut pick = None;
    let mut pick_official = false;
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        ScrollArea::vertical().id_salt(("versions_list", app.versions_tab))
            .max_height(left.height()).auto_shrink([false, false]).show(ui, |ui| {
                if app.versions_tab == 0 {
                    let mut last_group = None;
                    for (row, &index) in indexes.iter().enumerate() {
                        let v = &app.snap.versions[index];
                        let group = group(v);
                        if last_group != Some(group) {
                            gta_section_header(ui, GROUPS[group], if last_group.is_some() { 14.0 } else { 0.0 });
                            last_group = Some(group);
                        }
                        let active = index == app.selected_version;
                        let focus = row == app.versions_row;
                        let hint = match (active, v.entry.estado == "em-uso") {
                            (true, true) => "EM USO · ATIVA",
                            (true, false) => "ATIVA",
                            (false, true) => "EM USO",
                            _ => "",
                        };
                        let inter = gta_radio_row(ui, Id::new(("version", index)), &v.entry.nome,
                            hint, active, focus, &app.motion).with_help(
                                "Versões",
                                focus,
                            );
                        if let Some(update) = app.management.update(&v.entry.id) {
                            ui.horizontal(|ui| {
                                ui.add_space(14.0);
                                let label = ui.colored_label(if update.bloqueada { STATE_WARN } else { STATE_INFO }, update.badge());
                                crate::ui::help::tooltip(label, "Compatibilidade do cache");
                            });
                            ui.add_space(5.0);
                        }
                        if focus && auto_scroll { ui.scroll_to_cursor(Some(egui::Align::Center)); }
                        if inter.clicked {
                            app.versions_row = row;
                            pick = Some(index);
                        }
                    }
                    if last_group != Some(3) { gta_section_header(ui, GROUPS[3], 14.0); }
                    let focused = app.versions_row == indexes.len();
                    let official = gta_action_row(ui, Id::new(OFFICIAL_ID), "LarpCity oficial",
                        "", None, focused, true, &app.motion).with_help("LarpCity oficial", focused);
                    if auto_scroll && focused { ui.scroll_to_cursor(Some(egui::Align::Center)); }
                    if official.clicked { pick_official = true; }
                } else {
                    gta_section_header(ui, "EXECUTÁVEIS DA INSTÂNCIA PRINCIPAL", 0.0);
                    for (row, binary) in app.snap.binaries.iter().enumerate() {
                        let focus = row == app.versions_row;
                        let inter = gta_action_row(ui, Id::new(("binary", row)), &binary.folder,
                            if binary.in_catalog { "NO CATÁLOGO" } else { "" }, None,
                            focus, true, &app.motion).with_help("Binários em disco", focus);
                        if focus && auto_scroll { ui.scroll_to_cursor(Some(egui::Align::Center)); }
                        if inter.clicked {
                            app.versions_row = row;
                            app.motion.on_row_change();
                        }
                    }
                }
            });
    });
    if let Some(index) = pick {
        if app.management.release_browser.as_deref() != Some(app.snap.versions[index].entry.id.as_str()) {
            app.management.release_browser = None;
        }
        app.motion.on_row_change();
    }
    if pick_official {
        app.versions_row = indexes.len();
        app.management.show_releases(OFFICIAL_ID);
    }
    if total > 0 {
        paint_list_counter(ui.painter(), pos2(left_x + 4.0, bottom - 6.0), app.versions_row + 1, total);
    }

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right), |ui| {
        ScrollArea::vertical().id_salt("version_details").max_height(right.height()).show(ui, |ui| {
            if let Some((error, notice)) = &app.notice {
                ui.colored_label(if *error { STATE_ERR } else { TEXT_SECONDARY }, notice);
                ui.add_space(8.0);
            }
            if app.versions_tab == 0 {
                let position = indexes.get(app.versions_row);
                let id = focus_id(position, app);
                if app.management.release_browser.as_deref() == Some(id.as_str()) {
                    let repo = position.and_then(|&i| app.snap.versions[i].entry.forks.as_ref())
                        .map_or(OFFICIAL_REPO, |fork| fork.repo.as_str()).to_owned();
                    render_release_browser(app, ui, &id, &repo, &release_actions);
                    return;
                }
                if position.is_none() {
                    gta_description_header(ui, "LarpCity oficial", None);
                    ui.label("Escolha uma release oficial do GitHub. Cada instalação tem dados e cache próprios.");
                    let browse = gta_action_row(ui, Id::new(("browse", OFFICIAL_ID)), "Ver releases",
                        "", Some(VICE_PINK), true, true, &app.motion).with_help("LarpCity oficial", true);
                    if browse.clicked { app.management.show_releases(OFFICIAL_ID); }
                }
                if let Some(&index) = indexes.get(app.versions_row) {
                    let v = app.snap.versions[index].clone();
                    let selected = index == app.selected_version;
                    let category = match group(&v) {
                        0 if v.entry.estado == "em-uso" => "Versão de uso",
                        0 => "Versão oficial",
                        1 => "Fork de terceiros",
                        3 if v.entry.forks.as_ref().is_some_and(|fork| fork.previa) => "Pré-release oficial",
                        3 => "Release oficial",
                        _ => "Versão de teste",
                    };
                    gta_description_header(ui, &v.entry.nome, Some(category));
                    let blocked = crate::ui::management::retire_block(app, &v.entry.id);
                    app.management.render_retire(ui, &app.paths.launcher_root, &v.entry.id, blocked, true);
                    ui.add_space(8.0);
                    app.management.focus_update(&v.entry.id);
                    if let Some(update) = app.management.update(&v.entry.id).cloned() {
                        crate::ui::help::focus(ui.ctx(), "Compatibilidade do cache");
                        ui.colored_label(if update.bloqueada { STATE_WARN } else { STATE_INFO }, update.badge());
                        if update.bloqueada {
                            ui.label("Consulte o motivo no F1.");
                        } else {
                            ui.label(update.advice());
                            let button = gta_action_row(ui, Id::new(("update", index)),
                                &format!("Atualizar para {}", update.nova), "", Some(VICE_PINK), true,
                                !app.is_busy(), &app.motion).with_help("Compatibilidade do cache", true);
                            if button.clicked { app.management.prepare_update(&v.entry.id); }
                        }
                        ui.add_space(8.0);
                    }
                    if let Some(usage) = app.management.rows.iter().find(|row| row.id == v.entry.id) {
                        ui.colored_label(TEXT_SECONDARY, usage.time());
                    }
                    ui.label(&v.entry.descricao);
                    if group(&v) == 2 {
                        ui.label("Você também pode escolher este gerador em Configurações / Gerador de quadros.");
                    }
                    if let Some(fork) = &v.entry.forks {
                        let browse = gta_action_row(ui, Id::new(("browse", index)), "Outras versões",
                            "", Some(VICE_PINK), false, true, &app.motion).with_help("Outras versões", false);
                        if browse.clicked { app.management.show_releases(&v.entry.id); }
                        if !v.manifest.warm {
                            ui.colored_label(TEXT_SECONDARY, "Na primeira abertura, o fork prepara shaders e pipelines.");
                        }
                        crate::ui::help::tooltip(ui.hyperlink_to(if fork.oficial { "Abrir release oficial" } else { "Abrir release do fork" }, &fork.origem), "Abrir release do fork");
                    }
                    ui.add_space(9.0);
                    let cache = if v.manifest.warm { "Pronto para jogar" }
                        else if v.entry.forks.is_some() { "Cache próprio" }
                        else { "Precisa aquecer antes de jogar" };
                    gta_kv_line(ui, "Cache", cache, if v.manifest.warm { STATE_OK } else { STATE_INFO });
                    if v.entry.supports_preload() && !v.manifest.warm {
                        let blocked = app.launch_block_reason(LaunchMode::Preload);
                        let enabled = selected && blocked.is_none();
                        let warm = gta_action_row(ui, Id::new(("warm", index)), "Aquecer cache",
                            if !selected { "Selecione primeiro" } else { "" }, None,
                            false, enabled, &app.motion);
                        if warm.clicked {
                            app.start_job(LaunchMode::Preload);
                        } else if selected && let Some(reason) = blocked {
                            let label = ui.colored_label(TEXT_MUTED, &reason);
                            if reason.starts_with("Pouco espaço") {
                                crate::ui::help::tooltip(label, "Espaço livre");
                            }
                        }
                        ui.label("Prepara shaders e pipelines antes da partida. A duração depende do cache existente.");
                    }
                    ui.add_space(8.0);
                    crate::ui::help::collapse(ui, "Detalhes técnicos da versão", index, |ui| {
                        if !v.entry.estado_nota.is_empty() { ui.label(&v.entry.estado_nota); }
                        gta_kv_line(ui, "Commit", v.entry.short_commit(), TEXT_PRIMARY);
                        crate::ui::portable::show_capabilities(ui, app.snap.capabilities.build(&v.entry.commit),
                            app.snap.local_xefg.contains(&v.entry.id), app.snap.local_xess.contains(&v.entry.id));
                        if let Some(local_anr) = v.local_anr {
                            match local_anr {
                                Ok(()) if v.sha_ok => { ui.label("ANR local · variante e DLL verificadas"); }
                                Ok(()) => { ui.colored_label(STATE_WARN, "ANR local · executável base ausente ou divergente"); }
                                Err(reason) => { ui.colored_label(STATE_WARN, reason); }
                            }
                        }
                        gta_kv_line(ui, "Verificação", if v.sha_ok { "SHA-256 conferido" } else { "Executável ausente ou divergente" },
                            if v.sha_ok { STATE_OK } else { STATE_ERR });
                        ui.label(&v.entry.exe);
                        ui.label(&v.entry.sha256);
                        ui.label(v.dispatch.short_label());
                    });
                }
            } else if let Some(binary) = app.snap.binaries.get(app.versions_row) {
                gta_description_header(ui, &binary.folder, Some("Instância principal"));
                ui.label(binary.path.display().to_string());
            }
        });
    });

    let show_warm = app.versions_tab == 0 && indexes.get(app.versions_row) == Some(&app.selected_version)
        && !app.active_version().manifest.warm && app.active_version().entry.supports_preload();
    let mut prompts = vec![
        FooterPrompt { label: "Usar versão", glyph: PromptGlyph::Confirm,
            enabled: app.versions_tab == 0 && !app.is_busy() && total > 0, id: "select" },
        FooterPrompt { label: "Voltar", glyph: PromptGlyph::Back, enabled: true, id: "back" },
    ];
    if app.versions_tab == 0 {
        prompts.insert(0, FooterPrompt { label: "Armazenamento", glyph: PromptGlyph::Square,
            enabled: true, id: "storage" });
    }
    let current_id = focus_id(indexes.get(app.versions_row), app);
    let browsing = app.management.release_browser.as_deref() == Some(current_id.as_str());
    if browsing {
        prompts.retain(|prompt| prompt.id != "select");
        prompts.insert(0, FooterPrompt { label: "Ver resumo", glyph: PromptGlyph::Confirm,
            enabled: !app.management.checking_release(), id: "detail" });
        if app.management.release_detail.as_ref().is_some_and(|detail| !detail.bloqueada && detail.instalada_id.is_none()) {
            prompts.insert(0, FooterPrompt { label: "Instalar", glyph: PromptGlyph::Triangle,
                enabled: !app.management.checking_release() && !app.is_busy(), id: "install" });
        }
    } else if app.versions_tab == 0 && indexes.get(app.versions_row).is_none_or(|&i| app.snap.versions[i].entry.forks.is_some()) {
        prompts.insert(0, FooterPrompt { label: "Outras versões", glyph: PromptGlyph::R1,
            enabled: !app.is_busy(), id: "browse" });
    }
    if show_warm && !browsing {
        prompts.insert(0, FooterPrompt { label: "Aquecer cache", glyph: PromptGlyph::Triangle,
            enabled: app.launch_block_reason(LaunchMode::Preload).is_none(), id: "warm" });
    }
    match gta_footer_prompts(ui, screen, &prompts, style) {
        Some("warm") => app.start_job(LaunchMode::Preload),
        Some("browse") => app.management.show_releases(&current_id),
        Some("detail") => {
            let repo = indexes.get(app.versions_row).and_then(|&i| app.snap.versions[i].entry.forks.as_ref())
                .map_or(OFFICIAL_REPO, |fork| fork.repo.as_str());
            if let Some(tag) = app.management.tags(repo).get(app.management.release_row) {
                app.management.load_detail(&app.paths.launcher_root, &current_id, &tag.tag);
            }
        }
        Some("install") => {
            if let Some(detail) = app.management.release_detail.clone() {
                app.management.prepare_install(detail);
            }
        }
        Some("storage") => app.go_screen(Screen::Storage),
        Some("select") => {
            if let Some(&index) = indexes.get(app.versions_row) { select(app, index); }
            else { app.management.show_releases(OFFICIAL_ID); }
        }
        Some("back") if browsing => app.management.release_browser = None,
        Some("back") => app.go_screen(if app.versions_tab == 0 { Screen::Pause } else { Screen::Diagnostics }),
        _ => {}
    }
}



fn render_release_browser(app: &mut LauncherApp, ui: &mut Ui, id: &str, repo: &str, actions: &[NavAction]) {
    let official = repo == OFFICIAL_REPO;
    let topic = if official { "LarpCity oficial" } else { "Outras versões" };
    gta_description_header(ui, topic, None);
    crate::ui::help::focus(ui.ctx(), topic);
    let tags = app.management.tags(repo);
    if tags.is_empty() {
        ui.label("Ainda não há tags na consulta local.");
        if ui.add_enabled(!app.management.checking_release(), egui::Button::new("Consultar atualizações")).clicked() {
            app.management.refresh_releases(&app.paths.launcher_root);
        }
        if let Some(notice) = app.management.notice() { ui.label(notice); }
        return;
    }
    let previous_row = app.management.release_row.min(tags.len() - 1);
    let mut row = previous_row;
    let mut read = false;
    for action in actions {
        match action {
            NavAction::Up => row = (row + tags.len() - 1) % tags.len(),
            NavAction::Down => row = (row + 1) % tags.len(),
            NavAction::Confirm => read = true,
            _ => {}
        }
    }
    let label = |index: usize| {
        let tag = &tags[index];
        let installed = app.snap.versions.iter().any(|version| version.entry.forks.as_ref()
            .is_some_and(|fork| fork.repo == repo && fork.tag == tag.tag && version.entry.commit == tag.commit));
        let channel = match (tag.previa, official && index == 0 && !tag.tag.contains('-')) {
            (true, _) => " · Pré-release",
            (false, true) => " · Estável mais recente",
            _ => "",
        };
        format!("{}{}{}", tag.tag, channel, if installed { " · Instalada" } else { "" })
    };
    egui::ComboBox::from_id_salt(("release_tag", id)).selected_text(label(row))
        .height(240.0).show_ui(ui, |ui| {
            for index in 0..tags.len() {
                ui.selectable_value(&mut row, index, label(index));
            }
        });
    app.management.release_row = row;
    let detail = app.management.release_detail.as_ref().filter(|detail| detail.nova == tags[row].tag && detail.commit() == Some(tags[row].commit.as_str())).cloned();
    if row != previous_row || read {
        app.management.load_detail(&app.paths.launcher_root, id, &tags[row].tag);
    }
    let busy = app.management.checking_release();
    let request = gta_action_row(ui, Id::new(("release_summary", id)), "Ver resumo",
        "", None, false, !busy, &app.motion).with_help("Resumo da versão", false);
    if request.clicked {
        app.management.load_detail(&app.paths.launcher_root, id, &tags[row].tag);
    }
    if let Some(detail) = detail {
        crate::ui::help::focus(ui.ctx(), "Resumo da versão");
        if detail.previa { ui.colored_label(STATE_WARN, "Pré-release · pacote de teste"); }
        detail.render_summary(ui);
        if let Some(commit) = detail.commit() {
            crate::ui::help::collapse(ui, "Capacidades da build", id, |ui| {
                crate::ui::portable::show_capabilities(ui, app.snap.capabilities.build(commit), false, false);
            });
        }
        if let Some(url) = &detail.origem { ui.hyperlink_to("Notas no GitHub", url); }
        ui.add_space(7.0);
        if let Some(installed) = &detail.instalada_id {
            let button = gta_action_row(ui, Id::new(("installed_release", id)), "Ver versão instalada",
                "", None, false, true, &app.motion).with_help("Usar versão", false);
            if button.clicked {
                app.management.release_browser = None;
                open_entry(app, installed);
            }
        } else if !detail.bloqueada {
            let button = gta_action_row(ui, Id::new(("install_release", id)), &format!("Instalar {}", detail.nova),
                "", Some(VICE_PINK), false, !busy && !app.is_busy(), &app.motion)
                .with_help("Instalar versão", false);
            if !busy && !app.is_busy() && (button.clicked || actions.contains(&NavAction::TriangleAction)) {
                app.management.prepare_install(detail);
            }
        }
    }
    if let Some(notice) = app.management.notice() { ui.colored_label(TEXT_SECONDARY, notice); }
}
