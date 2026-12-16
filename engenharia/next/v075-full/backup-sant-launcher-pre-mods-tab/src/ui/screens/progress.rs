//! Tela 1:1 de `PROCEDIMENTO` (execução ao vivo de `-Seco`, `Preload`, `Partida` e `Backup`).

use crate::core::model::LaunchMode;
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen, console_label};
use eframe::egui::{self, Align2, Rect, ScrollArea, Ui, pos2, vec2};

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();

    let (title, badge) = if let Some(job) = &app.job {
        let b = match job.done {
            None => ("EM ANDAMENTO", VICE_PINK),
            Some(0) if job.error.is_some() => ("CONCLUÍDO COM ERROS", STATE_ERR),
            Some(0) => ("CONCLUÍDO", STATE_OK),
            Some(_) => ("INTERROMPIDO / ERRO", STATE_ERR),
        };
        (job.mode.title(), Some(b))
    } else {
        ("PROCEDIMENTO", Some(("INATIVO", TEXT_MUTED)))
    };

    gta_top_header(ui, screen, title, &[], 0, style, badge);
    let dry_run = app.job.as_ref().is_some_and(|job| job.mode == LaunchMode::DryRun);
    let return_to = if dry_run { Screen::Diagnostics } else { Screen::Pause };

    for &act in actions {
        match act {
            NavAction::Back if !app.is_busy() => {
                app.go_screen(return_to);
                return;
            }
            NavAction::SquareAction if app.can_stop() => app.request_stop(),
            NavAction::SquareAction if dry_run && !app.is_busy() => {
                app.start_job(LaunchMode::DryRun);
                return;
            }
            _ => {}
        }
    }

    let content_top = screen.top() + 70.0;
    let content_bot = screen.bottom() - 56.0;
    let left_x = screen.left() + 24.0;
    let left_w = (screen.width() * 0.45).clamp(380.0, 580.0);
    let right_x = left_x + left_w + 42.0;
    let right_w = (screen.right() - 28.0 - right_x).max(280.0);

    let left_rect = Rect::from_min_max(pos2(left_x, content_top), pos2(left_x + left_w, content_bot));
    let right_rect = Rect::from_min_max(pos2(right_x, content_top), pos2(right_x + right_w, content_bot));

    let Some(job) = &app.job else {
        ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left_rect), |ui| {
            gta_notice_strip(
                ui,
                TEXT_SECONDARY,
                "NENHUMA OPERAÇÃO EXECUTADA NESTA SESSÃO",
                "Para verificar o lançamento sem abrir o jogo, use Avançado / Diagnóstico.",
            );
        });
        let prompts = [
            FooterPrompt {
                label: "Voltar",
                glyph: PromptGlyph::Back,
                enabled: true,
                id: "back",
            },
        ];
        if gta_footer_prompts(ui, screen, &prompts, style) == Some("back") {
            app.go_screen(return_to);
        }
        return;
    };

    // Coluna esquerda: Etapas do procedimento
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left_rect), |ui| {
        ui.spacing_mut().item_spacing.y = 0.0;
        gta_section_header(
            ui,
            &format!("{} · {}", job.version_name, console_label(&job.console)),
            0.0,
        );
        ui.add_space(4.0);

        for (i, step) in job.steps.iter().enumerate() {
            let (st_lbl, st_col) = match step.state.as_str() {
                "ok" => ("CONFERIDO", STATE_OK),
                "ativo" => ("EM ANDAMENTO", VICE_PINK),
                "plano" => ("PREVISTO", TEXT_MUTED),
                "na" => ("NÃO SE APLICA", TEXT_MUTED),
                "aviso" => ("ATENÇÃO", STATE_WARN),
                "falha" => ("FALHOU", STATE_ERR),
                _ => ("AGUARDANDO", TEXT_MUTED),
            };
            let is_active = step.state == "ativo";
            let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 54.0), egui::Sense::hover());
            if is_active {
                paint_white_sweep(ui.painter(), rect, 0.92);
            }
            ui.painter().line_segment(
                [rect.left_bottom(), rect.right_bottom()],
                egui::Stroke::new(1.0_f32, DIVIDER_LINE),
            );
            let fg = if is_active { TEXT_DARK } else { TEXT_PRIMARY };
            let sub_fg = if is_active { TEXT_DARK_MUTED } else { TEXT_MUTED };
            ui.painter().circle_filled(
                pos2(rect.left() + 12.0, rect.top() + 20.0),
                4.5,
                if is_active { VICE_MAGENTA } else { st_col },
            );
            ui.painter().text(
                pos2(rect.left() + 26.0, rect.top() + 18.0),
                Align2::LEFT_CENTER,
                format!("{}. {}", i + 1, step.name),
                font_body_med(15.0),
                fg,
            );
            if !step.detail.is_empty() {
                paint_clipped_text(
                    ui.painter(),
                    pos2(rect.left() + 26.0, rect.top() + 38.0),
                    rect.width() - 130.0,
                    &step.detail,
                    font_body(12.5),
                    sub_fg,
                );
            }
            ui.painter().text(
                pos2(rect.right() - 12.0, rect.top() + 18.0),
                Align2::RIGHT_CENTER,
                st_lbl,
                font_cond_bold(13.5),
                if is_active { TEXT_DARK } else { st_col },
            );
        }

        if let Some((error, msg)) = &app.notice {
            ui.colored_label(if *error { STATE_ERR } else { TEXT_SECONDARY }, msg);
        }
        if let Some(err) = &job.error {
            ui.add_space(12.0);
            gta_notice_strip(ui, STATE_ERR, "ERRO REPORTADO PELO SCRIPT", err);
        }
    });

    // Coluna direita: Comando despachado + Saída ao vivo do PowerShell 7
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right_rect), |ui| {
        gta_description_header(ui, "Resultado", None);
        if let Some(profile) = job.next_save {
            save_badge(ui, profile);
        }
        if let Some(mods) = job.next_mods {
            mods_status(ui, mods);
        }
        match job.done {
            Some(0) if job.error.is_some() => { ui.colored_label(STATE_ERR, "O runtime registrou um erro."); }
            Some(0) => { ui.label("Concluído."); }
            Some(_) => { ui.colored_label(STATE_ERR, "A operação terminou com erro."); }
            None => { ui.label(job.fps_status.as_deref().unwrap_or("Aguarde a conclusão.")); }
        }
        if job.warning_count > 0 {
            ui.colored_label(TEXT_MUTED, format!("Avisos registrados: {}", job.warning_count));
        }
        if job.mode == LaunchMode::DryRun {
            ui.colored_label(TEXT_SECONDARY, "Esta conferência só mostra o plano de abertura.");
        }
        ui.add_space(8.0);
        crate::ui::help::collapse(ui, "Comando e saída técnica", "job_details", |ui| {
        ui.colored_label(TEXT_MUTED, &job.command_preview);
        let box_h = (right_rect.bottom() - ui.cursor().top()).max(110.0);
        egui::Frame::NONE
            .fill(PREVIEW_BOX_BG)
            .stroke(egui::Stroke::new(1.0_f32, PREVIEW_BOX_STROKE))
            .inner_margin(egui::Margin::same(12))
            .show(ui, |ui| {
                ui.set_width(right_rect.width() - 24.0);
                let inner_h = (box_h - 24.0).max(110.0);
                ScrollArea::vertical()
                    .id_salt("job_console_out")
                    .max_height(inner_h)
                    .min_scrolled_height(inner_h)
                    .stick_to_bottom(true)
                    .show(ui, |ui| {
                        if job.output.is_empty() {
                            ui.label(
                                egui::RichText::new("Aguardando saída do script…")
                                    .font(font_mono(12.0))
                                    .color(TEXT_MUTED),
                            );
                        }
                        for line in &job.output {
                            ui.label(
                                egui::RichText::new(line)
                                    .font(font_mono(12.0))
                                    .color(TEXT_PRIMARY),
                            );
                        }
                    });
            });
        });
    });

    let busy = app.is_busy();
    let mut prompts = vec![FooterPrompt {
        label: if busy { "Aguarde concluir" } else { "Voltar" },
        glyph: PromptGlyph::Back,
        enabled: !busy,
        id: "back",
    }];
    if app.can_stop() {
        prompts.insert(0, FooterPrompt {
            label: "Encerrar jogo", glyph: PromptGlyph::Square, enabled: true, id: "stop",
        });
    } else if dry_run {
        prompts.insert(0, FooterPrompt {
            label: "Conferir novamente",
            glyph: PromptGlyph::Square,
            enabled: !busy,
            id: "dry",
        });
    }
    if let Some(pid) = gta_footer_prompts(ui, screen, &prompts, style) {
        match pid {
            "stop" => app.request_stop(),
            "dry" if !busy => app.start_job(LaunchMode::DryRun),
            "back" if !busy => app.go_screen(return_to),
            _ => {}
        }
    }
}
