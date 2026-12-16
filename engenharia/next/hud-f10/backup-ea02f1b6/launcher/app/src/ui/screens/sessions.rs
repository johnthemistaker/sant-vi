//! Tela 1:1 de `SESSÕES E DESEMPENHO` (Vice Sunset Plum).
//!
//! - Lê cada pasta em `CNF-v1.2.4\medicoes\ciclo1-*`, `b1-*`, `cnf-*` e `Lancador\sessoes\*`.
//! - Expande TODOS os boots individuais dentro de uma mesma pasta (ex.: 05:41 com 6 boots!).
//! - Extrai configuração efetiva do `play.log` (console, saída, renderização interna DLSS,
//!   FG, Reflex, pool e `LARP_*`).
//! - Separa **Gameplay estável** de **Resets DLSS/FG / Trocas de configuração** e **Carregamento / Menu**,
//!   identificando sempre a janela e o método de cálculo!

use crate::core::model::{BootReport, SamplePhase, SessionFolderReport};
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen};
use eframe::egui::{self, Align2, Color32, Id, Rect, ScrollArea, Stroke, Ui, pos2};

const TABS: [&str; 2] = ["Boots Individuais", "Pastas de Sessão"];

struct FlatBootRef {
    session_idx: usize,
    boot_idx: usize,
}

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();

    let total_boots: usize = app.snap.sessions.iter().map(|s| s.boots.len()).sum();
    let badge_txt = format!("{} PASTAS · {} BOOTS", app.snap.sessions.len(), total_boots);
    if let Some(tab) = gta_top_header(
        ui,
        screen,
        "Sessões e Desempenho",
        &TABS,
        app.sessions_tab,
        style,
        Some((&badge_txt, TEXT_SECONDARY)),
    ) {
        app.sessions_tab = tab;
        app.sessions_row = 0;
        app.motion.on_tab_change();
    }

    let flat_boots: Vec<FlatBootRef> = app
        .snap
        .sessions
        .iter()
        .enumerate()
        .flat_map(|(si, s)| {
            (0..s.boots.len()).rev().map(move |bi| FlatBootRef {
                session_idx: si,
                boot_idx: bi,
            })
        })
        .collect();

    let total = if app.sessions_tab == 0 {
        flat_boots.len()
    } else {
        app.snap.sessions.len()
    };
    if total > 0 && app.sessions_row >= total {
        app.sessions_row = total - 1;
    }

    let latest_game_folder = app.snap.sessions.iter()
        .find(|session| !session.is_preload && session.boots.iter().any(|boot| !boot.is_preload))
        .map(|session| session.path.clone());
    let mut open_latest = actions.contains(&NavAction::Confirm);
    let mut open_selected_folder = false;
    for &act in actions {
        match act {
            NavAction::PrevTab | NavAction::NextTab => {
                app.sessions_tab = 1 - app.sessions_tab;
                app.sessions_row = 0;
                app.motion.on_tab_change();
            }
            NavAction::Up if total > 0 => {
                app.sessions_row = if app.sessions_row == 0 {
                    total - 1
                } else {
                    app.sessions_row - 1
                };
                app.motion.on_row_change();
            }
            NavAction::Down if total > 0 => {
                app.sessions_row = (app.sessions_row + 1) % total;
                app.motion.on_row_change();
            }
            NavAction::SquareAction => open_selected_folder = true,
            NavAction::TriangleAction => {
                let r = app.reload_all(None, false).map(|_| "Sessões e logs recarregados.".into());
                app.set_notice(r);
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
    let left_w = (screen.width() * 0.45).clamp(380.0, 600.0);
    let right_x = left_x + left_w + 42.0;
    let right_w = (screen.right() - 28.0 - right_x).max(280.0);

    let left_rect = Rect::from_min_max(pos2(left_x, content_top), pos2(left_x + left_w, content_bot - 22.0));
    let right_rect = Rect::from_min_max(pos2(right_x, content_top), pos2(right_x + right_w, content_bot));

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left_rect), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        ScrollArea::vertical()
            .id_salt(("sessions_list", app.sessions_tab))
            .auto_shrink([false, false])
            .show(ui, |ui| {
                if app.sessions_tab == 0 {
                    let mut last_folder: Option<&str> = None;
                    for (idx, r) in flat_boots.iter().enumerate() {
                        let sess = &app.snap.sessions[r.session_idx];
                        let boot = &sess.boots[r.boot_idx];
                        if last_folder != Some(sess.folder_name.as_str()) {
                            let hdr = format!(
                                "{}  ({} boot{})",
                                sess.folder_name,
                                sess.boots.len(),
                                if sess.boots.len() == 1 { "" } else { "s" }
                            );
                            gta_section_header(ui, &hdr, if last_folder.is_some() { 14.0 } else { 0.0 });
                            last_folder = Some(sess.folder_name.as_str());
                        }
                        let console_short = if boot.console.contains('X') {
                            "X"
                        } else if boot.console.contains('S') {
                            "S"
                        } else {
                            "?"
                        };
                        let res_short = if boot.output_resolution.is_empty() {
                            "—"
                        } else {
                            &boot.output_resolution
                        };
                        let time_tag = if boot.start_time.is_empty() {
                            format!("Boot {}", boot.boot_index)
                        } else {
                            format!("Boot {} · {}", boot.boot_index, &boot.start_time[..5.min(boot.start_time.len())])
                        };
                        let label = format!("{time_tag} · {console_short} {res_short}");
                        let right = if boot.is_preload {
                            "PRELOAD".into()
                        } else if let Some(fps) = boot.stable.weighted_fps {
                            format!("{fps:.1} FPS estável")
                        } else if boot.resets.block_count > 0 {
                            "SOMENTE RESET/MENU".into()
                        } else {
                            "CARGA / CURTO".into()
                        };
                        let col = if boot.crash.is_some() {
                            STATE_ERR
                        } else if boot.is_preload {
                            STATE_INFO
                        } else if boot.stable.weighted_fps.is_some() {
                            VICE_PINK
                        } else {
                            TEXT_MUTED
                        };
                        let inter = gta_action_row(
                            ui,
                            Id::new(("boot_row", idx)),
                            &label,
                            &right,
                            Some(col),
                            idx == app.sessions_row,
                            true,
                            &app.motion,
                        ).with_help("Partidas individuais", idx == app.sessions_row);
                        if inter.clicked {
                            app.sessions_row = idx;
                            app.motion.on_row_change();
                        }
                    }
                } else {
                    gta_section_header(ui, "PASTAS DE MEDIÇÃO E SESSÕES", 0.0);
                    for (idx, sess) in app.snap.sessions.iter().enumerate() {
                        let right = format!(
                            "{} boot{} · {}",
                            sess.boots.len(),
                            if sess.boots.len() == 1 { "" } else { "s" },
                            if sess.is_preload { "Preload" } else { &sess.outcome }
                        );
                        let inter = gta_action_row(
                            ui,
                            Id::new(("sess_row", idx)),
                            &sess.folder_name,
                            &right,
                            Some(if sess.outcome.starts_with("Crash") {
                                STATE_ERR
                            } else if sess.is_preload {
                                STATE_INFO
                            } else {
                                TEXT_SECONDARY
                            }),
                            idx == app.sessions_row,
                            true,
                            &app.motion,
                        ).with_help("Pastas de sessão", idx == app.sessions_row);
                        if inter.clicked {
                            app.sessions_row = idx;
                            app.motion.on_row_change();
                        }
                    }
                }
            });
    });

    if total > 0 {
        paint_list_counter(
            ui.painter(),
            pos2(left_x + 4.0, content_bot - 6.0),
            app.sessions_row + 1,
            total,
        );
    }

    // ─── Coluna direita: Detalhamento completo do boot/pasta selecionado ────
    let selected_pair: Option<(&SessionFolderReport, &BootReport)> = if app.sessions_tab == 0 {
        flat_boots
            .get(app.sessions_row)
            .map(|r| (&app.snap.sessions[r.session_idx], &app.snap.sessions[r.session_idx].boots[r.boot_idx]))
    } else {
        app.snap
            .sessions
            .get(app.sessions_row)
            .and_then(|s| s.boots.last().map(|b| (s, b)))
    };

    let folder_to_open = selected_pair.map(|(s, _)| s.path.clone());

    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right_rect), |ui| {
        let last = gta_action_row(ui, Id::new("latest_game_logs"), "Abrir pasta de logs da última sessão",
            "", None, false, latest_game_folder.is_some(), &app.motion)
            .with_help("Abrir pasta de logs da última sessão", false);
        open_latest |= last.clicked;
        ScrollArea::vertical()
            .id_salt("session_detail_scroll")
            .auto_shrink([false, false])
            .show(ui, |ui| {
                let Some((sess, boot)) = selected_pair else {
                    gta_description_header(ui, "NENHUMA SESSÃO LOCALIZADA", None);
                    return;
                };

                gta_description_header(
                    ui,
                    if boot.is_preload { "Aquecimento" } else { "Partida" },
                    Some(&sess.modified_display),
                );
                ui.label(&sess.outcome);
                let console = if boot.console.is_empty() { "Console não registrado" } else { &boot.console };
                let output = if boot.output_resolution.is_empty() { "Resolução não registrada" } else { &boot.output_resolution };
                ui.colored_label(TEXT_SECONDARY, format!("{console} · {output}"));
                if let Some(fps) = boot.stable.weighted_fps {
                    ui.label(format!("{fps:.1} FPS renderizados durante jogo estável"));
                }
                if boot.dstorage_errors > 0 {
                    ui.colored_label(STATE_WARN, format!("DirectStorage: {} erro(s) registrados", boot.dstorage_errors));
                }
                ui.add_space(10.0);
                if !boot.samples.is_empty() {
                    crate::ui::help::collapse(ui, "Gráfico da sessão", "session_chart", |ui| render_boot_timeline_chart(ui, boot));
                }
                crate::ui::help::collapse(ui, "Configuração e medições", "session_stats", |ui| {
                ui.colored_label(TEXT_MUTED, &sess.folder_name);

                // 1. Configuração efetiva lida diretamente do play.log
                gta_section_header(ui, "CONFIGURAÇÃO EFETIVA (PLAY.LOG)", 2.0);
                gta_kv_line(
                    ui,
                    "Console",
                    if boot.console.is_empty() { "Não registrado" } else { &boot.console },
                    VICE_PINK,
                );
                gta_kv_line(
                    ui,
                    "Saída / Swap chain",
                    if boot.output_resolution.is_empty() { "—" } else { &boot.output_resolution },
                    TEXT_PRIMARY,
                );
                let dlss_str = if boot.dlss_renders_observed.is_empty() {
                    format!("{} ({})", boot.upscaler, boot.upscaler_mode_end)
                } else {
                    boot.dlss_renders_observed.join("  |  ")
                };
                gta_kv_line(ui, "Renderização interna DLSS/FSR", &dlss_str, TEXT_PRIMARY);

                let fg_str = if boot.fg_transitions.is_empty() {
                    if boot.fg_end.is_empty() { "—".into() } else { boot.fg_end.clone() }
                } else {
                    format!("{} ({})", boot.fg_end, boot.fg_transitions.join(", "))
                };
                gta_kv_line(ui, "Frame Generation", &fg_str, TEXT_PRIMARY);
                gta_kv_line(
                    ui,
                    "NVIDIA Reflex / Motion Blur",
                    &format!(
                        "Reflex {} · Blur {}",
                        if boot.reflex.is_empty() { "—" } else { &boot.reflex },
                        if boot.motion_blur.is_empty() { "—" } else { &boot.motion_blur }
                    ),
                    TEXT_PRIMARY,
                );
                gta_kv_line(
                    ui,
                    "Pool de streaming",
                    if boot.stream_pool.is_empty() { "Automático / não registrado" } else { &boot.stream_pool },
                    TEXT_PRIMARY,
                );
                if !boot.larp_keys.is_empty() {
                    let kstr = boot
                        .larp_keys
                        .iter()
                        .map(|(k, v)| format!("{k}={v}"))
                        .collect::<Vec<_>>()
                        .join(" · ");
                    gta_kv_line(ui, "Chaves LARP_* no log", &kstr, TEXT_SECONDARY);
                }
                if let Some(loaded) = boot.warm_manifest_loaded {
                    let mstr = if loaded {
                        format!(
                            "Carregado ({} entradas{})",
                            boot.warm_manifest_entries.unwrap_or(0),
                            boot.manifest_skipped
                                .map(|s| format!(", skipped={s}, misses={}", boot.shader_cache_misses.unwrap_or(0)))
                                .unwrap_or_default()
                        )
                    } else {
                        "Não carregado / sem entradas".into()
                    };
                    gta_kv_line(
                        ui,
                        "Manifesto quente",
                        &mstr,
                        if loaded { STATE_OK } else { STATE_WARN },
                    );
                }

                // 2. Gameplay Estável (separado de resets e carregamentos!)
                gta_section_header(ui, "GAMEPLAY ESTÁVEL (SEPARADO DE RESETS E CARGAS)", 12.0);
                if boot.stable.block_count > 0 {
                    gta_kv_line(
                        ui,
                        "FPS estável (ponderado / mediana)",
                        &format!(
                            "{} / {}",
                            boot.stable.weighted_fps.map(|v| format!("{v:.2} FPS")).unwrap_or("—".into()),
                            boot.stable.median_block_fps.map(|v| format!("{v:.1} FPS")).unwrap_or("—".into()),
                        ),
                        STATE_OK,
                    );
                    gta_kv_line(
                        ui,
                        "Frame time estável (med / p95 / p99 / pior)",
                        &format!(
                            "{} / {} / {} / {}",
                            fmt_ms(boot.stable.median_ms),
                            fmt_ms(boot.stable.p95_ms_max),
                            fmt_ms(boot.stable.p99_ms_max),
                            fmt_ms(boot.stable.worst_ms),
                        ),
                        TEXT_PRIMARY,
                    );
                    gta_kv_line(
                        ui,
                        "GPU / CPU preparo / VRAM pico",
                        &format!(
                            "{} · {} · {}",
                            boot.stable.avg_gpu_busy_pct.map(|v| format!("{v:.0}% GPU")).unwrap_or("—".into()),
                            boot.stable.avg_cpu_prep_ms.map(|v| format!("{v:.1} ms prep")).unwrap_or("—".into()),
                            boot.stable
                                .peak_vram_mb
                                .map(|v| format!("{v} / {} MB", boot.stable.vram_budget_mb.unwrap_or(0)))
                                .unwrap_or("—".into()),
                        ),
                        TEXT_SECONDARY,
                    );
                    gta_kv_line(ui, "Janela medida", &boot.stable.window_label, TEXT_SECONDARY);
                    ui.add_space(4.0);
                    ui.label(
                        egui::RichText::new(format!("Método: {}", boot.stable.method_label))
                            .font(font_body(12.5))
                            .color(TEXT_MUTED),
                    );
                } else {
                    ui.label(
                        egui::RichText::new("Sem blocos de gameplay estável neste boot (boot de preload, menu ou encerramento rápido).")
                            .font(font_body(13.5))
                            .color(TEXT_MUTED),
                    );
                }

                // 3. Transições, Trocas de Config e Resets DLSS/FG (EXPLICITAMENTE SEPARADOS!)
                if boot.resets.block_count > 0 {
                    gta_section_header(ui, "RESETS DLSS/FG E TROCAS DE CONFIGURAÇÃO (SEPARADOS)", 12.0);
                    gta_kv_line(
                        ui,
                        "Pior intervalo em reset/transição",
                        &format!(
                            "{}{}",
                            fmt_ms(boot.resets.worst_ms),
                            boot.resets
                                .worst_event_note
                                .as_deref()
                                .map(|n| format!("  ({n})"))
                                .unwrap_or_default()
                        ),
                        STATE_WARN,
                    );
                    gta_kv_line(ui, "Janela de transição", &boot.resets.window_label, TEXT_SECONDARY);
                    ui.label(
                        egui::RichText::new("Nota: picos durante recriação de DLSS/FG ou mudança no menu NÃO representam desempenho estável da versão.")
                            .font(font_body(12.5))
                            .color(TEXT_MUTED),
                    );
                }

                if boot.loading.block_count > 0 {
                    gta_section_header(ui, "CARREGAMENTO E MENU", 10.0);
                    gta_kv_line(
                        ui,
                        "Janela de baixa carga",
                        &format!("{} · pior {}", boot.loading.window_label, fmt_ms(boot.loading.worst_ms)),
                        TEXT_MUTED,
                    );
                }

                if !boot.menu_changes.is_empty() {
                    gta_section_header(ui, "MUDANÇAS NO MENU F10 DURANTE ESTE BOOT", 10.0);
                    for ch in boot.menu_changes.iter().take(12) {
                        ui.label(
                            egui::RichText::new(format!("• {ch}"))
                                .font(font_body(12.5))
                                .color(TEXT_SECONDARY),
                        );
                    }
                }
                });
            });
    });

    if open_latest && let Some(path) = &latest_game_folder
        && let Err(error) = app.paths.open_folder(path)
    {
        app.set_notice(Err(error));
    }

    if open_selected_folder {
        if let Some(p) = &folder_to_open {
            if let Err(e) = app.paths.open_folder(p) {
                app.set_notice(Err(e));
            }
        }
    }

    let prompts = [
        FooterPrompt { label: "Últimos logs", glyph: PromptGlyph::Confirm,
            enabled: latest_game_folder.is_some(), id: "latest" },
        FooterPrompt {
            label: "Recarregar Logs",
            glyph: PromptGlyph::Triangle,
            enabled: true,
            id: "reload",
        },
        FooterPrompt {
            label: "Abrir Pasta no Explorer",
            glyph: PromptGlyph::Square,
            enabled: folder_to_open.is_some(),
            id: "open",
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
            "latest" => {
                if let Some(path) = &latest_game_folder && let Err(error) = app.paths.open_folder(path) {
                    app.set_notice(Err(error));
                }
            }
            "reload" => {
                let r = app.reload_all(None, false).map(|_| "Sessões recarregadas.".into());
                app.set_notice(r);
            }
            "open" => {
                if let Some(p) = &folder_to_open {
                    if let Err(e) = app.paths.open_folder(p) {
                        app.set_notice(Err(e));
                    }
                }
            }
            "back" => app.go_screen(Screen::Diagnostics),
            _ => {}
        }
    }
}

fn fmt_ms(v: Option<f64>) -> String {
    v.map(|n| format!("{n:.1} ms")).unwrap_or_else(|| "—".into())
}

/// Gráfico vetorial de blocos de 5 s dentro da caixa `#3F244B`, separando visualmente
/// Gameplay Estável (Rosa Vice), Resets DLSS/FG (Âmbar) e Carregamento/Menu (Cinza).
fn render_boot_timeline_chart(ui: &mut Ui, boot: &BootReport) {
    gta_preview_box(ui, 126.0, |p, r| {
        let pad = 12.0;
        let plot = Rect::from_min_max(
            pos2(r.left() + pad, r.top() + 24.0),
            pos2(r.right() - pad - 44.0, r.bottom() - 22.0),
        );
        // Legenda no topo
        p.text(
            pos2(r.left() + pad, r.top() + 11.0),
            Align2::LEFT_CENTER,
            "LINHA DO TEMPO POR BLOCO (~5 s) · MEDIANA DE QUADRO",
            font_cond_semi(12.0),
            TEXT_SECONDARY,
        );
        // Legenda colorida à direita
        let lx = r.right() - pad;
        p.text(pos2(lx, r.top() + 11.0), Align2::RIGHT_CENTER, "■ CARGA", font_cond_semi(11.0), Color32::from_rgb(0x96, 0x82, 0xA6));
        p.text(pos2(lx - 58.0, r.top() + 11.0), Align2::RIGHT_CENTER, "■ RESET/CFG", font_cond_semi(11.0), STATE_WARN);
        p.text(pos2(lx - 134.0, r.top() + 11.0), Align2::RIGHT_CENTER, "■ ESTÁVEL", font_cond_semi(11.0), VICE_PINK);

        // Referência 33.3 ms (30 FPS) e 16.6 ms (60 FPS) com rótulo limpo fora das barras
        let cap_ms = 80.0_f32;
        for (ms, lbl) in [(16.6_f32, "60 FPS"), (33.3_f32, "30 FPS")] {
            let y = plot.bottom() - (ms / cap_ms).clamp(0.0, 1.0) * plot.height();
            p.line_segment([pos2(plot.left(), y), pos2(plot.right(), y)], Stroke::new(0.8_f32, DIVIDER_LINE));
            p.text(pos2(r.right() - pad, y), Align2::RIGHT_CENTER, lbl, font_cond_semi(10.5), TEXT_MUTED);
        }

        let n = boot.samples.len().max(1);
        let step = (plot.width() / n as f32).max(1.5);
        let bw = (step * 0.78).max(1.2);
        for (i, s) in boot.samples.iter().enumerate() {
            let x = plot.left() + i as f32 * step;
            if x > plot.right() {
                break;
            }
            let h = ((s.median_ms as f32 / cap_ms).clamp(0.04, 1.0)) * plot.height();
            let col = match s.phase {
                SamplePhase::StableGameplay => VICE_PINK,
                SamplePhase::ResetOrConfig => STATE_WARN,
                SamplePhase::LoadingOrMenu => Color32::from_rgb(0x8E, 0x78, 0x9C),
            };
            p.rect_filled(
                Rect::from_min_max(pos2(x, plot.bottom() - h), pos2((x + bw).min(plot.right()), plot.bottom())),
                0.0,
                col,
            );
        }

        p.text(
            pos2(r.left() + pad, r.bottom() - 10.0),
            Align2::LEFT_CENTER,
            format!("{} blocos totais ({} estáveis · {} reset/cfg · {} carga)", boot.samples.len(), boot.stable.block_count, boot.resets.block_count, boot.loading.block_count),
            font_body(11.5),
            TEXT_MUTED,
        );
    });
}
