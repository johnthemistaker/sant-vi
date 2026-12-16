use crate::core::{model::LaunchMode, tools::Admin};
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen};
use eframe::egui::{self, Context, Id, Rect, Response, ScrollArea, Ui, pos2};
use std::sync::OnceLock;

pub struct Topic {
    title: &'static str,
    answers: [&'static str; 4],
}

static GUIDE: OnceLock<Vec<Topic>> = OnceLock::new();
const MARKDOWN: &str = include_str!("../../../GUIA-DO-LANCADOR.md");
const LOCATOR: &str = "Onde eu mudo isso?";
const QUESTIONS: [&str; 4] = ["Preciso disso?", "O que muda?", "O que esperar?", "Qual o peso?"];
const DIAGNOSTICS: [(&str, &str); 6] = [
    ("Conferir sem abrir", "Verificar arquivos e comando"),
    ("Recarregar", "Reler o catálogo"),
    ("Binários em disco", "Localizar executáveis"),
    ("Sessões e logs", "Consultar partidas e falhas"),
    ("Saves e Cache", "Backups e arquivos preparados"),
    ("Ajustes técnicos", "Pool e opções do runtime"),
];

const ADMIN: [(&str, Admin); 3] = [
    ("Shader Heap NVIDIA 2048 MiB (Admin)", Admin::Heap),
    ("Aumentar para 10 s (Admin)", Admin::Increase),
    ("Restaurar padrão do Windows (Admin)", Admin::Restore),
];

fn topics() -> &'static [Topic] {
    GUIDE.get_or_init(|| {
        MARKDOWN.split_once("## Opções do lançador")
            .map(|(_, rest)| rest.split("## Configurações do jogo").next().unwrap_or_default())
            .unwrap_or_default()
            .lines()
            .filter_map(|line| {
                let cells: Vec<_> = line.strip_prefix('|')?.strip_suffix('|')?.split('|').map(str::trim).collect();
                if cells.len() != 5 || cells[0] == "Opção" || cells[0].starts_with("---") {
                    return None;
                }
                Some(Topic { title: cells[0], answers: [cells[1], cells[2], cells[3], cells[4]] })
            })
            .collect()
    })
}

fn topic_for(label: &str) -> Option<&'static Topic> {
    let title = match label {
        "Aquecer" | "Aquecer para jogar" | "Aquecer Cache" | "Aquecer Cache (jogar-ciclo1.ps1 -Modo preload)" => "Aquecer cache",
        "Conferir novamente" => "Conferir sem abrir",
        "Recarregar Logs" | "Atualizar Leitura da Fila e Processos" => "Recarregar",
        "Sessões" => "Sessões e logs",
        "Abrir Pasta de Medições (CNF-v1.2.4\\medicoes)" => "Abrir pasta de logs",
        "Boots Individuais" => "Partidas individuais",
        "Abrir Pasta no Explorer" => "Abrir pasta de logs",
        "Perfis Salvos" => "Perfis",
        "Guardar Perfil Atual" | "Guardar perfil agora" => "Guardar perfil",
        "Remover" => "Remover perfil",
        "Backup Agora" | "Fazer Backup Agora" => "Fazer backup",
        "Perfil de console (Series S / X)" => "Perfil de console",
        "Saves e Backups" => "Saves e Cache",
        "Pool de streaming (--stream-budget)" => "Pool de streaming",
        "Cap de FPS (LARP_FRAME_RATE)" => "Limite de FPS do runtime",
        "Restaurar ambiente exato de ciclo1.json" => "Restaurar ambiente do Ciclo 1",
        "Salvar" => "Salvar alterações",
        "Escolher versão" => "Versões",
        "Abrir Pasta de Saves (Larp-teste\\data)" | "Abrir Pasta de Backups" => "Abrir pasta de saves",
        "Abrir Pasta de Cache (Larp-teste\\cache)" => "Abrir pasta de cache",
        "Abrir Pasta da Fila (C:\\ReC-relatorios\\_work\\orq)" => "Abrir pasta da fila",
        "Selecionar" | "Executar" => "Selecionar ou executar",
        "Voltar" | "Voltar ao Pause" | "Menu" | "Fechar" => "Voltar ou fechar",
        "Aguarde concluir" => "Progresso",
        _ => label,
    };
    topics().iter().find(|t| t.title.eq_ignore_ascii_case(title))
}

pub fn focus(ctx: &Context, label: &str) {
    if let Some(topic) = topic_for(label) {
        ctx.data_mut(|data| data.insert_temp(Id::new("help_focus"), topic.title));
    }
}

pub fn take_focus(ctx: &Context) -> Option<&'static str> {
    ctx.data_mut(|data| {
        let topic = data.get_temp(Id::new("help_hover"))
            .or_else(|| data.get_temp(Id::new("help_focus")));
        data.remove::<&'static str>(Id::new("help_hover"));
        data.remove::<&'static str>(Id::new("help_focus"));
        topic
    })
}

pub fn tooltip(response: Response, label: &str) {
    if let Some(topic) = topic_for(label) {
        if label != "Ajuda" && (response.hovered() || response.has_focus()) {
            response.ctx.data_mut(|data| data.insert_temp(Id::new("help_hover"), topic.title));
        }
        let content = QUESTIONS.into_iter().zip(topic.answers)
            .map(|(q, a)| format!("{q} {a}")).collect::<Vec<_>>().join("\n\n");
        response.on_hover_text(content);
    }
}

pub fn collapse(ui: &mut Ui, label: &str, id: impl std::hash::Hash, body: impl FnOnce(&mut Ui)) {
    let section = egui::CollapsingHeader::new(label).id_salt(id).show(ui, body);
    tooltip(section.header_response, label);
}

pub fn explain(ui: &mut Ui, label: &str) {
    if let Some(topic) = topic_for(label) {
        for (q, a) in QUESTIONS.into_iter().zip(topic.answers) {
            ui.add_space(4.0);
            ui.label(egui::RichText::new(q).font(font_cond_semi(13.0)).color(TEXT_SECONDARY));
            ui.label(egui::RichText::new(a).font(font_body(14.0)).color(TEXT_PRIMARY));
        }
    }
}

pub fn shortcut(ui: &mut Ui, screen: Rect) {
    let pos = pos2(screen.left() + 28.0, screen.bottom() - 25.0);
    let rect = Rect::from_center_size(pos + egui::vec2(65.0, 0.0), egui::vec2(130.0, 29.0));
    let response = ui.interact(rect, Id::new("help_shortcut"), egui::Sense::click());
    ui.painter().text(pos, egui::Align2::LEFT_CENTER, "F1 / OPTIONS · AJUDA", font_cond_bold(14.0),
        if response.hovered() { VICE_PINK } else { TEXT_SECONDARY });
    if response.clicked() {
        ui.ctx().data_mut(|data| data.insert_temp(Id::new("open_help"), true));
    }
    tooltip(response, "Ajuda");
}

pub fn take_open(ctx: &Context) -> bool {
    ctx.data_mut(|d| {
        let open = d.get_temp::<bool>(Id::new("open_help")).unwrap_or_default();
        d.remove::<bool>(Id::new("open_help"));
        open
    })
}

pub fn topic_row(topic: &str) -> usize {
    topic_for(topic).and_then(|t| topics().iter().position(|row| row.title == t.title))
        .map_or(0, |i| i + 1)
}

pub fn open_at(app: &mut LauncherApp, topic: &str) {
    if app.screen == Screen::Guide { return; }
    app.guide_from = app.screen;
    app.guide_row = topic_row(topic);
    app.guide_scroll = true;
    app.go_screen(Screen::Guide);
}

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let guide = app.screen == Screen::Guide;
    let items = if guide { topics().len() + 1 } else { DIAGNOSTICS.len() + ADMIN.len() };
    let mut row = if guide { app.guide_row } else { app.diagnostic_row }.min(items - 1);
    let mut back = false;
    let mut run = false;
    let mut scroll = guide && std::mem::take(&mut app.guide_scroll);
    for action in actions {
        match action {
            NavAction::Up | NavAction::Down => {
                row = (row + if *action == NavAction::Down { 1 } else { items - 1 }) % items;
                app.motion.on_row_change();
                scroll = true;
            }
            NavAction::Confirm if !guide => run = true,
            NavAction::Back => back = true,
            _ => {}
        }
    }
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();
    gta_top_header(ui, screen, if guide { "Guia do lançador" } else { "Avançado / Diagnóstico" }, &[], 0, style, None);
    let left = Rect::from_min_max(
        pos2(screen.left() + 24.0, screen.top() + 95.0),
        pos2(screen.left() + screen.width() * 0.47, screen.bottom() - 64.0),
    );
    let right = Rect::from_min_max(
        pos2(left.right() + 42.0, left.top()),
        pos2(screen.right() - 30.0, left.bottom()),
    );
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left), |ui| {
        if !guide {
            ui.label(egui::RichText::new("Você normalmente não precisa disto.").font(font_body(15.0)).color(TEXT_SECONDARY));
            ui.add_space(10.0);
        }
        ScrollArea::vertical().id_salt(("help_items", guide)).max_height(left.height() - 28.0).show(ui, |ui| {
            for i in 0..items {
                let (label, hint) = if guide {
                    (if i == 0 { LOCATOR } else { topics()[i - 1].title }, "")
                } else if i < DIAGNOSTICS.len() { DIAGNOSTICS[i] }
                else { (ADMIN[i - DIAGNOSTICS.len()].0, "") };
                let admin = (!guide && i >= DIAGNOSTICS.len()).then(|| ADMIN[i - DIAGNOSTICS.len()].1);
                if !guide && i == DIAGNOSTICS.len() { gta_section_header(ui, "NVIDIA E TDR", 0.0); }
                let active = row == i;
                let item = gta_action_row(ui, Id::new(("help_entry", guide, i)), label, hint, None,
                    active, admin.is_none_or(|a| app.can_admin(a)), &app.motion);
                if active && scroll { ui.scroll_to_cursor(Some(egui::Align::Center)); }
                if item.clicked {
                    if !guide && (row == i || admin.is_some()) { run = true; }
                    row = i;
                    app.motion.on_row_change();
                }
            }
        });
    });
    if guide { app.guide_row = row; } else { app.diagnostic_row = row; }
    let admin = (!guide && row >= DIAGNOSTICS.len()).then(|| ADMIN[row - DIAGNOSTICS.len()]);
    let title = if let Some((name, _)) = admin { name }
        else if !guide { DIAGNOSTICS[row].0 }
        else if row == 0 { LOCATOR } else { topics()[row - 1].title };
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right), |ui| {
        gta_description_header(ui, title, None);
        ScrollArea::vertical().max_height(right.height() - 55.0).show(ui, |ui| {
            if !guide { app.diagnostics(ui); }
            if guide && row == 0 {
                let section = MARKDOWN.split_once("## Opções do lançador").map_or("", |(a, _)| a);
                for line in section.lines().skip_while(|l| !l.starts_with("| --- |")).skip(1) {
                    let Some((change, location)) = line.strip_prefix('|').and_then(|s| s.strip_suffix('|'))
                        .and_then(|s| s.split_once('|')) else { break; };
                    ui.label(egui::RichText::new(change.trim()).font(font_cond_semi(15.0)).color(TEXT_SECONDARY));
                    ui.label(egui::RichText::new(location.trim()).font(font_body(14.0)).color(TEXT_PRIMARY));
                    ui.add_space(8.0);
                }
            } else {
                focus(ui.ctx(), title);
                if matches!(title, "Resolução dos forks" | "Jogar" | "Jogar mesmo assim")
                    && let Some(boot) = app.fork_boot_resolution(app.ini_saved_value("resolution"))
                {
                    ui.label(format!("Próxima partida: {boot}"));
                }
                if title == "Compatibilidade do cache"
                    && let Some(reason) = app.management.cache_comparison_reason()
                {
                    ui.colored_label(TEXT_SECONDARY, reason);
                    ui.add_space(8.0);
                }
                if title == "Consultar atualizações" {
                    for line in app.management.diagnostic_notes() {
                        ui.colored_label(TEXT_MUTED, line);
                    }
                }
                explain(ui, title);
                if matches!(title, "Resumo da versão" | "Instalar versão")
                    && let Some(detail) = &app.management.release_detail
                {
                    ui.add_space(12.0);
                    ui.label(egui::RichText::new(&detail.nova).strong());
                    detail.render_summary(ui);
                }
            }
        });
    });
    let mut prompts = vec![FooterPrompt { label: "Voltar", glyph: PromptGlyph::Back, enabled: true, id: "back" }];
    if !guide {
        prompts.insert(0, FooterPrompt { label: "Executar", glyph: PromptGlyph::Confirm, enabled: !app.is_busy() && admin.is_none_or(|(_, action)| app.can_admin(action)), id: "run" });
    }
    match gta_footer_prompts(ui, screen, &prompts, style) {
        Some("back") => back = true,
        Some("run") => run = true,
        _ => {}
    }
    if back {
        app.go_screen(if guide { app.guide_from } else { Screen::Pause });
    } else if run && !guide && !app.is_busy() {
        if let Some((_, action)) = admin { app.admin(action); return; }
        match row {
            0 => app.start_job(LaunchMode::DryRun),
            1 => {
                let result = app.reload_all(None, false).map(|_| "Catálogo atualizado.".into());
                app.set_notice(result);
            }
            2 => { app.versions_tab = 1; app.versions_row = 0; app.go_screen(Screen::Versions); }
            3 => app.go_screen(Screen::Sessions),
            4 => app.go_screen(Screen::CacheSaves),
            5 => { app.settings_tab = super::screens::settings::TECHNICAL; app.settings_row = 0; app.go_screen(Screen::Settings); }
            _ => {}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn diagnostic_actions_have_all_four_answers() {
        for (title, _) in DIAGNOSTICS {
            let topic = topic_for(title).expect(title);
            assert!(topic.answers.iter().all(|answer| !answer.trim().is_empty()));
        }
    }
}
