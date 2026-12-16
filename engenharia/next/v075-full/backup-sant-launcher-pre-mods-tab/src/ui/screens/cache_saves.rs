//! Tela 1:1 de `SAVES, CACHE E FILA` (Vice Sunset Plum).
//!
//! - Aba 0: Cache Quente e Manifesto (`VICMAN01`, `manifesto-do-joao` protegido somente leitura,
//!   chaves que afetam identidade vs `RUNTIME_ONLY`, e ação direta `Aquecer Cache`).
//! - Aba 1: Saves e Backups (inventário atual, SHA do `settings.ini`, últimos 5 backups em
//!   `evidencias\saves-backup`, ação `Fazer Backup Agora`).
//! - Aba 2: Fila e Sistema (`pausa-fila.txt`, `lock-pesado.txt`, `lock-arquivamento.txt`,
//!   processos pesados, disco C:, movimento reduzido).

use crate::core::model::{LaunchMode, NextMods};
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen};
use eframe::egui::{self, Id, Rect, ScrollArea, Ui, pos2};

const TABS: [&str; 3] = ["Cache e Manifesto", "Saves e Backups", "Fila e Sistema"];

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();

    let v = app.active_version().clone();
    let manifest = app.selected_manifest().clone();
    if let Some(fork) = &v.entry.forks {
        gta_top_header(ui, screen, "Saves e Cache do Fork", &[], 0, style, None);
        let body = Rect::from_min_max(
            pos2(screen.left() + 28.0, screen.top() + 110.0),
            pos2(screen.right() - 28.0, screen.bottom() - 62.0),
        );
        ui.allocate_new_ui(egui::UiBuilder::new().max_rect(body), |ui| {
            gta_description_header(ui, &v.entry.nome, None);
            ui.label("Os geradores de quadros usam os shaders e pipelines desta instalação.");
            if app.launch_fg_mode(LaunchMode::Play) == Some(crate::core::model::NativeFg::Anr)
                && !fork.preload_offline
            {
                ui.label("O ANR usa um manifesto próprio. O runtime valida a identidade ao abrir.");
            }
            crate::ui::help::collapse(ui, "Pastas do fork", "fork_paths", |ui| {
                gta_kv_line(ui, "Cache", &manifest.cache_dir.display().to_string(), TEXT_PRIMARY);
                let data = fork.instancia.join("data");
                gta_kv_line(ui, "Dados", &data.display().to_string(), TEXT_PRIMARY);
                let backups = fork.instancia.join("backups");
                gta_kv_line(ui, "Backups", &backups.display().to_string(), TEXT_PRIMARY);
            });
            if let Some((is_error, message)) = &app.notice {
                gta_notice_strip(
                    ui, if *is_error { STATE_ERR } else { STATE_OK },
                    if *is_error { "AVISO" } else { "ATUALIZADO" }, message,
                );
            }
        });
        let mut prompts = vec![
            FooterPrompt {
                label: "Fazer backup",
                glyph: PromptGlyph::Square,
                enabled: app.launch_block_reason(LaunchMode::Backup).is_none(),
                id: "bak",
            },
            FooterPrompt { label: "Voltar", glyph: PromptGlyph::Back, enabled: true, id: "back" },
        ];
        if fork.preload {
            prompts.insert(0, FooterPrompt {
                label: "Aquecer",
                glyph: PromptGlyph::Triangle,
                enabled: app.launch_block_reason(LaunchMode::Preload).is_none(),
                id: "warm",
            });
        }
        match gta_footer_prompts(ui, screen, &prompts, style) {
            Some("bak") => app.start_job(LaunchMode::Backup),
            Some("warm") => app.start_job(LaunchMode::Preload),
            Some("back") => app.go_screen(Screen::Diagnostics),
            _ if actions.contains(&NavAction::Back) => app.go_screen(Screen::Diagnostics),
            _ if actions.contains(&NavAction::SquareAction) => app.start_job(LaunchMode::Backup),
            _ if fork.preload && actions.contains(&NavAction::TriangleAction) => app.start_job(LaunchMode::Preload),
            _ => {}
        }
        return;
    }
    let next = v.entry.is_sant_vi_next();
    let test_save = next && app.next_save == crate::core::model::NextSave::Test70;
    let badge = if next { Some(("VSH5", TEXT_SECONDARY)) } else if manifest.warm {
        Some(("CACHE AQUECIDO", STATE_OK))
    } else {
        Some(("PRECISA AQUECER", STATE_WARN))
    };

    if let Some(tab) = gta_top_header(ui, screen, "Saves, Cache e Fila", &TABS, app.cache_tab, style, badge) {
        app.cache_tab = tab;
        app.cache_row = 0;
        app.motion.on_tab_change();
    }

    let row_count = match app.cache_tab {
        0 if next => 6,
        0 => 4,
        1 if test_save => 2,
        1 => (2 + app.snap.backups.len()).max(2),
        2 => 3,
        _ => 1,
    };
    if row_count > 0 && app.cache_row >= row_count {
        app.cache_row = row_count - 1;
    }

    let mut trigger_confirm = false;
    for &act in actions {
        match act {
            NavAction::PrevTab => {
                app.cache_tab = if app.cache_tab == 0 {
                    TABS.len() - 1
                } else {
                    app.cache_tab - 1
                };
                app.cache_row = 0;
                app.motion.on_tab_change();
            }
            NavAction::NextTab => {
                app.cache_tab = (app.cache_tab + 1) % TABS.len();
                app.cache_row = 0;
                app.motion.on_tab_change();
            }
            NavAction::Up if row_count > 0 => {
                app.cache_row = if app.cache_row == 0 {
                    row_count - 1
                } else {
                    app.cache_row - 1
                };
                app.motion.on_row_change();
            }
            NavAction::Down if row_count > 0 => {
                app.cache_row = (app.cache_row + 1) % row_count;
                app.motion.on_row_change();
            }
            NavAction::Confirm => trigger_confirm = true,
            NavAction::SquareAction => app.start_job(LaunchMode::Backup),
            NavAction::TriangleAction => {
                if next {
                    app.prepare_shaders();
                } else if !manifest.warm {
                    app.start_job(LaunchMode::Preload);
                } else {
                    let r = app.reload_all(None, false).map(|_| "Estado do sistema e cache atualizado.".into());
                    app.set_notice(r);
                }
            }
            NavAction::Back => {
                app.go_screen(Screen::Diagnostics);
                return;
            }
            _ => {}
        }
    }

    let content_top = screen.top() + 94.0;
    let content_bot = screen.bottom() - 56.0;
    let left_x = screen.left() + 24.0;
    let left_w = (screen.width() * 0.48).clamp(400.0, 640.0);
    let right_x = left_x + left_w + 46.0;
    let right_w = (screen.right() - 28.0 - right_x).max(260.0);

    let left_rect = Rect::from_min_max(pos2(left_x, content_top), pos2(left_x + left_w, content_bot - 22.0));
    let right_rect = Rect::from_min_max(pos2(right_x, content_top), pos2(right_x + right_w, content_bot));

    let warm_reason = app.launch_block_reason(LaunchMode::Preload);
    let backup_reason = app.launch_block_reason(LaunchMode::Backup);

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left_rect), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        ScrollArea::vertical()
            .id_salt(("cache_list", app.cache_tab))
            .auto_shrink([false, false])
            .show(ui, |ui| match app.cache_tab {
                0 => {
                    gta_section_header(ui, if next { "SHADERS E CACHE" } else { "AÇÕES DE CACHE QUENTE" }, 0.0);
                    let mut rows: Vec<(&str, String, Option<egui::Color32>, bool)> = vec![
                        if next {
                            ("Preparar shaders (VSH5)", if app.tools.preparing().is_some() { "EM ANDAMENTO" } else { "OFFLINE" }.into(), Some(STATE_INFO), app.prepare_reason().is_none())
                        } else { (
                            "Aquecer cache",
                            if manifest.warm { "JÁ AQUECIDO".into() } else { "INICIAR PRELOAD".into() },
                            Some(if manifest.warm { STATE_OK } else { STATE_WARN }),
                            warm_reason.is_none(),
                        ) },
                        (
                            "Conferir sem abrir",
                            "SIMULAÇÃO SEGURA".into(),
                            Some(TEXT_SECONDARY),
                            !app.is_busy(),
                        ),
                        (
                            "Abrir pasta de cache",
                            "EXPLORER".into(),
                            Some(TEXT_SECONDARY),
                            true,
                        ),
                        (
                            "Abrir Armazém de Manifestos",
                            "SOMENTE LEITURA".into(),
                            Some(TEXT_SECONDARY),
                            true,
                        ),
                    ];
                    if next {
                        rows.push(("Abrir prepare.log", "LOG".into(), Some(TEXT_SECONDARY), app.tools.env.has_log));
                        rows.push(("Abrir pasta de Mods / Trainer", "EXPLORER".into(), Some(TEXT_SECONDARY), true));
                    }
                    for (i, (lbl, rt, rc, en)) in rows.iter().enumerate() {
                        let inter = gta_action_row(
                            ui,
                            Id::new(("cache_act", i)),
                            lbl,
                            rt,
                            *rc,
                            app.cache_row == i,
                            *en,
                            &app.motion,
                        );
                        if inter.clicked {
                            app.cache_row = i;
                            trigger_confirm = true;
                        }
                    }
                }
                1 => {
                    gta_section_header(ui, "BACKUP DE SAVES", 0.0);
                    let i0 = gta_action_row(
                        ui,
                        Id::new("save_backup_now"),
                        "Fazer backup",
                        if backup_reason.is_none() { "EXECUTAR" } else { "INDISPONÍVEL" },
                        Some(if backup_reason.is_none() { STATE_OK } else { STATE_WARN }),
                        app.cache_row == 0,
                        backup_reason.is_none(),
                        &app.motion,
                    );
                    if i0.clicked {
                        app.cache_row = 0;
                        trigger_confirm = true;
                    }
                    let i1 = gta_action_row(
                        ui,
                        Id::new("save_open_dir"),
                        if test_save { "Abrir pasta do Save 70%" } else { "Abrir Pasta de Saves (Larp-teste\\data)" },
                        &if test_save { "ISOLADO".into() } else { format!("{} arquivos", app.system.save_file_count) },
                        Some(TEXT_SECONDARY),
                        app.cache_row == 1,
                        true,
                        &app.motion,
                    );
                    if i1.clicked {
                        app.cache_row = 1;
                        trigger_confirm = true;
                    }

                    if test_save { return; }
                    gta_section_header(ui, "ÚLTIMOS BACKUPS EM EVIDENCIAS\\SAVES-BACKUP", 16.0);
                    for (idx, b) in app.snap.backups.iter().enumerate() {
                        let r_idx = 2 + idx;
                        let inter = gta_action_row(
                            ui,
                            Id::new(("backup_item", idx)),
                            &b.name,
                            &format!("{} · {:.1} MB", b.modified_display, b.total_bytes as f64 / 1_048_576.0),
                            Some(TEXT_SECONDARY),
                            app.cache_row == r_idx,
                            true,
                            &app.motion,
                        ).with_help("Abrir pasta de saves", app.cache_row == r_idx);
                        if inter.clicked {
                            app.cache_row = r_idx;
                            trigger_confirm = true;
                        }
                    }
                }
                _ => {
                    gta_section_header(ui, "SISTEMA, FILA E LOGS", 0.0);
                    let rows: [(&str, String, Option<egui::Color32>); 3] = [
                        (
                            "Atualizar Leitura da Fila e Processos",
                            "AGORA".into(),
                            Some(VICE_PINK),
                        ),
                        (
                            "Abrir Pasta da Fila (C:\\ReC-relatorios\\_work\\orq)",
                            if app.system.queue_paused { "PAUSADA".into() } else { "LIBERADA".into() },
                            Some(if app.system.queue_paused { STATE_WARN } else { STATE_OK }),
                        ),
                        (
                            "Abrir Pasta de Medições (CNF-v1.2.4\\medicoes)",
                            "EXPLORER".into(),
                            Some(TEXT_SECONDARY),
                        ),
                    ];
                    for (i, (lbl, rt, rc)) in rows.iter().enumerate() {
                        let inter = gta_action_row(
                            ui,
                            Id::new(("sys_act", i)),
                            lbl,
                            rt,
                            *rc,
                            app.cache_row == i,
                            true,
                            &app.motion,
                        );
                        if inter.clicked {
                            app.cache_row = i;
                            trigger_confirm = true;
                        }
                    }
                }
            });
    });

    paint_list_counter(
        ui.painter(),
        pos2(left_x + 4.0, content_bot - 6.0),
        app.cache_row + 1,
        row_count,
    );

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right_rect), |ui| {
        match app.cache_tab {
            0 => {
                gta_description_header(ui, "Cache", Some(&v.entry.nome));
                if next {
                    ui.label("A preparação VSH5 usa o cache da Next sem abrir o jogo.");
                    if let Some(seconds) = app.tools.preparing() {
                        ui.horizontal(|ui| {
                            ui.spinner();
                            let progress = app.tools.env.progress
                                .map(|(n,total)| format!(" · {n}/{total}")).unwrap_or_default();
                            ui.colored_label(STATE_INFO, format!("Preparando shaders{progress} · {seconds} s"));
                        });
                    } else if let Some(reason) = app.prepare_reason() {
                        ui.colored_label(STATE_WARN, reason);
                    } else if let Some(result) = &app.tools.prepared && app.notice.is_none() {
                        match result {
                            Ok(msg) => { ui.colored_label(STATE_OK, msg); }
                            Err(msg) => { ui.colored_label(STATE_ERR, msg); }
                        }
                    }
                } else {
                    ui.label(if manifest.warm { "Pronto para jogar." } else { "Aqueça o cache antes de jogar." });
                }
                let id = Id::new(("cache_measure", &manifest.cache_dir, app.tools.generation));
                let measurement = ui.ctx().data_mut(|data| {
                    if let Some(value) = data.get_temp::<std::sync::Arc<std::sync::Mutex<Option<crate::ui::cache_measure::Measurement>>>>(id) {
                        value
                    } else {
                        let value = crate::ui::cache_measure::start(manifest.cache_dir.clone(), ui.ctx().clone());
                        data.insert_temp(id, value.clone());
                        value
                    }
                });
                if let Ok(value) = measurement.lock() {
                    if let Some(value) = value.as_ref() {
                        ui.colored_label(TEXT_SECONDARY, format!("Shaders e pipelines: {:.2} GB · {} arquivos{}", value.bytes as f64 / 1_073_741_824.0, value.files,
                            if value.errors > 0 { " · leitura incompleta" } else { "" }));
                    } else {
                        ui.colored_label(TEXT_SECONDARY, "Medindo shaders e pipelines em segundo plano…");
                    }
                }
            }
            1 => {
                gta_description_header(ui, "Saves e backups", None);
                if next { save_badge(ui, app.next_save); }
                if !test_save { ui.label(format!("{} backups disponíveis", app.snap.backups.len())); }
                ui.colored_label(TEXT_SECONDARY, "Fazer backup cria uma cópia separada do progresso.");
            }
            _ => {
                gta_description_header(ui, "Fila e sistema", None);
                let status = if app.system.queue_paused { "Fila pausada" }
                    else if app.system.heavy_locked || app.system.runtime_running { "Em uso" }
                    else { "Fila livre" };
                ui.label(status);
                if let Some(free) = app.system.disk_free_gb {
                    ui.colored_label(TEXT_SECONDARY, format!("{free:.1} GB livres no C:"));
                }
            }
        }
        if let Some((error, message)) = &app.notice {
            ui.colored_label(if *error { STATE_ERR } else { TEXT_SECONDARY }, message);
        }
        ui.add_space(10.0);
        ScrollArea::vertical().max_height(right_rect.height() - 150.0).show(ui, |ui| {
            crate::ui::help::collapse(ui, "Detalhes de cache e fila", ("cache_details", app.cache_tab), |ui| {
        match app.cache_tab {
            0 => {
                gta_description_header(
                    ui,
                    "MANIFESTO QUENTE (VICMAN01)",
                    Some("codigo/larp/crates/larp-gpu/src/pipeline/manifest.rs"),
                );
                gta_kv_line(
                    ui,
                    "Estado para versão ativa",
                    if manifest.warm {
                        "AQUECIDO · manifesto pronto"
                    } else {
                        "PRECISA AQUECER (-Modo preload)"
                    },
                    if manifest.warm { STATE_OK } else { STATE_WARN },
                );
                gta_kv_line(
                    ui,
                    "Modo de cache",
                    if manifest.private_cache {
                        "Cache próprio (LARP_CACHE_DIR)"
                    } else {
                        "Compartilhado (instala candidato e restaura mestre)"
                    },
                    TEXT_PRIMARY,
                );
                gta_kv_line(
                    ui,
                    "Hash do ambiente (LARP_*/VKD3D_*)",
                    &format!("{}…", &manifest.env_hash[..16.min(manifest.env_hash.len())]),
                    TEXT_SECONDARY,
                );
                let master_txt = match (app.system.active_matches_master, &app.system.master_manifest_sha) {
                    (Some(true), Some(sha)) => format!("INTACTO · {}… (ativo = mestre)", &sha[..12]),
                    (Some(false), Some(sha)) => format!("PROTEGIDO · {}… (ativo diferente)", &sha[..12]),
                    _ => "Mestre indisponível".to_string(),
                };
                gta_kv_line(
                    ui,
                    "Manifesto mestre (manifesto-do-joao)",
                    &master_txt,
                    match app.system.active_matches_master {
                        Some(true) => STATE_OK,
                        Some(false) => STATE_WARN,
                        None => STATE_ERR,
                    },
                );
                if let Some(entries) = manifest.archive_entries.or(manifest.active_entries) {
                    gta_kv_line(ui, "Pipelines indexadas", &format!("{entries} entradas"), TEXT_PRIMARY);
                }
                ui.add_space(10.0);
                gta_notice_strip(
                    ui,
                    VICE_PINK,
                    "PROTEÇÃO DO MANIFESTO MESTRE",
                    "CNF-v1.2.4/evidencias/manifesto-do-joao/ é tratado estritamente como somente leitura e nunca é sobrescrito pelo lançador.",
                );
            }
            1 if test_save => {
                gta_kv_line(ui, "Dados", &app.selected_save_dir().display().to_string(), TEXT_PRIMARY);
                ui.label("As cinco cópias mais recentes ficam em sant-vi-next\\backups-70pct.");
            }
            1 => {
                gta_description_header(ui, "INVENTÁRIO DE SAVES E SETTINGS.INI", Some("CNF-v1.2.4\\Larp-teste\\data"));
                gta_kv_line(
                    ui,
                    "Arquivos na pasta de saves",
                    &format!("{} arquivos", app.system.save_file_count),
                    TEXT_PRIMARY,
                );
                gta_kv_line(
                    ui,
                    "settings.ini SHA-256",
                    &format!("{}…", &app.system.settings_ini_sha[..16.min(app.system.settings_ini_sha.len())]),
                    TEXT_PRIMARY,
                );
                gta_kv_line(ui, "Última modificação INI", &app.system.settings_ini_mtime, TEXT_SECONDARY);
                gta_kv_line(
                    ui,
                    "Backups retidos",
                    &format!("{} de 5 (política de rotação verificada)", app.snap.backups.len()),
                    STATE_OK,
                );
                ui.add_space(10.0);
                ui.label(
                    egui::RichText::new(
                        "Cada backup copia todos os arquivos de Larp-teste\\data para um diretório temporário, \
                         confere o SHA-256 arquivo por arquivo antes de promover e mantém os cinco backups mais recentes."
                    )
                    .font(font_body(13.5))
                    .color(TEXT_MUTED),
                );
            }
            _ => {
                gta_description_header(ui, "FILA, TRAVAS E SAÚDE DO PC", Some("C:\\ReC-relatorios\\_work\\orq"));
                gta_kv_line(
                    ui,
                    "Disco C: livre",
                    &app.system
                        .disk_free_gb
                        .map(|g| format!("{g:.1} GB"))
                        .unwrap_or_else(|| "—".into()),
                    TEXT_PRIMARY,
                );
                gta_kv_line(
                    ui,
                    "Runtime / Jogo",
                    if app.system.runtime_running { "ABERTO" } else { "Fechado" },
                    if app.system.runtime_running { STATE_WARN } else { STATE_OK },
                );
                gta_kv_line(
                    ui,
                    "pausa-fila.txt",
                    if app.system.queue_paused { "PAUSADA" } else { "Liberada" },
                    if app.system.queue_paused { STATE_WARN } else { STATE_OK },
                );
                gta_kv_line(
                    ui,
                    "lock-pesado.txt",
                    if app.system.heavy_locked { "EM USO" } else { "Livre" },
                    if app.system.heavy_locked { STATE_WARN } else { STATE_OK },
                );
                gta_kv_line(
                    ui,
                    "lock-arquivamento.txt",
                    if app.system.archive_locked { "Presente" } else { "Sem trava" },
                    TEXT_SECONDARY,
                );
                gta_kv_line(
                    ui,
                    "Vigia da pasta do jogo",
                    if app.system.game_dir_alert {
                        "BLOQUEADO (ALERTA-PASTA-DO-JOGO.txt)"
                    } else {
                        "Sem alerta"
                    },
                    if app.system.game_dir_alert { STATE_ERR } else { STATE_OK },
                );
                gta_kv_line(
                    ui,
                    "Validação do ambiente",
                    if app.system.env_approved { "validacao-liberada.json OK" } else { "Pendente" },
                    if app.system.env_approved { STATE_OK } else { STATE_ERR },
                );
                if !app.system.heavy_processes.is_empty() {
                    gta_kv_line(
                        ui,
                        "Processos pesados ativos",
                        &app.system.heavy_processes.join(", "),
                        STATE_WARN,
                    );
                }
            }
        }
            });
        });
    });

    let prompts = [
        FooterPrompt {
            label: if next { "Preparar shaders" } else if !manifest.warm { "Aquecer Cache" } else { "Recarregar" },
            glyph: PromptGlyph::Triangle,
            enabled: if next { app.prepare_reason().is_none() } else { !app.is_busy() },
            id: "tri",
        },
        FooterPrompt {
            label: "Backup Agora",
            glyph: PromptGlyph::Square,
            enabled: backup_reason.is_none(),
            id: "bak",
        },
        FooterPrompt {
            label: "Executar",
            glyph: PromptGlyph::Confirm,
            enabled: true,
            id: "ok",
        },
        FooterPrompt {
            label: "Voltar",
            glyph: PromptGlyph::Back,
            enabled: true,
            id: "back",
        },
    ];
    if let Some(pid) = gta_footer_prompts(ui, screen, &prompts, style) {
        match pid {
            "tri" => {
                if next {
                    app.prepare_shaders();
                } else if !manifest.warm {
                    app.start_job(LaunchMode::Preload);
                } else {
                    let r = app.reload_all(None, false).map(|_| "Estado atualizado.".into());
                    app.set_notice(r);
                }
            }
            "ok" => trigger_confirm = true,
            "bak" => app.start_job(LaunchMode::Backup),
            "back" => app.go_screen(Screen::Diagnostics),
            _ => {}
        }
    }
    // Executar ação confirmada
    if trigger_confirm {
        match (app.cache_tab, app.cache_row) {
            (0, 0) if next => app.prepare_shaders(),
            (0, 4) if next && app.tools.env.has_log => app.open_prepare_log(),
            (0, 5) if next => {
                if let Err(error) = app.paths.open_folder(std::path::Path::new(NextMods::DIR)) {
                    app.set_notice(Err(error));
                }
            }
            (0, 0) => app.start_job(LaunchMode::Preload),
            (0, 1) => app.start_job(LaunchMode::DryRun),
            (0, 2) => {
                let _ = app.paths.open_folder(&manifest.cache_dir);
            }
            (0, 3) => {
                let _ = app.paths.open_folder(&app.paths.warehouse_dir);
            }
            (1, 0) => app.start_job(LaunchMode::Backup),
            (1, 1) => {
                if let Err(error) = app.paths.open_folder(&app.selected_save_dir()) { app.set_notice(Err(error)); }
            }
            (1, n) if n >= 2 => {
                if let Some(b) = app.snap.backups.get(n - 2) {
                    let _ = app.paths.open_folder(&b.path);
                }
            }
            (2, 0) => {
                let r = app.reload_all(None, false).map(|_| "Estado do sistema atualizado.".into());
                app.set_notice(r);
            }
            (2, 1) => {
                let _ = app.paths.open_folder(&app.paths.queue_dir);
            }
            (2, 2) => {
                let _ = app.paths.open_folder(&app.paths.medicoes_dir);
            }
            _ => {}
        }
    }

}
