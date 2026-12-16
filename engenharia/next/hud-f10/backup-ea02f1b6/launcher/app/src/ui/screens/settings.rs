//! Configurações do Sant Launcher, organizadas pelo efeito de cada ajuste.

use crate::core::model::LaunchMode;
use crate::core::settings_schema::{
    ChoiceDef, ControlKind, SETTINGS, SettingDef, SettingSection, choice_label,
    upscaler_render_size,
};
use crate::input::{NavAction, PromptPreference};
use crate::ui::components::*;
use crate::ui::icons::{PromptGlyph, paint_ds4_diagram};
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen, console_label, pool_label};
use eframe::egui::{self, Align2, Color32, Id, Rect, ScrollArea, Stroke, TextEdit, Ui, pos2, vec2};

pub(crate) const DISPLAY: usize = 0;
pub(crate) const CONTROLS: usize = 1;
const HUD: usize = 2;
const MEMORY: usize = 3;
pub(crate) const UPSCALING: usize = 4;
pub(crate) const FRAMES: usize = 5;
const QUALITY: usize = 6;
const SHADOWS: usize = 7;
const TEXTURES: usize = 8;
const WATER: usize = 9;
pub(crate) const TECHNICAL: usize = 10;
const TABS: [&str; TECHNICAL] = [
    "Tela", "Controles", "HUD e estatísticas", "Memória", "Upscaling",
    "Quadros", "Qualidade", "Sombras", "Texturas", "Água e volumétricos",
];

pub(crate) const CAPTURE_PLAN: [(Screen, usize, &str); TECHNICAL + 1] = [
    (Screen::Settings, DISPLAY, "01-tela.png"),
    (Screen::Settings, CONTROLS, "02-controles.png"),
    (Screen::Settings, HUD, "03-hud.png"),
    (Screen::Settings, MEMORY, "04-memoria.png"),
    (Screen::Settings, UPSCALING, "05-upscaling.png"),
    (Screen::Settings, FRAMES, "06-quadros.png"),
    (Screen::Settings, QUALITY, "07-qualidade.png"),
    (Screen::Settings, SHADOWS, "08-sombras.png"),
    (Screen::Settings, TEXTURES, "09-texturas.png"),
    (Screen::Settings, WATER, "10-agua-e-volumetricos.png"),
    (Screen::Settings, TECHNICAL, "11-ajustes-tecnicos.png"),
];

const POOL_PRESETS: [&str; 8] = ["default", "2048", "2400", "2600", "2800", "3000", "3200", "4096"];
const XEFG_DESCRIPTION: &str = "Geração de quadros Intel a 2×. Use XeSS-SR, DLSS ou FSR para fornecer os dados de cada quadro.";
pub(crate) const FG_CHOICES: [(&str, &str, &str); 9] = [
    ("default", "Automático", "Usa o gerador padrão da build."),
    ("dlss", "DLSS-G nativo", "Interpolação da NVIDIA com o gerador padrão desta versão."),
    ("uniforme", "DLSS-G · cadência uniforme", "Espaça os quadros gerados para suavizar a cadência."),
    ("anr", "ANR da Apex", "Usa a biblioteca da Apex para gerar quadros."),
    ("streamline", "DLSS-G via Streamline", "Usa a integração NVIDIA Streamline para apresentar os quadros."),
    ("fsr", "AMD FSR", "Gera um quadro extra com o runtime FidelityFX."),
    ("mvfg", "MVFG", "Usa o gerador de quadros da camada."),
    ("ditto", "DittoSR", "Usa o gerador do pacote DittoSR quando instalado."),
    ("xefg2", "Intel XeSS-FG", XEFG_DESCRIPTION),
];
const NEXT_GENERATORS: [(&str, &str, &str); 2] = [
    ("dlss", "DLSS-G nativo", "Geração NVIDIA de 2× a 4×, conforme o suporte do SDK e da GPU."),
    ("xess", "Intel XeFG nativo", "XeFG 2× com DLSS ou XeSS nesta RTX. O XeLL assume a redução de latência enquanto o XeFG está ativo."),
];
const FPS_CHOICES: [&str; 3] = ["30", "40", "60"];

#[derive(Clone)]
enum SettingsItem {
    Ini(&'static SettingDef),
    ConsoleProfile,
    FpsCapEnv,
    FrameGenerator,
    StreamBudget,
    // Aba Controle
    PromptStylePref,
    ReducedMotionToggle,
    // Aba Runtime
    OfficialBudgetToggle,
    OfficialFpsToggle,
    RestoreCiclo1Env,
}

impl SettingsItem {
    fn placement(&self) -> (usize, u8, &'static str) {
        match self {
            Self::ConsoleProfile => (DISPLAY, 0, "Saída"),
            Self::FpsCapEnv => (DISPLAY, 0, "Saída"),
            Self::OfficialFpsToggle => (FRAMES, 1, "Limite e sincronização"),
            Self::FrameGenerator => (FRAMES, 0, "Geração e latência"),
            Self::StreamBudget | Self::OfficialBudgetToggle => (MEMORY, 0, "Pool de streaming"),
            Self::PromptStylePref | Self::ReducedMotionToggle => (CONTROLS, 0, "Interface do lançador"),
            Self::RestoreCiclo1Env => (TECHNICAL, 2, "Ambiente do Ciclo 1"),
            Self::Ini(def) => match def.key {
                "resolution" => (DISPLAY, 0, "Saída"),
                "gamma" | "exposure" => (DISPLAY, 1, "Imagem"),
                "motion_blur" | "motion_blur_scale" | "motion_blur_limit" => (DISPLAY, 2, "Desfoque de movimento"),
                "first_person" => (CONTROLS, 1, "Câmera"),
                "hud_placement" | "hud_scale" | "language" => (HUD, 0, "Interface do jogo"),
                "hair_gpu_memory_budget" | "nvapi_cvv" => (MEMORY, 1, "Memória de vídeo"),
                "upscaler" | "upscaler_mode" | "upscaler_sharpening" | "ray_reconstruction" => (UPSCALING, 0, "Reconstrução"),
                "scaling_mode" | "taa" | "sharpen_intensity" => (UPSCALING, 1, "Escala e suavização"),
                "frame_generation" | "reflex" | "frame_warp" => (FRAMES, 0, "Geração e latência"),
                "frame_rate" | "sync_interval" => (DISPLAY, 0, "Saída"),
                "desired_fps" => (FRAMES, 1, "Limite e sincronização"),
                "async_compute_enabled" | "transfer_queues_enabled" => (FRAMES, 2, "Filas da GPU"),
                "texture_detail" | "texture_quality" | "decal_quality" | "pom_quality" => (TEXTURES, 0, "Detalhe e materiais"),
                "texture_streaming_quality" | "texture_upgrades_a_frame" | "texture_level_bias" | "decoration_texture_shift" => (TEXTURES, 1, "Streaming"),
                key if key.starts_with("texture_distance_") => (TEXTURES, 2, "Distâncias de texturas"),
                key if key.ends_with("_texture_limit") => (TEXTURES, 3, "Limites por tipo de objeto"),
                key if key.starts_with("water_") => (WATER, 1, "Água"),
                key if key.starts_with("volumetrics_") => (WATER, 0, "Volumetria"),
                key if key.starts_with("rt_") || key == "bvh_quality" => (SHADOWS, 1, "Ray tracing"),
                _ if def.section == SettingSection::CacheLayer => (TECHNICAL, 1, "Cache da camada"),
                _ if def.group == "SOMBRAS E RAY TRACING" => (SHADOWS, 0, "Qualidade das sombras"),
                _ if def.group == "CENÁRIO, VEGETAÇÃO E MODELOS" || def.key == "object_detail_distance" => (QUALITY, 1, "Cenário e modelos"),
                _ if def.group == "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS" => (QUALITY, 2, "Iluminação e reflexos"),
                _ => (QUALITY, 0, "Renderização"),
            },
        }
    }

    fn can_edit(&self) -> bool {
        !matches!(self, Self::Ini(def) if def.no_reader)
    }

    fn can_reset(&self) -> bool {
        self.can_edit() && !matches!(self, Self::RestoreCiclo1Env)
    }

    fn title(&self) -> &'static str {
        match self {
            Self::ConsoleProfile => "Perfil de console (Series S / X)",
            Self::FpsCapEnv => "Limite de FPS do runtime",
            Self::FrameGenerator => "Gerador de quadros",
            Self::StreamBudget => "Pool de streaming (--stream-budget)",
            Self::Ini(d) => d.label,
            Self::PromptStylePref => "Ícones do rodapé",
            Self::ReducedMotionToggle => "Reduzir animações",
            Self::OfficialBudgetToggle => "Ler pool do options.ini oficial",
            Self::OfficialFpsToggle => "Ler limite de FPS do options.ini oficial",
            Self::RestoreCiclo1Env => "Restaurar ambiente do Ciclo 1",
        }
    }
}

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let screen = ui.ctx().screen_rect();
    let style = app.prompt_style();
    let advanced = app.settings_tab == TECHNICAL;

    if !advanced {
        for &action in actions {
            if let Some(tab) = adjacent_tab(app.settings_tab, action) {
                select_tab(app, tab);
            }
        }
    }

    let heading = if advanced { "AJUSTES TÉCNICOS" } else { "CONFIGURAÇÕES" };
    ui.painter().text(
        pos2(screen.left() + 28.0, screen.top() + 19.0), Align2::LEFT_TOP,
        heading, font_cond_bold(31.0), TEXT_PRIMARY,
    );
    ui.painter().text(
        pos2(screen.right() - 28.0, screen.top() + 34.0), Align2::RIGHT_CENTER,
        &app.active_version().entry.nome,
        font_cond_semi(16.0), TEXT_PRIMARY,
    );

    if !advanced && let Some(tab) = tab_strip(ui, screen, app.settings_tab, style, app.motion.reduced) {
        select_tab(app, tab);
        ui.ctx().request_repaint();
    }

    let left_x = screen.left() + 28.0;
    let content_bot = screen.bottom() - 78.0;
    let content_top = screen.top() + if advanced { 83.0 } else { 143.0 };
    let compact = screen.width() < 1050.0;
    let body_size = (screen.height() / 42.0).clamp(17.0, 25.0);
    let left_w = if app.settings_tab == CONTROLS { (screen.width() * 0.32).max(380.0) }
        else if compact { (screen.width() - 84.0) * 0.67 }
        else { screen.width() * 0.56 };
    let left_rect = Rect::from_min_max(pos2(left_x, content_top), pos2(left_x + left_w, content_bot));
    let right_rect = Rect::from_min_max(pos2(left_rect.right() + 27.0, content_top), pos2(screen.right() - 28.0, content_bot));
    if app.has_unsaved_changes() {
        ui.painter().text(
            pos2(left_x + left_w - 170.0, content_top - 23.0), Align2::LEFT_CENTER,
            "ALTERAÇÕES NÃO SALVAS", font_cond_semi(15.0), VICE_PINK,
        );
    }
    let mut query_changed = false;
    let mut search_focused = false;
    let search_id = ui.id().with("settings_search_open");
    let details_id = ui.id().with("settings_details_open");
    let mut search_open = ui.ctx().data(|d| d.get_temp::<bool>(search_id).unwrap_or(false));
    let mut details_open = ui.ctx().data(|d| d.get_temp::<bool>(details_id).unwrap_or(false));
    if !advanced {
        let y = content_top - 34.0;
        let detail_btn = Rect::from_min_size(pos2(screen.right() - 138.0, y), vec2(110.0, 25.0));
        let search_btn = detail_btn.translate(vec2(-115.0, 0.0));
        let detail_label = if details_open { "Ocultar detalhes" } else { "Detalhes" };
        let details = ui.put(detail_btn, egui::Button::new(detail_label).frame(false));
        if details.clicked() {
            if details.clicked_by(egui::PointerButton::Primary) { details.surrender_focus(); }
            details_open = !details_open;
        }
        let toggle_search = ui.put(search_btn, egui::Button::new("Buscar").frame(false).selected(search_open)).clicked()
            || ui.input(|i| i.modifiers.ctrl && i.key_pressed(egui::Key::F));
        if toggle_search {
            search_open = !search_open;
            if !search_open { app.settings_search.clear(); query_changed = true; }
        }
        ui.ctx().data_mut(|d| { d.insert_temp(search_id, search_open); d.insert_temp(details_id, details_open); });
    }
    if !advanced && search_open {
        let search = Rect::from_min_size(pos2(left_x, content_top - 35.0), vec2(left_w.min(340.0), 27.0));
        let edit = ui.put(search, TextEdit::singleline(&mut app.settings_search).hint_text("Buscar em configurações"));
        if ui.input(|i| i.modifiers.ctrl && i.key_pressed(egui::Key::F)) { edit.request_focus(); }
        query_changed = edit.changed();
        search_focused = edit.has_focus() || edit.lost_focus();
        if search_focused && ui.input(|input| input.key_pressed(egui::Key::Escape)) {
            app.settings_search.clear();
            query_changed = true;
            edit.surrender_focus();
        }
    }

    // Construir lista de itens da aba ativa
    let items = build_items_for_tab(app);
    let total = items.len();
    if query_changed { app.settings_row = 0; }
    if total > 0 && app.settings_row >= total {
        app.settings_row = total - 1;
    }

    // ─── Navegação por Teclado e DualShock 4 ────────────────────────────────
    let list_tab_id = ui.id().with("settings_previous_list_tab");
    let previous_selection = ui.ctx().data_mut(|data| {
        let previous = data.get_temp::<(usize, usize)>(list_tab_id);
        data.insert_temp(list_tab_id, (app.settings_tab, app.settings_row));
        previous
    });
    let mut scroll_to_selected = query_changed || previous_selection != Some((app.settings_tab, app.settings_row));
    let mut scroll_delta = 0.0;
    if let Some(capture) = &app.capture
        && !capture.settings_only
    {
        let target = match capture.step {
            8 | 24 => items.iter().position(|item| matches!(item, SettingsItem::FrameGenerator)),
            12 => items.iter().position(|item| matches!(item, SettingsItem::Ini(def) if def.key == "upscaler")),
            _ => None,
        };
        if let Some(row) = target {
            app.settings_row = row;
            scroll_to_selected = true;
        }
    }

    for &act in actions {
        match act {
            NavAction::NextGroup => app.show_profile(),
            NavAction::Scroll(delta) => scroll_delta -= delta,
            NavAction::Up if total > 0 => {
                app.settings_row = if app.settings_row == 0 {
                    total - 1
                } else {
                    app.settings_row - 1
                };
                app.motion.on_row_change();
                scroll_to_selected = true;
            }
            NavAction::Down if total > 0 => {
                app.settings_row = (app.settings_row + 1) % total;
                app.motion.on_row_change();
                scroll_to_selected = true;
            }
            NavAction::Left if total > 0 => {
                step_item(app, &items[app.settings_row], -1);
            }
            NavAction::Right if total > 0 => {
                step_item(app, &items[app.settings_row], 1);
            }
            NavAction::Confirm if total > 0 => {
                activate_item(app, &items[app.settings_row]);
            }
            NavAction::SquareAction if total > 0 => {
                reset_item_to_default(app, &items[app.settings_row]);
            }
            NavAction::TriangleAction => {
                if app.has_unsaved_changes() {
                    app.commit_unsaved(!app.ini_drafts.is_empty(), app.has_runtime_changes());
                } else if !app.active_version().manifest.warm && app.active_version().entry.supports_preload() && !app.is_busy() {
                    app.start_job(LaunchMode::Preload);
                }
            }
            NavAction::Back if !search_focused => {
                app.go_screen(if advanced { Screen::Diagnostics } else { Screen::Pause });
                return;
            }
            _ => {}
        }
    }

    let list_rect = left_rect;
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(list_rect), |ui| {
        ui.style_mut().override_font_id = Some(egui::FontId::new(body_size, egui::FontFamily::Name("settings_body".into())));
        ui.spacing_mut().item_spacing.y = 0.0;
        ui.spacing_mut().scroll = egui::style::ScrollStyle::solid();
        ScrollArea::vertical()
            .id_salt(("settings_list", app.settings_tab))
            .max_height(list_rect.height())
            .animated(!app.motion.reduced)
            .auto_shrink([false, false])
            .show(ui, |ui| {
                if scroll_delta != 0.0 {
                    ui.scroll_with_delta(vec2(0.0, scroll_delta));
                }
                if total == 0 && !(advanced && app.active_version().entry.is_sant_vi_next()) {
                    ui.label("Nenhum ajuste encontrado.");
                }
                let mut last_group = None;
                for (idx, item) in items.iter().enumerate() {
                    let placement @ (tab, _, group) = item.placement();
                    if last_group != Some(placement) {
                        if !advanced && !app.settings_search.trim().is_empty() {
                            gta_section_header(ui, &format!("{} · {group}", TABS[tab]), if last_group.is_some() { 8.0 } else { 0.0 });
                        } else {
                            gta_section_header(ui, group, if last_group.is_some() { 8.0 } else { 0.0 });
                        }
                        last_group = Some(placement);
                    }
                    let selected = idx == app.settings_row;
                    let inter = render_item_row(ui, app, idx, item, selected);
                    if selected && scroll_to_selected {
                        ui.scroll_to_rect(
                            Rect::from_min_size(
                                pos2(ui.min_rect().left(), if idx == 0 { ui.min_rect().top() } else { ui.cursor().top() - option_height(ui) }),
                                vec2(ui.available_width(), option_height(ui)),
                            ),
                            None,
                        );
                    }
                    if inter.clicked {
                        app.settings_row = idx;
                        app.motion.on_row_change();
                        if inter.delta != 0 {
                            step_item(app, item, inter.delta);
                        } else if inter.toggled {
                            activate_item(app, item);
                        } else if let Some(frac) = inter.slider_value {
                            apply_slider_fraction(app, item, frac);
                        } else if matches!(
                            item,
                            SettingsItem::OfficialBudgetToggle
                                | SettingsItem::OfficialFpsToggle
                                | SettingsItem::ReducedMotionToggle
                                | SettingsItem::RestoreCiclo1Env
                        ) {
                            activate_item(app, item);
                        }
                    } else if let Some(frac) = inter.slider_value {
                        app.settings_row = idx;
                        apply_slider_fraction(app, item, frac);
                    }
                }

                // Na aba Runtime e LARP, incluir o editor completo de variáveis LARP_* / VKD3D_* e cache próprio
                if advanced && app.active_version().entry.forks.is_none() {
                    if app.active_version().entry.is_sant_vi_next() {
                        render_next_editor(ui, app);
                    } else {
                        render_runtime_env_editor(ui, app);
                    }
                }
            });
    });

    ui.ctx().data_mut(|data| data.insert_temp(list_tab_id, (app.settings_tab, app.settings_row)));

    // Contador das opções filtradas ou da aba ativa.
    if total > 0 {
        paint_list_counter(
            ui.painter(),
            pos2(left_x + 4.0, content_bot + 14.0),
            app.settings_row + 1,
            total,
        );
    }

    // ─── Coluna Direita: Descrição, Prévia Visual e Regras de Cache ─────────
    let generator_panel = matches!(items.get(app.settings_row), Some(SettingsItem::FrameGenerator))
        || (app.active_version().entry.is_sant_vi_next()
            && matches!(items.get(app.settings_row), Some(SettingsItem::Ini(def)) if crate::core::next::default_value(def.key).is_some()));
    if details_open || advanced || generator_panel || app.settings_tab == CONTROLS || app.notice.is_some() {
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right_rect), |ui| {
        ScrollArea::vertical()
            .id_salt(("settings_help", app.settings_tab, app.settings_row))
            .max_height(right_rect.height())
            .show(ui, |ui| {
                if let Some((is_err, msg)) = &app.notice {
                    ui.colored_label(if *is_err { STATE_ERR } else { TEXT_SECONDARY }, msg);
                    ui.add_space(8.0);
                }
                match items.get(app.settings_row) {
                    Some(item) => {
                        if app.settings_tab == CONTROLS {
                            render_controller_preview_pane(ui, app);
                        }
                        if details_open || advanced || generator_panel {
                            render_item_description_pane(ui, app, item);
                        }
                    }
                    None if advanced && app.active_version().entry.is_sant_vi_next() => {
                        ui.label("Console em Tela e pool em Memória. Alterar variáveis avançadas pode exigir novo aquecimento. Os caminhos do jogo, dos saves e do cache ficam protegidos.");
                    }
                    None => { ui.label("Busque pelo nome do ajuste ou pela chave do INI."); }
                }
            });
    });

    }

    // ─── Rodapé 1:1 ─────────────────────────────────────────────────────────
    let can_save = app.has_unsaved_changes() && app.save_block_reason().is_none();
    let needs_warm = !app.active_version().manifest.warm && app.active_version().entry.supports_preload();
    let prompts = [
        FooterPrompt { label: "Perfil do João", glyph: PromptGlyph::R2,
            enabled: !app.is_busy(), id: "joao" },
        FooterPrompt {
            label: if app.has_unsaved_changes() {
                "Salvar Alterações"
            } else if needs_warm {
                "Aquecer Cache"
            } else {
                "Salvar"
            },
            glyph: PromptGlyph::Triangle,
            enabled: can_save || (!app.has_unsaved_changes() && needs_warm && !app.is_busy()),
            id: "save",
        },
        FooterPrompt {
            label: "Restaurar Padrão",
            glyph: PromptGlyph::Square,
            enabled: items.get(app.settings_row).is_some_and(SettingsItem::can_reset),
            id: "default",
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
            "joao" => app.show_profile(),
            "save" => {
                if can_save {
                    app.commit_unsaved(!app.ini_drafts.is_empty(), app.has_runtime_changes());
                } else if !app.has_unsaved_changes() && needs_warm {
                    app.start_job(LaunchMode::Preload);
                }
            }
            "default" => {
                if let Some(item) = items.get(app.settings_row) {
                    reset_item_to_default(app, item);
                }
            }
            "back" => app.go_screen(if advanced { Screen::Diagnostics } else { Screen::Pause }),
            _ => {}
        }
    }
}

fn adjacent_tab(tab: usize, action: NavAction) -> Option<usize> {
    match action {
        NavAction::PrevTab => Some((tab + TABS.len() - 1) % TABS.len()),
        NavAction::NextTab => Some((tab + 1) % TABS.len()),
        _ => None,
    }
}

fn select_tab(app: &mut LauncherApp, tab: usize) {
    if tab != app.settings_tab {
        app.settings_tab = tab;
        app.settings_row = 0;
        app.settings_search.clear();
        app.motion.on_tab_change();
    }
}

fn tab_strip(ui: &mut Ui, screen: Rect, active: usize, style: crate::input::PromptStyle, reduced_motion: bool) -> Option<usize> {
    let bar = Rect::from_min_max(
        pos2(screen.left() + 28.0, screen.top() + 60.0),
        pos2(screen.left() + (screen.width() - 28.0).min(screen.height() * 1.23), screen.top() + 95.0),
    );
    let mut clicked = None;
    for (x, action, glyph, hint) in [
        (bar.left() + 18.0, NavAction::PrevTab, PromptGlyph::L1, "Aba anterior"),
        (bar.right() - 18.0, NavAction::NextTab, PromptGlyph::R1, "Próxima aba"),
    ] {
        let center = pos2(x, bar.center().y - 1.0);
        let response = ui.interact(Rect::from_center_size(center, vec2(36.0, bar.height())),
            ui.id().with(hint), egui::Sense::click()).on_hover_text(hint);
        crate::ui::icons::paint_prompt_glyph(ui.painter(), center, glyph, style, true);
        if response.clicked() {
            clicked = adjacent_tab(active, action);
            response.surrender_focus();
        }
    }

    let strip = bar.shrink2(vec2(44.0, 0.0));
    let follow_id = ui.id().with("settings_tab_follow");
    let follow = ui.ctx().data_mut(|data| {
        let follow = data.get_temp::<(usize, f32)>(follow_id) != Some((active, strip.width()));
        data.insert_temp(follow_id, (active, strip.width()));
        follow
    });
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(strip), |ui| {
        ScrollArea::horizontal().id_salt("settings_tabs").max_width(strip.width())
            .animated(!reduced_motion)
            .scroll_bar_visibility(egui::scroll_area::ScrollBarVisibility::AlwaysHidden)
            .show(ui, |ui| {
                ui.horizontal(|ui| {
                    ui.spacing_mut().item_spacing.x = 1.0;
                    for (index, label) in TABS.iter().enumerate() {
                        let selected = active == index;
                        let fg = if selected { TEXT_DARK } else { TEXT_PRIMARY };
                        let galley = ui.painter().layout_no_wrap(label.to_uppercase(), font_cond_bold(19.0), fg);
                        let (rect, response) = ui.allocate_exact_size(vec2(galley.size().x + 16.0, 34.0), egui::Sense::click());
                        let bg = if selected { TAB_ACTIVE_BG } else if response.hovered() { TAB_HOVER_BG } else { TAB_INACTIVE_BG };
                        ui.painter().add(egui::Shape::convex_polygon(
                            vec![rect.left_top() + vec2(6.0, 0.0), rect.right_top(),
                                 rect.right_bottom() - vec2(6.0, 0.0), rect.left_bottom()],
                            bg, Stroke::NONE,
                        ));
                        ui.painter().galley(rect.center() - galley.size() / 2.0, galley, fg);
                        if response.clicked() {
                            clicked = Some(index);
                            response.surrender_focus();
                        }
                        if (selected && follow) || response.has_focus() {
                            response.scroll_to_me(Some(egui::Align::Center));
                        }
                        response.on_hover_cursor(egui::CursorIcon::PointingHand);
                    }
                });
            });
    });
    clicked
}

fn build_items_for_tab(app: &LauncherApp) -> Vec<SettingsItem> {
    let entry = &app.active_version().entry;
    let fork = entry.forks.is_some();
    let next = entry.is_sant_vi_next();
    let mut items = vec![SettingsItem::ConsoleProfile, SettingsItem::StreamBudget];
    if !fork && !next {
        items.push(SettingsItem::FpsCapEnv);
        if !entry.is_candidate() {
            items.extend([SettingsItem::OfficialBudgetToggle, SettingsItem::OfficialFpsToggle]);
        }
    }
    if app.settings_tab == TECHNICAL {
        if next { items.clear(); }
        if !fork && !next {
            items.extend(SETTINGS.iter().filter(|def| def.section == SettingSection::CacheLayer).map(SettingsItem::Ini));
            if entry.is_ciclo1_official() { items.push(SettingsItem::RestoreCiclo1Env); }
        }
    } else {
        items.extend([SettingsItem::PromptStylePref, SettingsItem::ReducedMotionToggle]);
        items.extend(SETTINGS.iter().filter(|def| def.section != SettingSection::CacheLayer).map(|def| {
            if def.key == "frame_generator" { SettingsItem::FrameGenerator } else { SettingsItem::Ini(def) }
        }));
        if next {
            items.extend(crate::core::settings_schema::NEXT_SETTINGS.iter().map(SettingsItem::Ini));
        }
        let query = app.settings_search.trim().to_lowercase();
        items.retain(|item| {
            if query.is_empty() {
                item.placement().0 == app.settings_tab
            } else {
                item.title().to_lowercase().contains(&query)
                    || matches!(item, SettingsItem::Ini(def) if [def.key, def.label_en, def.group].iter()
                        .any(|term| term.to_lowercase().contains(&query)))
                    || matches!(item, SettingsItem::FrameGenerator if "frame_generator".contains(&query))
            }
        });
    }
    items.sort_by_key(|item| {
        let (tab, group, _) = item.placement();
        let order = match item {
            SettingsItem::FrameGenerator => 0,
            SettingsItem::Ini(def) if def.key == "frame_generation" => 1,
            SettingsItem::Ini(def) if def.no_reader => 4,
            SettingsItem::Ini(def) if def.section == SettingSection::Untested => 3,
            _ => 2,
        };
        (tab, group, order)
    });
    items
}

fn render_item_row(
    ui: &mut Ui,
    app: &LauncherApp,
    idx: usize,
    item: &SettingsItem,
    selected: bool,
) -> RowInteraction {
    let id = Id::new(("cfg_row", app.settings_tab, idx));
    match item {
        SettingsItem::ConsoleProfile => {
            let cur_i = if app.active_console == "series-x" { 2 } else { 1 };
            let modified = app.active_console != app.active_version().entry.console;
            gta_stepper_row(
                ui,
                id,
                item.title(),
                console_label(&app.active_console),
                cur_i,
                2,
                selected,
                modified,
                &app.motion,
            )
        }
        SettingsItem::FrameGenerator => {
            let choice = app.frame_generator_choice();
            let (key, name, _) = generator_description(app, choice);
            let choices: Vec<_> = selectable_generators(app).collect();
            let pos = choices.iter().position(|(key, _, _)| *key == choice);
            gta_stepper_row(
                ui, id, item.title(), generator_name(app, key, name), pos.map_or(0, |i| i + 1),
                choices.len(), selected, app.ini_drafts.contains_key("frame_generator"), &app.motion,
            )
        }
        SettingsItem::FpsCapEnv => {
            let cur = app.current_fps_cap();
            let pos = FPS_CHOICES.iter().position(|c| *c == cur).unwrap_or(2);
            let saved = app
                .active_version()
                .entry
                .ambiente
                .get("LARP_FRAME_RATE")
                .map(String::as_str)
                .unwrap_or("60");
            gta_stepper_row(
                ui,
                id,
                item.title(),
                &format!("{cur} FPS"),
                pos + 1,
                FPS_CHOICES.len(),
                selected,
                cur != saved,
                &app.motion,
            )
        }
        SettingsItem::StreamBudget => {
            let cfg = app.current_runtime_draft();
            let pos = POOL_PRESETS
                .iter()
                .position(|p| *p == cfg.budget)
                .unwrap_or(4);
            let frac = pos as f32 / (POOL_PRESETS.len() - 1) as f32;
            let modified = cfg.budget != app.active_version().entry.runtime_config().budget;
            gta_slider_row(
                ui,
                id,
                item.title(),
                &pool_label(&cfg.budget),
                frac,
                selected,
                modified,
                &app.motion,
            )
        }
        SettingsItem::OfficialBudgetToggle => {
            let cfg = app.current_runtime_draft();
            gta_toggle_row(
                ui,
                id,
                item.title(),
                cfg.official_budget,
                if cfg.official_budget { "Sim" } else { "Não" },
                selected,
                cfg.official_budget != app.active_version().entry.runtime_config().official_budget,
                &app.motion,
            )
        }
        SettingsItem::OfficialFpsToggle => {
            let cfg = app.current_runtime_draft();
            gta_toggle_row(
                ui,
                id,
                item.title(),
                cfg.official_fps,
                if cfg.official_fps { "Sim" } else { "Não" },
                selected,
                cfg.official_fps != app.active_version().entry.runtime_config().official_fps,
                &app.motion,
            )
        }
        SettingsItem::RestoreCiclo1Env => gta_action_row(
            ui,
            id,
            item.title(),
            if app.active_version().matches_ciclo1_json {
                "IDÊNTICO"
            } else {
                "RESTAURAR"
            },
            Some(if app.active_version().matches_ciclo1_json {
                STATE_OK
            } else {
                STATE_WARN
            }),
            selected,
            true,
            &app.motion,
        ),
        SettingsItem::PromptStylePref => {
            let pos = PromptPreference::ALL
                .iter()
                .position(|p| *p == app.input.preference)
                .unwrap_or(0);
            gta_stepper_row(
                ui,
                id,
                item.title(),
                app.input.preference.label(),
                pos + 1,
                PromptPreference::ALL.len(),
                selected,
                false,
                &app.motion,
            )
        }
        SettingsItem::ReducedMotionToggle => gta_toggle_row(
            ui,
            id,
            item.title(),
            app.motion.reduced,
            if app.motion.reduced { "Sim" } else { "Não" },
            selected,
            false,
            &app.motion,
        ),
        SettingsItem::Ini(def) if def.key == "frame_generation" => {
            let value = app.frame_multiplier();
            let choices: Vec<_> = frame_multipliers(app).collect();
            let pos = choices.iter().position(|choice| *choice == value);
            let label = choice_label(def, value).replace('x', "×");
            gta_stepper_row(ui, id, def.label, &label, pos.map_or(0, |i| i + 1), choices.len(),
                selected, app.ini_saved_value(def.key) != value, &app.motion)
        }
        SettingsItem::Ini(def) if def.no_reader => gta_action_row(
            ui, id, def.label, "Sem leitor confirmado", Some(TEXT_SECONDARY),
            selected, true, &app.motion,
        ),
        SettingsItem::Ini(def) => {
            let val = app.ini_draft_value(def.key);
            let modified = app.ini_drafts.contains_key(def.key);
            match def.control {
                ControlKind::Toggle => {
                    let is_on = val.eq_ignore_ascii_case("on");
                    let txt = if val == "default" {
                        "Padrão"
                    } else if is_on {
                        "Ativado"
                    } else {
                        "Desativado"
                    };
                    gta_toggle_row(ui, id, def.label, is_on, txt, selected, modified, &app.motion)
                }
                ControlKind::Slider if !def.choices.is_empty() => {
                    // Posição 0 = default, 1..=len = choices
                    let mut choices = selectable_choices(app, def);
                    let total = choices.clone().count() + 1;
                    let pos = if val == "default" {
                        0
                    } else {
                        choices.position(|c| c.value.eq_ignore_ascii_case(val))
                            .map(|i| i + 1)
                            .unwrap_or(0)
                    };
                    let frac = pos as f32 / (total - 1).max(1) as f32;
                    let txt = if val == "default" {
                        "Padrão".to_owned()
                    } else {
                        choice_label(def, val)
                    };
                    gta_slider_row(ui, id, def.label, &txt, frac, selected, modified, &app.motion)
                }
                ControlKind::Path => gta_action_row(
                    ui,
                    id,
                    def.label,
                    if val == "default" { "Padrão" } else { val },
                    Some(if val == "default" { STATE_OK } else { STATE_WARN }),
                    selected,
                    true,
                    &app.motion,
                ),
                _ => {
                    let choices = selectable_choices(app, def);
                    let offset = usize::from(allow_default(app, def.key));
                    let total = choices.clone().count() + offset;
                    let pos = if val == "default" {
                        offset
                    } else {
                        choices.into_iter().position(|c| c.value.eq_ignore_ascii_case(val))
                            .map_or(0, |i| i + 1 + offset)
                    };
                    let txt = if def.key == "resolution" && val == "default" {
                        app.fork_boot_resolution("default").map_or_else(
                            || choice_label(def, val),
                            |_| format!("Padrão ({})", app.display_resolution()),
                        )
                    } else {
                        choice_label(def, val)
                    };
                    gta_stepper_row(
                        ui,
                        id,
                        def.label,
                        &txt,
                        pos,
                        total,
                        selected,
                        modified,
                        &app.motion,
                    )
                }
            }
        }
    }
}

fn allow_default(app: &LauncherApp, key: &str) -> bool {
    !app.active_version().entry.is_sant_vi_next() || crate::core::next::default_value(key).is_none()
}

fn selectable_choices<'a>(app: &'a LauncherApp, def: &'a SettingDef)
    -> impl Iterator<Item = &'a ChoiceDef> + Clone + 'a
{
    let fork = app.active_version().entry.forks.as_ref()
        .filter(|fork| def.key == "resolution" && fork.resolution_by_env);
    let build = app.snap.capabilities.build(&app.active_version().entry.commit);
    def.choices.iter().filter(move |choice| {
        let supported = if def.key == "upscaler" {
            matches!(choice.value, "off" | "dlss" | "xess") && app.upscaler_support(choice.value).reason().is_none()
        } else if crate::core::capabilities::PROFILE_FIELDS.contains(&def.key) {
            crate::core::capabilities::field_support(build, def.key, choice.value).reason().is_none()
        } else {
            true
        };
        supported && fork.is_none_or(|fork| fork.resolutions.iter().any(|allowed| allowed == choice.value))
    })
}

fn selectable_generators(app: &LauncherApp) -> impl Iterator<Item = (&'static str, &'static str, &'static str)> + '_ {
    profile_generators(app).into_iter().filter(|(key, _, _)| app.generator_support(key).reason().is_none())
}

pub(crate) fn profile_generators(app: &LauncherApp) -> impl Iterator<Item = (&'static str, &'static str, &'static str)> + use<> {
    let equivalent = if app.active_version().entry.is_sant_vi_next() {
        None
    } else if app.active_version().entry.id == crate::core::model::NATIVE_FG_ID {
        Some("uniforme")
    } else if app.is_vodka() || app.current_fg_backend() == "streamline" {
        Some("streamline")
    } else {
        None
    };
    let redundant = equivalent.map(|route| if app.frame_generator_choice() == route { "dlss" } else { route });
    let choices: &'static [_] = if app.active_version().entry.is_sant_vi_next() { &NEXT_GENERATORS } else { &FG_CHOICES };
    choices.iter().copied().filter(move |(key, _, _)| Some(*key) != redundant)
}

pub(crate) fn generator_name(app: &LauncherApp, choice: &str, name: &'static str) -> &'static str {
    if app.active_version().entry.is_sant_vi_next() {
        name
    } else if choice == "dlss" && (app.is_vodka() || app.current_fg_backend() == "streamline") {
        "DLSS-G via Streamline"
    } else if choice == "dlss" && app.active_version().entry.id == crate::core::model::NATIVE_FG_ID {
        "DLSS-G · cadência uniforme"
    } else {
        name
    }
}

fn generator_description(app: &LauncherApp, choice: &str) -> (&'static str, &'static str, &'static str) {
    let key = if choice.starts_with("xefg") { "xefg2" } else { choice };
    let choices: &'static [_] = if app.active_version().entry.is_sant_vi_next() { &NEXT_GENERATORS } else { &FG_CHOICES };
    choices.iter().copied().find(|(id, _, _)| *id == key)
        .unwrap_or(("", "Gerador desconhecido", "Escolha um gerador disponível nesta versão."))
}

fn frame_multipliers(app: &LauncherApp) -> impl Iterator<Item = &'static str> + '_ {
    let xefg = app.frame_generator_choice().starts_with("xefg");
    ["off", "2x", "3x", "4x", "5x", "6x"].into_iter()
        .filter(move |value| (!xefg || *value != "off") && app.multiplier_support(value).reason().is_none())
}

#[cfg(test)]
mod fg_tests {
    use super::*;
    use crate::core::{launcher::WorkspacePaths, settings_schema::IniFile};
    use egui::{Context, Event, PointerButton, RawInput, Shape};
    use std::fs;

    #[test]
    fn next_preview_uses_private_drafts_and_never_dispatches_legacy_intel() {
        use crate::core::model::{LaunchMode, Values};
        let Ok(paths) = WorkspacePaths::discover() else { return; };
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let Some(index) = app.snap.versions.iter().position(|v| v.entry.is_sant_vi_next()) else { return; };
        app.select_version(index);
        let global = Values::from([
            ("upscaler".into(), "off".into()),
            ("frame_generator".into(), "xefg".into()),
            ("frame_generation".into(), "2x".into()),
        ]);
        app.portable.values = global.clone();
        app.set_ini_draft("upscaler", "xess".into());
        app.set_ini_draft("frame_generator", "xess".into());
        app.set_ini_draft("frame_generation", "2x".into());
        assert_eq!(app.frame_generator_choice(), "xess");
        assert_eq!(app.frame_multiplier(), "2x");
        assert_eq!(app.ini_draft_value("ray_reconstruction"), "off");
        assert_eq!(app.ini_draft_value("frame_warp"), "off");
        assert_eq!(app.intel_xefg_factor(), None);
        assert!(!app.intel_xess_enabled());
        assert_eq!(app.launch_fg_mode(LaunchMode::Play), None);
        let plan = app.profile_plan().unwrap();
        for (key, expected) in [("upscaler", "xess"), ("frame_generator", "xess"), ("frame_generation", "2x")] {
            let row = plan.rows.iter().find(|row| row.key == key).unwrap();
            assert_eq!(row.requested, expected);
            assert!(!row.detail.contains("Variável de boot"));
        }
        assert_eq!(app.portable.values, global);
        if app.next_support("frame_warp", "on") == crate::core::capabilities::Support::Ready {
            assert!(app.multiplier_support("3x").reason().is_some());
            app.set_ini_draft("upscaler", "dlss".into());
            app.set_ini_draft("frame_generation", "off".into());
            app.set_ini_draft("reflex", "boost".into());
            app.set_ini_draft("frame_warp", "on".into());
            app.set_ini_draft("ray_reconstruction", "on".into());
            assert_eq!(app.ini_draft_value("frame_warp"), "on");
            assert_eq!(app.ini_draft_value("ray_reconstruction"), "on");
            app.set_ini_draft("frame_generator", "dlss".into());
            for factor in ["2x", "3x", "4x"] {
                app.set_ini_draft("frame_generation", factor.into());
                assert_eq!(app.ini_draft_value("frame_warp"), "on");
                app.set_ini_draft("frame_warp", "off".into());
                app.set_ini_draft("frame_warp", "on".into());
                assert_eq!(app.ini_draft_value("frame_warp"), "on");
                assert!(app.fg_launch_issue(&app.profile_plan().unwrap()).is_none());
            }
            app.set_ini_draft("frame_generator", "xess".into());
            assert_eq!(app.ini_draft_value("frame_warp"), "on");
            assert_eq!(app.frame_multiplier(), "2x");
            app.set_ini_draft("frame_warp", "off".into());
            app.set_ini_draft("frame_warp", "on".into());
            assert_eq!(app.ini_draft_value("frame_warp"), "on");
            assert_eq!(app.ini_draft_value("ray_reconstruction"), "on");
            app.set_ini_draft("upscaler", "xess".into());
            assert_eq!(app.ini_draft_value("ray_reconstruction"), "off");
            assert_eq!(app.portable.values, global);
        }
    }

    #[test]
    fn local_anr_is_persisted_at_2x_and_dispatches_the_verified_recipe() {
        use crate::core::model::{JobEvent, LaunchMode, NativeFg};
        let Ok(paths) = WorkspacePaths::discover() else { return; };
        let catalog_root = paths.launcher_root.clone();
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let scratch = std::env::temp_dir().join(format!("sant-launcher-anr-{}", std::process::id()));
        fs::create_dir(&scratch).unwrap();
        let ids = ["ciclo1", "fork-vodka-v0-4-8", "larpcity-v1-3-0"];
        for id in ids {
            let Some(row) = app.snap.versions.iter().position(|v| v.entry.id == id) else { continue; };
            app.select_version(row);
            app.active_console = "series-x".into();
            assert!(selectable_generators(&app).any(|(choice, _, _)| choice == "anr"),
                "{id}: {:?}", app.generator_support("anr"));
            app.paths.launcher_root = scratch.clone();
            // The local ANR recipe is tested with DLSS-SR regardless of the user's global profile.
            app.portable.values.insert("upscaler".into(), "dlss".into());
            app.select_frame_generator("anr");
            let profile = app.paths.load_joao_profile().unwrap().unwrap();
            assert_eq!(profile["frame_generator"], "anr");
            assert_eq!(profile["frame_generation"], "2x");
            assert_eq!(frame_multipliers(&app).collect::<Vec<_>>(), ["off", "2x"]);
            let plan = app.profile_plan().unwrap();
            assert!(app.fg_launch_issue(&plan).is_none(), "{id}");
            assert!(!plan.edits.contains_key("frame_generator"));
            assert!(!plan.edits.contains_key("frame_generation"));
            assert_eq!(app.launch_fg_mode(LaunchMode::Play), Some(NativeFg::Anr));
            let mut version = app.active_version().clone();
            version.entry.fg_nativo = app.launch_fg_mode(LaunchMode::DryRun);
            let cache = version.manifest.cache_dir.display().to_string();
            assert_eq!(app.selected_manifest().cache_dir, version.manifest.cache_dir);
            app.paths.launcher_root = catalog_root.clone();
            let (tx, rx) = std::sync::mpsc::channel();
            let command = app.paths.launch_job(&version, "series-x", LaunchMode::DryRun, None, false, None, tx).unwrap();
            assert!(command.contains("-FgNativo anr"));
            let mut output = String::new();
            loop {
                match rx.recv_timeout(std::time::Duration::from_secs(30)).unwrap() {
                    JobEvent::Line(line, _) => { output.push_str(&line); output.push('\n'); }
                    JobEvent::Done(code) => { assert_eq!(code.unwrap(), 0, "{id}\n{output}"); break; }
                }
            }
            for evidence in [&format!("{id}-anr.exe"), "LARP_FRAME_GENERATION=2x", "LARP_FRAME_GENERATOR=dlss",
                "LARP_FG_BACKEND=anr", "FG-V.B20\\dlssg\\nvngx_dlssg.dll", &format!("LARP_CACHE_DIR={cache}\n")] {
                assert!(output.contains(evidence), "{id}: missing {evidence}\n{output}");
            }
            let mut changed_release = version.clone();
            changed_release.entry.commit.clear();
            let (tx, _) = std::sync::mpsc::channel();
            assert!(app.paths.launch_job(&changed_release, "series-x", LaunchMode::DryRun, None, false, None, tx).is_err());
        }
        fs::remove_dir_all(scratch).unwrap();
    }

    #[test]
    fn xefg_persists_and_dispatches_all_installed_versions_at_2x() {
        use crate::core::model::{JobEvent, LaunchMode};
        let Ok(paths) = WorkspacePaths::discover() else { return; };
        let root = paths.launcher_root.clone();
        if !root.join("fg/xefg-local/ciclo1.json").is_file() { return; }
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let scratch = std::env::temp_dir().join(format!("sant-launcher-xefg-{}", std::process::id()));
        fs::create_dir(&scratch).unwrap();
        for (id, prefix, exe) in [
            ("ciclo1", "LARP", "larp.exe"),
            ("fork-vodka-v0-4-8", "LARP", "fork-vodka-v0-4-8-xefg.exe"),
            ("larpcity-v1-3-0", "LARP", "larpcity-v1-3-0-xefg.exe"),
            ("fork-clancy-v1-6-2", "CLANCY", "clancy.exe"),
        ] {
            let Some(row) = app.snap.versions.iter().position(|v| v.entry.id == id) else { continue; };
            app.select_version(row);
            app.paths.launcher_root = scratch.clone();
            assert!(selectable_generators(&app).any(|(choice, _, _)| choice == "xefg2"), "{id}");
            app.select_frame_generator("xefg2");
            let values = app.paths.load_joao_profile().unwrap().unwrap();
            assert_eq!(values["frame_generator"], "xefg");
            assert_eq!(values["frame_generation"], "2x");
            app.portable.values = values;
            assert_eq!(frame_multipliers(&app).collect::<Vec<_>>(), ["2x"]);
            for bad in ["3x", "4x"] {
                app.portable.values.insert("frame_generation".into(), bad.into());
                assert!(app.intel_xefg_factor().is_none(), "{id} {bad}");
                assert!(app.fg_launch_issue(&app.profile_plan().unwrap()).is_some(), "{id} {bad}");
            }
            app.portable.values = app.paths.load_joao_profile().unwrap().unwrap();
            app.snap.xefg_sdk_valid = false;
            assert!(app.intel_xefg_factor().is_none(), "{id}");
            assert!(app.fg_launch_issue(&app.profile_plan().unwrap()).is_some(), "{id}");
            app.snap.xefg_sdk_valid = true;
            assert_eq!(app.intel_xefg_factor(), Some(2));
            let plan = app.profile_plan().unwrap();
            assert!(app.fg_launch_issue(&plan).is_none(), "{id}");
            assert!(!plan.edits.contains_key("frame_generator"));
            assert!(!plan.edits.contains_key("frame_generation"));

            app.paths.launcher_root = root.clone();
            let mut version = app.active_version().clone();
            version.entry.fg_nativo = app.launch_fg_mode(LaunchMode::DryRun);
            let (tx, rx) = std::sync::mpsc::channel();
            let cmd = app.paths.launch_job(&version, "series-x", LaunchMode::DryRun, app.intel_xefg_factor(), false, None, tx).unwrap();
            assert!(cmd.contains("-IntelXeFG 2"), "{cmd}");
            let mut output = String::new();
            loop {
                match rx.recv_timeout(std::time::Duration::from_secs(30)).unwrap() {
                    JobEvent::Line(line, _) => { output.push_str(&line); output.push('\n'); }
                    JobEvent::Done(code) => { assert_eq!(code.unwrap(), 0, "{id}\n{output}"); break; }
                }
            }
            let cache = version.manifest.cache_dir.display();
            for evidence in [exe.to_string(), format!("{prefix}_XESS_FG=2"), format!("{prefix}_FRAME_GENERATION=off"),
                format!("{prefix}_CACHE_DIR={cache}\n")] {
                assert!(output.contains(&evidence), "{id}: missing {evidence}\n{output}");
            }
            assert!(!output.contains("LARP_ANR_PATH="), "{id}\n{output}");
        }
        fs::remove_file(scratch.join("perfil-do-joao.json")).unwrap();
        fs::remove_dir(scratch).ok(); // The profile saver may keep a rollback copy.
    }

    #[test]
    fn installed_families_keep_the_selected_generator_in_the_launch_plan() {
        let Ok(paths) = WorkspacePaths::discover() else { return; };
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let scratch = std::env::temp_dir().join(format!("sant-launcher-fg-test-{}", std::process::id()));
        fs::create_dir(&scratch).unwrap();
        app.paths.launcher_root = scratch.clone();
        app.portable.values.clear();

        let ctx = Context::default();
        install_theme(&ctx);
        let frame = |app: &mut LauncherApp, events: Vec<Event>, actions: &[NavAction]| {
            ctx.run(RawInput {
                events,
                screen_rect: Some(Rect::from_min_size(pos2(0.0, 0.0), egui::vec2(1280.0, 720.0))),
                ..Default::default()
            }, |ctx| {
                egui::CentralPanel::default().show(ctx, |ui| render(app, ui, actions));
            })
        };

        let load_ini = |app: &LauncherApp, key: &str, factor: &str| {
            let version = app.active_version();
            let caps = app.snap.capabilities.build(&version.entry.commit);
            let plan = app.profile_plan().unwrap();
            assert!(app.fg_launch_issue(&plan).is_none(), "{}", version.entry.id);
            let ini = app.settings_for(version).unwrap();
            let path = scratch.join(format!("{}-{key}.ini", version.entry.id));
            fs::write(&path, ini.apply_build_changes(&plan.edits, caps).unwrap()).unwrap();
            let prepared = IniFile::load(&path).unwrap();
            assert_eq!(prepared.value_or_default("frame_generator"), key, "{}", path.display());
            assert_eq!(prepared.value_or_default("frame_generation"), factor, "{}", path.display());
        };

        for (id, mvfg) in [
            ("ciclo1", true), ("fork-clancy-v1-6-2", true), ("fork-vodka-v0-4-8", false),
            ("larpcity-v1-3-0", true), ("fg-nativo", true),
        ] {
            let Some(idx) = app.snap.versions.iter().position(|v| v.entry.id == id) else { continue; };
            app.select_version(idx);
            app.settings_tab = FRAMES;
            app.settings_row = build_items_for_tab(&app).iter()
                .position(|item| matches!(item, SettingsItem::FrameGenerator)).unwrap();
            assert_eq!(app.generator_support("mvfg").reason().is_none(), mvfg, "{id}");
            assert!(app.generator_support("fsr").reason().is_none(), "{id}");
            app.select_frame_generator("fsr");
            app.select_frame_multiplier("2x");
            assert!(app.multiplier_support("3x").reason().is_some(), "{id}");
            load_ini(&app, "fsr", "2x");

            // Right/Left are the shared keyboard and controller navigation actions.
            let _ = frame(&mut app, vec![], &[NavAction::Right]);
            assert_ne!(app.frame_generator_choice(), "fsr", "{id}");
            let _ = frame(&mut app, vec![], &[NavAction::Left]);
            assert_eq!(app.frame_generator_choice(), "fsr", "{id}");

            if mvfg {
                app.select_frame_generator("mvfg");
                app.select_frame_multiplier("6x");
                load_ini(&app, "mvfg", "6x");
            }
        }

        let idx = app.snap.versions.iter().position(|v| v.entry.id == "fg-streamline").unwrap();
        app.select_version(idx);
        assert!(app.generator_support("streamline").reason().is_none());
        assert!(app.generator_support("fsr").reason().is_some());
        assert!(app.fg_launch_issue(&app.profile_plan().unwrap()).is_some());
        app.select_frame_generator("streamline");
        app.select_frame_multiplier("2x");
        load_ini(&app, "dlss", "2x");

        let ciclo1 = app.snap.versions.iter().position(|v| v.entry.id == "ciclo1").unwrap();
        app.select_version(ciclo1);
        app.select_frame_generator("dlss");
        // On a shorter viewport some available generators are below the fold.
        let mut point = None;
        for _ in 0..12 {
            // Let wheel scrolling settle before using screen coordinates for the click.
            for _ in 0..50 { let _ = frame(&mut app, vec![], &[]); }
            let output = frame(&mut app, vec![], &[]);
            point = output.shapes.into_iter().find_map(|shape| {
                if let Shape::Text(label) = shape.shape
                    && label.galley.job.text == "AMD FSR" && label.pos.x > 650.0
                {
                    let center = label.pos + egui::vec2(20.0, 8.0);
                    return shape.clip_rect.contains(center).then_some(center);
                }
                None
            });
            if point.is_some() { break; }
            let _ = frame(&mut app, vec![
                Event::PointerMoved(pos2(1030.0, 530.0)),
                Event::MouseWheel { unit: egui::MouseWheelUnit::Point,
                    delta: vec2(0.0, -80.0), modifiers: Default::default() },
            ], &[]);
        }
        let point = point.expect("the generator list scrolls AMD FSR into view");
        let _ = frame(&mut app, vec![Event::PointerMoved(point)], &[]);
        for pressed in [true, false] {
            let _ = frame(&mut app, vec![Event::PointerButton {
                pos: point, button: PointerButton::Primary, pressed, modifiers: Default::default(),
            }], &[]);
        }
        assert_eq!(app.frame_generator_choice(), "fsr");
        assert_eq!(app.paths.load_joao_profile().unwrap().unwrap()["frame_generator"], "fsr");
        load_ini(&app, "fsr", "2x");

        let version = &mut app.snap.versions[app.selected_version];
        fs::write(scratch.join("amd_fidelityfx_framegeneration_dx12.dll"), []).unwrap();
        version.effective_env.insert("LARP_FSR_PATH".into(), scratch.to_string_lossy().into_owned());
        assert!(app.generator_support("fsr").reason().is_some());
        assert!(app.fg_launch_issue(&app.profile_plan().unwrap()).is_some());
        assert_eq!(app.frame_generator_choice(), "fsr");
        fs::remove_dir_all(scratch).unwrap();
    }

    #[test]
    fn forks_with_local_fg_use_their_ini_in_the_launch_plan() {
        use crate::core::capabilities::PlanStatus;
        let Ok(paths) = WorkspacePaths::discover() else { return; };
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let rows: Vec<_> = app.snap.versions.iter().enumerate().filter_map(|(row, v)|
            v.entry.forks.as_ref().is_some_and(|fork| fork.fg_per_version).then_some(row)
        ).collect();
        for row in rows {
            app.select_version(row);
            let saved_mode = app.ini_saved_value("frame_generation").to_owned();
            let other_mode = if saved_mode == "off" { "2x" } else { "off" };
            app.portable.values.insert("frame_generation".into(), other_mode.into());
            assert_eq!(app.frame_multiplier(), saved_mode);
            let plan = app.profile_plan().unwrap();
            let mode = plan.rows.iter().find(|row| row.key == "frame_generation").unwrap();
            assert_eq!(mode.status, PlanStatus::Applied);
            assert_eq!(mode.value.as_deref(), Some(saved_mode.as_str()));
            assert!(!plan.edits.contains_key("frame_generation"));
            assert_eq!(app.portable.values["frame_generation"], other_mode);
        }
    }
}

#[cfg(test)]
#[test]
fn intel_sr_and_fg_dispatch_together_for_installed_versions() {
    use crate::core::{
        capabilities::PlanStatus, launcher::WorkspacePaths, model::{JobEvent, LaunchMode, Values},
        settings_schema::IniFile,
    };
    let Ok(paths) = WorkspacePaths::discover() else { return; };
    let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
    let integrated = ["ciclo1", "fg-nativo", "fg-streamline", "fork-vodka-v0-5-2",
        "fork-vodka-v0-4-15", "fork-clancy-v1-7-5", "fork-clancy-v1-7-1-test-1"];
    for index in 0..app.snap.versions.len() {
        app.select_version(index);
        let id = app.active_version().entry.id.clone();
        if !integrated.contains(&id.as_str()) { continue; }
        app.portable.values.insert("upscaler".into(), "xess".into());
        let fg = Values::from([
            ("frame_generator".into(), "xefg".into()),
            ("frame_generation".into(), "2x".into()),
        ]);
        if app.fg_uses_build_ini() {
            let path = app.paths.settings_path(app.active_version()).unwrap();
            let bytes = app.settings_for(app.active_version()).unwrap().apply_changes(&fg).unwrap();
            let scratch = std::env::temp_dir().join(format!("sant-launcher-xess-{}-{id}.ini", std::process::id()));
            std::fs::write(&scratch, bytes).unwrap();
            let ini = IniFile::load(&scratch).unwrap();
            std::fs::remove_file(&scratch).unwrap();
            app.snap.settings.insert(path, Ok(ini));
        } else {
            app.portable.values.extend(fg);
        }
        assert!(app.intel_xess_enabled(), "{id}");
        let factor = app.intel_xefg_factor();
        assert_eq!(factor, Some(2), "{id}");
        let plan = app.profile_plan().unwrap();
        assert!(app.fg_launch_issue(&plan).is_none(), "{id}");
        let sr = plan.rows.iter().find(|row| row.key == "upscaler").unwrap();
        assert_eq!(sr.status, PlanStatus::Applied, "{id}");
        assert_eq!(sr.value.as_deref(), Some("xess"), "{id}");
        let mut version = app.active_version().clone();
        version.entry.fg_nativo = None;
        let (tx, rx) = std::sync::mpsc::channel();
        app.paths.launch_job(&version, "series-x", LaunchMode::DryRun, factor, true, None, tx).unwrap();
        let mut output = String::new();
        loop {
            match rx.recv_timeout(std::time::Duration::from_secs(40)).unwrap() {
                JobEvent::Line(line, _) => { output.push_str(&line); output.push('\n'); }
                JobEvent::Done(code) => { assert_eq!(code.unwrap(), 0, "{id}\n{output}"); break; }
            }
        }
        let prefix = version.entry.forks.as_ref().map_or("LARP", |fork| fork.prefixo.as_str());
        for env in ["UPSCALER=xess", "XESS_FG=2", "FRAME_GENERATION=off"] {
            assert!(output.contains(&format!("{prefix}_{env}")), "{id}\n{output}");
        }
    }
}

fn step_item(app: &mut LauncherApp, item: &SettingsItem, delta: i32) {
    if !item.can_edit() { return; }
    match item {
        SettingsItem::ConsoleProfile => {
            let next = if app.active_console == "series-x" {
                "series-s"
            } else {
                "series-x"
            };
            let mut cfg = app.current_runtime_draft();
            cfg.console = next.to_owned();
            app.set_runtime_draft(cfg);
        }
        SettingsItem::FrameGenerator => {
            let choices: Vec<_> = selectable_generators(app).map(|(key, _, _)| key).collect();
            if choices.is_empty() { return; }
            let next = match choices.iter().position(|key| *key == app.frame_generator_choice()) {
                Some(current) => (current as i32 + delta).rem_euclid(choices.len() as i32) as usize,
                None if delta < 0 => choices.len() - 1,
                None => 0,
            };
            app.select_frame_generator(choices[next]);
        }
        SettingsItem::FpsCapEnv => {
            let cur = app.current_fps_cap();
            let pos = FPS_CHOICES.iter().position(|c| *c == cur).unwrap_or(2) as i32;
            let next = (pos + delta).rem_euclid(FPS_CHOICES.len() as i32) as usize;
            app.set_fps_cap(FPS_CHOICES[next]);
        }
        SettingsItem::StreamBudget => {
            let mut cfg = app.current_runtime_draft();
            let pos = POOL_PRESETS
                .iter()
                .position(|p| *p == cfg.budget)
                .unwrap_or(4) as i32;
            let next = (pos + delta).clamp(0, POOL_PRESETS.len() as i32 - 1) as usize;
            cfg.budget = POOL_PRESETS[next].to_owned();
            cfg.official_budget = false;
            app.set_runtime_draft(cfg);
        }
        SettingsItem::OfficialBudgetToggle
        | SettingsItem::OfficialFpsToggle
        | SettingsItem::ReducedMotionToggle => {
            activate_item(app, item);
        }
        SettingsItem::PromptStylePref => {
            let pos = PromptPreference::ALL
                .iter()
                .position(|p| *p == app.input.preference)
                .unwrap_or(0) as i32;
            let next = (pos + delta).rem_euclid(PromptPreference::ALL.len() as i32) as usize;
            app.input.preference = PromptPreference::ALL[next];
            app.save_ui_prefs();
        }
        SettingsItem::Ini(def) if def.key == "frame_generation" => {
            let choices: Vec<_> = frame_multipliers(app).collect();
            if choices.is_empty() { return; }
            let next = match choices.iter().position(|value| *value == app.frame_multiplier()) {
                Some(current) => (current as i32 + delta).rem_euclid(choices.len() as i32) as usize,
                None if delta < 0 => choices.len() - 1,
                None => 0,
            };
            app.select_frame_multiplier(choices[next]);
        }
        SettingsItem::Ini(def) if !def.choices.is_empty() => {
            let cur = app.ini_draft_value(def.key);
            if def.control == ControlKind::Toggle {
                let next = if cur == "on" { "off" } else { "on" };
                app.set_ini_draft(def.key, next.to_owned());
            } else {
                let choices = selectable_choices(app, def);
                let offset = usize::from(allow_default(app, def.key));
                let total = (choices.clone().count() + offset) as i32;
                if total == 0 { return; }
                let pos = if cur == "default" { Some(0) } else {
                    choices.clone().position(|c| c.value.eq_ignore_ascii_case(cur)).map(|i| (i + offset) as i32)
                };
                let next = match pos {
                    Some(pos) if def.control == ControlKind::Slider => (pos + delta).clamp(0, total - 1),
                    Some(pos) => (pos + delta).rem_euclid(total),
                    None if delta < 0 && def.control != ControlKind::Slider => total - 1,
                    None => 0,
                } as usize;
                let val = next.checked_sub(offset).and_then(|idx| choices.into_iter().nth(idx))
                    .map_or_else(|| "default".to_owned(), |choice| choice.value.to_owned());
                app.set_ini_draft(def.key, val);
            }
        }
        _ => {}
    }
}

fn apply_slider_fraction(app: &mut LauncherApp, item: &SettingsItem, frac: f32) {
    if !item.can_edit() { return; }
    match item {
        SettingsItem::StreamBudget => {
            let idx = (frac * (POOL_PRESETS.len() - 1) as f32).round() as usize;
            let mut cfg = app.current_runtime_draft();
            cfg.budget = POOL_PRESETS[idx.min(POOL_PRESETS.len() - 1)].to_owned();
            cfg.official_budget = false;
            app.set_runtime_draft(cfg);
        }
        SettingsItem::Ini(def) if !def.choices.is_empty() => {
            let choices = selectable_choices(app, def);
            let total = choices.clone().count() + 1;
            let idx = (frac * (total - 1) as f32).round() as usize;
            let val = idx.checked_sub(1).and_then(|index| choices.into_iter().nth(index))
                .map_or_else(|| "default".to_owned(), |choice| choice.value.to_owned());
            app.set_ini_draft(def.key, val);
        }
        _ => {}
    }
}

fn activate_item(app: &mut LauncherApp, item: &SettingsItem) {
    match item {
        SettingsItem::FrameGenerator => step_item(app, item, 1),
        SettingsItem::Ini(def) if def.key == "upscaler" => step_item(app, item, 1),
        SettingsItem::OfficialBudgetToggle => {
            let mut cfg = app.current_runtime_draft();
            cfg.official_budget = !cfg.official_budget;
            app.set_runtime_draft(cfg);
        }
        SettingsItem::OfficialFpsToggle => {
            let mut cfg = app.current_runtime_draft();
            cfg.official_fps = !cfg.official_fps;
            app.set_runtime_draft(cfg);
        }
        SettingsItem::ReducedMotionToggle => {
            app.motion.reduced = !app.motion.reduced;
            app.save_ui_prefs();
        }
        SettingsItem::RestoreCiclo1Env => {
            if let Some(c1) = app.snap.ciclo1_json_data.clone() {
                let mut cfg = app.current_runtime_draft();
                cfg.budget = c1.budget;
                cfg.cache.clear();
                cfg.official_budget = false;
                cfg.official_fps = false;
                cfg.vars = c1.env;
                app.vars_editor_text = crate::core::launcher::format_vars(&cfg.vars);
                app.set_runtime_draft(cfg);
                app.set_notice(Ok(
                    "Rascunho restaurado para o ambiente exato de ciclo1.json. Pressione Salvar (△) para gravar.".into(),
                ));
            }
        }
        _ => step_item(app, item, 1),
    }
}

fn reset_item_to_default(app: &mut LauncherApp, item: &SettingsItem) {
    if !item.can_reset() { return; }
    match item {
        SettingsItem::Ini(def) if def.key == "frame_generation" => {
            let value = if app.frame_generator_choice().starts_with("xefg") { "2x" } else { "off" };
            app.select_frame_multiplier(value);
        }
        SettingsItem::Ini(def) => app.set_ini_draft(def.key, "default".to_owned()),
        SettingsItem::FpsCapEnv => app.set_fps_cap("60"),
        SettingsItem::FrameGenerator => app.select_frame_generator(if app.active_version().entry.is_sant_vi_next() { "dlss" } else { "default" }),
        SettingsItem::StreamBudget => {
            let mut cfg = app.current_runtime_draft();
            cfg.budget = if app.active_version().entry.is_ciclo1_official() || app.active_version().entry.is_sant_vi_next() {
                "2800".into()
            } else {
                "default".into()
            };
            app.set_runtime_draft(cfg);
        }
        SettingsItem::ConsoleProfile => {
            let mut cfg = app.current_runtime_draft();
            cfg.console = if app.active_version().entry.is_sant_vi_next() {
                "series-x".into()
            } else { app.active_version().entry.console.clone() };
            app.set_runtime_draft(cfg);
        }
        SettingsItem::OfficialBudgetToggle | SettingsItem::OfficialFpsToggle => {
            let mut cfg = app.current_runtime_draft();
            let default = app.active_version().entry.official;
            match item {
                SettingsItem::OfficialBudgetToggle => cfg.official_budget = default,
                _ => cfg.official_fps = default,
            }
            app.set_runtime_draft(cfg);
        }
        SettingsItem::PromptStylePref => {
            app.input.preference = PromptPreference::Auto;
            app.save_ui_prefs();
        }
        SettingsItem::ReducedMotionToggle => {
            app.motion.reduced = !crate::os_animations_enabled();
            app.save_ui_prefs();
        }
        _ => {}
    }
}

fn render_next_editor(ui: &mut Ui, app: &mut LauncherApp) {
    let mut cfg = app.current_runtime_draft();
    let mut changed = false;
    gta_section_header(ui, "POOL PERSONALIZADO", 20.0);
    ui.horizontal(|ui| {
        ui.label("Streaming (MiB)");
        changed |= ui.add(TextEdit::singleline(&mut cfg.budget).desired_width(105.0)).changed();
        if ui.button("Automático").clicked() { cfg.budget = "default".into(); changed = true; }
        if ui.button("2800 MiB").clicked() { cfg.budget = "2800".into(); changed = true; }
    });
    gta_section_header(ui, "VARIÁVEIS DA NEXT", 20.0);
    ui.label("Salve para aplicar na próxima abertura. Altere apenas valores que conhece.");
    let saved = &app.active_version().entry.ambiente;
    for (key, value) in cfg.vars.iter_mut().filter(|(k, _)| crate::core::next::tuning_key(k)) {
        ui.push_id(key, |ui| ui.horizontal(|ui| {
            changed |= ui.add(TextEdit::singleline(value).desired_width(90.0)).changed();
            ui.label(key.as_str());
            if let Some(previous) = saved.get(key) && value != previous && ui.button("Desfazer").clicked() {
                value.clone_from(previous);
                changed = true;
            }
        }));
    }
    if changed {
        app.vars_editor_text = crate::core::launcher::format_vars(&cfg.vars);
        app.vars_editor_error = None;
        app.set_runtime_draft(cfg);
    }
}

fn render_runtime_env_editor(ui: &mut Ui, app: &mut LauncherApp) {
    gta_section_header(ui, "CACHE PRÓPRIO E VARIÁVEIS LARP_* / VKD3D_*", 20.0);
    let mut cfg = app.current_runtime_draft();
    ui.label(
        egui::RichText::new("LARP_CACHE_DIR (vazio usa o cache compartilhado da instância)")
            .font(font_body(13.0))
            .color(TEXT_MUTED),
    );
    let cache_path = ui.add_sized(
            [ui.available_width(), 32.0],
            TextEdit::singleline(&mut cfg.cache).hint_text("Vazio = cache compartilhado CNF-v1.2.4\\Larp-teste\\cache"),
        );
    if cache_path.has_focus() { crate::ui::help::focus(ui.ctx(), "Pasta de cache personalizada"); }
    crate::ui::help::tooltip(cache_path.clone(), "Pasta de cache personalizada");
    if cache_path.changed() {
        app.set_runtime_draft(cfg);
    }
    ui.add_space(10.0);
    ui.label(
        egui::RichText::new("Variáveis de ambiente (uma por linha: LARP_NOME=valor ou VKD3D_NOME=valor)")
            .font(font_body(13.0))
            .color(TEXT_MUTED),
    );
    let vars = ui.add_sized(
        [ui.available_width(), 168.0],
        TextEdit::multiline(&mut app.vars_editor_text)
            .font(egui::TextStyle::Monospace)
            .code_editor(),
    );
    if vars.has_focus() { crate::ui::help::focus(ui.ctx(), "Variáveis do runtime"); }
    crate::ui::help::tooltip(vars.clone(), "Variáveis do runtime");
    if vars.changed() {
        app.sync_vars_from_editor();
    }
    if let Some(error) = &app.vars_editor_error {
        ui.colored_label(STATE_ERR, error);
    }
    ui.add_space(6.0);
    let inv = app.draft_manifest_invalidation();
    if !inv.is_empty() {
        gta_notice_strip(
            ui,
            STATE_WARN,
            "ESTA ALTERAÇÃO INVALIDA O MANIFESTO QUENTE",
            &format!(
                "Afeta a identidade VICMAN01: {}. Será necessário reaquecer (jogar-ciclo1.ps1 -Modo preload).",
                inv.join("; ")
            ),
        );
    }
}

fn render_item_description_pane(ui: &mut Ui, app: &mut LauncherApp, item: &SettingsItem) {
    match item {
        SettingsItem::Ini(def) if def.key == "upscaler" => {
            gta_description_header(ui, "Upscaler", None);
            ui.label(choice_label(def, app.ini_draft_value(def.key)));
            ui.colored_label(TEXT_SECONDARY, if app.active_version().entry.is_sant_vi_next() {
                "DLSS e XeSS-SR podem ser combinados com Intel XeFG. Ray Reconstruction exige DLSS."
            } else { "Amplia a imagem. Para ANR ou Streamline, use Gerador de quadros." });
            ui.colored_label(TEXT_MUTED, game_impact(def.key));
            let xess_help = ui.colored_label(TEXT_MUTED, "XeSS-SR amplia a imagem. XeSS-FG fica em Gerador de quadros.");
            crate::ui::help::tooltip(xess_help, "Intel XeSS");
            ui.add_space(8.0);
            egui::CollapsingHeader::new("Ver opções de upscaler").default_open(true).id_salt("upscaler_choices").show(ui, |ui| {
                for (key, label) in std::iter::once(("default", "Automático")).chain(
                    def.choices.iter().filter(|c| matches!(c.value, "off" | "dlss" | "xess")).map(|choice| (choice.value, choice.label))
                ) {
                    if key == "default" && !allow_default(app, def.key) { continue; }
                    let reason = app.upscaler_support(key).reason();
                    let row = gta_action_row(ui, Id::new(("upscaler_choice", key)), label,
                        "", None,
                        app.ini_draft_value(def.key) == key, reason.is_none() && !app.is_busy(), &app.motion);
                    if let Some(reason) = reason { ui.colored_label(STATE_WARN, reason); }
                    let row = if key == "xess" { row.with_help("Intel XeSS", false) } else { row };
                    if row.clicked { app.set_ini_draft(def.key, key.into()); }
                }
            });
        }
        SettingsItem::Ini(def) if def.key == "frame_generation" => {
            gta_description_header(ui, def.label, None);
            ui.label(app.current_fg_summary());
            if let Some(reason) = app.multiplier_support(app.frame_multiplier()).reason() {
                ui.colored_label(STATE_WARN, reason);
            }
            ui.label(if app.fg_uses_build_ini() { "Este ajuste é salvo nesta versão." }
                else { "A preferência do perfil é aplicada ao confirmar a partida." });
            if matches!(app.frame_generator_choice(), "dlss" | "uniforme" | "streamline") {
                ui.colored_label(TEXT_MUTED, "O limite final é informado pelo driver e pelo SDK durante a execução.");
            }
            let choices: Vec<_> = frame_multipliers(app).collect();
            for value in choices {
                let row = gta_action_row(ui, Id::new(("fg_mult", value)),
                    &choice_label(def, value).replace('x', "×"), "", None,
                    app.frame_multiplier() == value, !app.is_busy(), &app.motion);
                if row.clicked {
                    app.select_frame_multiplier(value);
                }
            }
        }
        SettingsItem::Ini(def) => {
            gta_description_header(ui, def.label, None);
            let summary = if def.key == "frame_warp" { def.about.to_owned() } else {
                def.about.split_once(". ").map_or_else(|| def.about.to_owned(), |(intro, _)| format!("{intro}."))
            };
            ui.label(summary);
            ui.colored_label(TEXT_SECONDARY, game_impact(def.key));
            let build = app.snap.capabilities.build(&app.active_version().entry.commit);
            if def.no_reader {
                ui.colored_label(STATE_WARN, "Somente consulta. Nenhum leitor identificado no catálogo de origem.");
                return;
            }
            if matches!(def.key, "frame_warp" | "ray_reconstruction") {
                if let Some(reason) = app.next_support(def.key, "on").reason() {
                    ui.colored_label(STATE_WARN, reason);
                }
            } else if crate::core::capabilities::PROFILE_FIELDS.contains(&def.key) {
                let status = crate::core::capabilities::field_support(build, def.key, app.ini_draft_value(def.key));
                if let Some(reason) = status.reason() {
                    ui.colored_label(STATE_WARN, reason);
                }
            } else {
                ui.colored_label(TEXT_SECONDARY, "Suporte por build fora da matriz de capacidades.");
            }
            if def.section == SettingSection::Untested {
                ui.colored_label(STATE_WARN, "Experimental · efeito em jogo desconhecido nesta build.");
            }
            let timing = if def.key == "resolution" {
                "Feche o jogo e reabra pelo lançador para aplicar.".to_owned()
            } else {
                format!("Catálogo de origem · {}", def.when.detail())
            };
            ui.colored_label(TEXT_SECONDARY, timing);
            if def.key == "resolution"
                && let Some(boot) = app.fork_boot_resolution(app.ini_saved_value("resolution"))
            {
                ui.label(format!("Próxima partida: {boot}"));
                crate::ui::help::focus(ui.ctx(), "Resolução dos forks");
            }
            ui.add_space(8.0);
            egui::CollapsingHeader::new("Mais sobre este ajuste").id_salt(def.key).show(ui, |ui| {
                if matches!(def.key, "resolution" | "upscaler_mode" | "frame_generation" | "frame_rate") {
                    render_display_scaling_preview(ui, app);
                }
                ui.label(def.about);
                gta_kv_line(ui, "Valor salvo", &choice_label(def, app.ini_saved_value(def.key)), TEXT_PRIMARY);
                gta_kv_line(ui, "Padrão", def.default_label, TEXT_SECONDARY);
                if let Some(env) = def.env
                    && let Some(value) = app.active_version().effective_env.get(env)
                {
                    ui.colored_label(STATE_WARN, format!("Valor aplicado pela versão: {env}={value}"));
                }
            });
        }
        SettingsItem::ConsoleProfile => {
            gta_description_header(ui, "Perfil de console", None);
            ui.label(console_label(&app.active_console));
            ui.colored_label(TEXT_SECONDARY, "Muda o console que o jogo enxerga. Vale na próxima abertura.");
            setting_help(ui, item.title());
        }
        SettingsItem::FrameGenerator => {
            gta_description_header(ui, "Gerador de quadros", None);
            let choice = app.frame_generator_choice();
            let (key, name, description) = generator_description(app, choice);
            let name = generator_name(app, key, name);
            ui.label(egui::RichText::new(name).font(font_body_med(16.0)).color(TEXT_PRIMARY));
            let detail = app.generator_support(choice).reason().unwrap_or(description);
            ui.label(egui::RichText::new(detail).font(font_body(14.0)).color(TEXT_SECONDARY));
            ui.add_space(6.0);
            if key.starts_with("xefg") {
                crate::ui::help::focus(ui.ctx(), "Intel XeFG");
                ui.label("Geração de quadros mostra os multiplicadores disponíveis nesta build.");
            } else {
                ui.label(egui::RichText::new("Ajuste o multiplicador em Geração de quadros.").font(font_body(13.0)).color(TEXT_MUTED));
            }
            app.xefg_download_ui(ui);
            ui.add_space(12.0);
            let list = egui::CollapsingHeader::new("Ver todos os geradores")
                .id_salt(("all_frame_generators", &app.active_version().entry.id))
                .default_open(true)
                .open(app.capture.as_ref().filter(|capture| capture.step == 24).map(|_| true))
                .show(ui, |ui| {
                    for (choice, label, _) in profile_generators(app) {
                        let reason = app.generator_support(choice).reason();
                        let row = gta_action_row(ui, Id::new(("fg_choice", choice)),
                            generator_name(app, choice, label), "", None,
                            app.frame_generator_choice() == choice, reason.is_none() && !app.is_busy(), &app.motion);
                        if let Some(reason) = reason {
                            ui.colored_label(STATE_WARN, reason);
                        }
                        let row = if choice.starts_with("xefg") { row.with_help("Intel XeFG", false) } else { row };
                        if row.clicked {
                            app.select_frame_generator(choice);
                        }
                    }
                });
            crate::ui::help::tooltip(list.header_response, "Ver todos os geradores");
        }
        SettingsItem::FpsCapEnv => {
            gta_description_header(ui, "Limite de FPS do runtime", None);
            ui.label(format!("{} FPS", app.current_fps_cap()));
            ui.colored_label(TEXT_SECONDARY, "Limita os quadros renderizados pelo jogo. Vale na próxima abertura.");
            setting_help(ui, item.title());
        }
        SettingsItem::StreamBudget => {
            gta_description_header(ui, "Pool de streaming", None);
            ui.label(pool_label(&app.current_runtime_draft().budget));
            ui.colored_label(TEXT_SECONDARY, "Limita a memória para texturas e geometria durante a partida.");
            setting_help(ui, item.title());
        }
        SettingsItem::OfficialBudgetToggle
        | SettingsItem::OfficialFpsToggle
        | SettingsItem::RestoreCiclo1Env => {
            gta_description_header(ui, item.title(), None);
            ui.colored_label(TEXT_SECONDARY, "Use este ajuste para reproduzir a configuração oficial.");
            setting_help(ui, item.title());
        }
        SettingsItem::PromptStylePref | SettingsItem::ReducedMotionToggle => {
            gta_description_header(ui, item.title(), None);
            ui.colored_label(TEXT_SECONDARY, "Vale apenas para a interface do lançador.");
            setting_help(ui, item.title());
        }
    }
}

fn setting_help(ui: &mut Ui, label: &str) {
    ui.add_space(8.0);
    egui::CollapsingHeader::new("O que isso faz?").id_salt(label)
        .show(ui, |ui| crate::ui::help::explain(ui, label));
}

/// Caixa visual mostrando saída e renderização interna do upscaler (ex.: 1280×720 → 1920×1080).
fn game_impact(key: &str) -> &'static str {
    match key {
        "resolution" | "upscaler" | "upscaler_mode" | "scaling_mode" =>
            "FPS e qualidade: resolução interna maior tende a melhorar a nitidez e a exigir mais da GPU.",
        "frame_generation" =>
            "FPS e qualidade: pode aumentar os quadros exibidos, com custo de GPU, latência e possíveis artefatos.",
        "texture_detail" =>
            "FPS e qualidade: texturas mais detalhadas usam mais VRAM. Com pouca folga, podem aumentar travadas.",
        "reflex" =>
            "Peso: prioriza latência de entrada. O Boost pode elevar consumo. A nitidez da imagem não muda.",
        "ray_tracing" | "ray_reconstruction" | "global_illumination_quality" | "reflection_quality" =>
            "FPS e qualidade: iluminação e reflexos mais complexos podem exigir mais GPU. O efeito depende da versão e da cena.",
        "upscaler_sharpening" | "exposure" | "gamma" | "brightness" =>
            "Peso: muda a aparência. O impacto em FPS não foi medido nesta versão.",
        _ => "Peso em FPS e qualidade: sem medição específica para esta opção.",
    }
}

fn render_display_scaling_preview(ui: &mut Ui, app: &LauncherApp) {
    let out = app.ini_draft_value("resolution");
    let up = app.ini_draft_value("upscaler");
    let mode = app.ini_draft_value("upscaler_mode");
    let Some((rw, rh)) = upscaler_render_size(out, up, mode) else { return; };
    let Some((ow, oh)) = out.split_once('x')
        .and_then(|(a, b)| Some((a.parse::<u32>().ok()?, b.parse::<u32>().ok()?))) else { return; };
    let ratio = (rw as f32 / ow.max(1) as f32).clamp(0.30, 1.0);

    gta_preview_box(ui, 152.0, |p, r| {
        // Quadro externo = Saída (Swap chain)
        let outer = Rect::from_center_size(
            pos2(r.center().x, r.center().y - 6.0),
            vec2((r.width() * 0.62).min(240.0), 104.0),
        );
        p.rect(
            outer,
            0.0,
            Color32::from_rgba_unmultiplied(255, 255, 255, 16),
            Stroke::new(1.5_f32, TEXT_PRIMARY),
            egui::StrokeKind::Inside,
        );
        // Quadro interno = Renderização interna DLSS/FSR
        let inner_size = vec2(outer.width() * ratio, outer.height() * ratio);
        let inner = Rect::from_min_size(outer.min, inner_size);
        p.rect(
            inner,
            0.0,
            Color32::from_rgba_unmultiplied(242, 123, 180, 68),
            Stroke::new(1.5_f32, VICE_PINK),
            egui::StrokeKind::Inside,
        );
        p.text(
            inner.center(),
            Align2::CENTER_CENTER,
            format!("RENDER\n{rw}×{rh}"),
            font_cond_bold(14.5),
            TEXT_PRIMARY,
        );
        p.text(
            pos2(outer.right() - 6.0, outer.bottom() - 6.0),
            Align2::RIGHT_BOTTOM,
            format!("SAÍDA {ow}×{oh}"),
            font_cond_semi(12.5),
            TEXT_SECONDARY,
        );
        p.text(
            pos2(r.center().x, r.bottom() - 12.0),
            Align2::CENTER_CENTER,
            "ESTIMATIVA DE ESCALA",
            font_cond_semi(12.5),
            TEXT_MUTED,
        );
    });
}

/// Comandos do lançador e leitura ao vivo do controle conectado.
fn render_controller_preview_pane(ui: &mut Ui, app: &LauncherApp) {
    let pad = app.input.pad_snapshot();
    gta_description_header(ui, if pad.connected { pad.kind.label() } else { "Controle" }, None);
    let width = ui.available_width();
    let height = (width * 0.60).min(ui.ctx().screen_rect().height() * 0.50);
    let (rect, _) = ui.allocate_exact_size(vec2(width, height), egui::Sense::hover());
    paint_ds4_diagram(ui.ctx(), ui.painter(), rect, &pad);
}
#[cfg(test)]
mod organization_tests {
    use super::*;
    use crate::core::{launcher::WorkspacePaths, settings_schema::IniFile};
    use egui::{Context, RawInput, Shape};
    use std::fs;

    fn frame(ctx: &Context, app: &mut LauncherApp, width: f32, height: f32, actions: &[NavAction]) -> egui::FullOutput {
        ctx.run(RawInput {
            screen_rect: Some(Rect::from_min_size(pos2(0.0, 0.0), vec2(width, height))),
            ..Default::default()
        }, |ctx| { egui::CentralPanel::default().show(ctx, |ui| render(app, ui, actions)); })
    }

    #[test]
    fn every_catalog_setting_has_one_entry_and_last_tab_is_visible() {
        let paths = WorkspacePaths::discover().expect("execute a partir do checkout do Sant Launcher");
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        // Check the final tab geometry independently of the user's saved animation preference.
        app.motion.reduced = true;
        let ctx = Context::default();
        install_theme(&ctx);
        for version in 0..app.snap.versions.len() {
            app.select_version(version);
            let mut counts = std::collections::BTreeMap::new();
            for tab in 0..=TECHNICAL {
                app.settings_tab = tab;
                let items = build_items_for_tab(&app);
                let name = TABS.get(tab).copied().unwrap_or("Ajustes técnicos");
                println!("{} / {name} / {} opções", app.active_version().entry.id, items.len());
                if version == 0 {
                    for item in &items {
                        print!("  {} / {}", item.placement().2, item.title());
                        if let SettingsItem::Ini(def) = item {
                            print!(" / {}", def.key);
                            if def.no_reader { print!(" / somente consulta"); }
                            if def.section == SettingSection::Untested { print!(" / efeito desconhecido"); }
                        }
                        println!();
                    }
                }
                for item in items {
                    let key = match item {
                        SettingsItem::Ini(def) => def.key,
                        SettingsItem::FrameGenerator => "frame_generator",
                        _ => continue,
                    };
                    *counts.entry(key).or_insert(0) += 1;
                }
            }
            for def in crate::core::settings_schema::NEXT_SETTINGS {
                assert_eq!(counts.get(def.key).copied().unwrap_or(0), usize::from(app.active_version().entry.is_sant_vi_next()));
            }
            for def in SETTINGS {
                let expected = if def.section == SettingSection::CacheLayer && (app.active_version().entry.forks.is_some() || app.active_version().entry.is_sant_vi_next()) { 0 } else { 1 };
                assert_eq!(counts.get(def.key).copied().unwrap_or(0), expected, "{} / {}", app.active_version().entry.id, def.key);
            }
        }

        for (width, height) in [(1440.0, 810.0), (1280.0, 720.0), (920.0, 580.0)] {
            app.settings_tab = DISPLAY;
            app.settings_row = 0;
            for expected in 1..TABS.len() {
                let _ = frame(&ctx, &mut app, width, height, &[NavAction::NextTab]);
                assert_eq!(app.settings_tab, expected);
            }
            let output = frame(&ctx, &mut app, width, height, &[]);
            assert!(output.shapes.iter().any(|shape| {
                matches!(&shape.shape, Shape::Text(text)
                    if text.galley.job.text == "ÁGUA E VOLUMÉTRICOS"
                    && shape.clip_rect.contains_rect(Rect::from_min_size(text.pos, text.galley.size())))
            }), "aba final cortada em {width}×{height}");
            let rows = build_items_for_tab(&app).len();
            let _ = frame(&ctx, &mut app, width, height, &[NavAction::Up]);
            assert_eq!(app.settings_row, rows - 1);
            let _ = frame(&ctx, &mut app, width, height, &[NavAction::NextTab]);
            assert_eq!((app.settings_tab, app.settings_row), (DISPLAY, 0));
        }

        app.settings_search = "desired_fps".into();
        let rows = build_items_for_tab(&app);
        assert_eq!(rows.len(), 1);
        assert!(!rows[0].can_edit());
        activate_item(&mut app, &rows[0]);
        assert!(app.ini_drafts.is_empty());
    }

    #[test]
    #[ignore = "execute diretamente o binário de testes para usar a gravação real, que é bloqueada enquanto Cargo roda"]
    fn edits_survive_tab_changes_and_save_and_restore_on_an_isolated_ini() {
        let mut paths = WorkspacePaths::discover().expect("execute a partir do checkout do Sant Launcher");
        let root = std::env::temp_dir().join(format!("sant-launcher-configuracoes-{}", std::process::id()));
        fs::create_dir(&root).unwrap();
        for filename in ["versoes.json", "perfis.json", "capacidades-builds.json", "perfil-do-joao.json"] {
            let source = paths.launcher_root.join(filename);
            if source.is_file() { fs::copy(source, root.join(filename)).unwrap(); }
        }
        fs::copy(&paths.ini_path, root.join("settings.ini")).unwrap();
        paths.ini_path = root.join("settings.ini");
        paths.catalog_path = root.join("versoes.json");
        paths.profiles_path = root.join("perfis.json");
        paths.launcher_root = root.clone();
        paths.queue_dir = root.clone();
        let mut app = LauncherApp::from_paths(paths, None, true).unwrap();
        let ciclo1 = app.snap.versions.iter().position(|v| v.entry.id == "ciclo1").unwrap();
        app.select_version(ciclo1);
        let ctx = Context::default();
        install_theme(&ctx);
        app.settings_tab = DISPLAY;
        let items = build_items_for_tab(&app);
        app.settings_row = items.iter().position(|item| matches!(item, SettingsItem::Ini(def) if def.key == "gamma")).unwrap();
        let gamma = crate::core::settings_schema::find_setting("gamma").unwrap();
        let last = gamma.choices.last().unwrap().value;
        let action = if app.ini_saved_value("gamma") == last { NavAction::Left } else { NavAction::Right };
        let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[action]);
        let changed = app.ini_drafts.get("gamma").expect("novo valor em rascunho").clone();
        let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[NavAction::NextTab]);
        assert_eq!(app.ini_drafts.get("gamma"), Some(&changed));
        let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[NavAction::TriangleAction]);
        assert_eq!(IniFile::load(&app.paths.ini_path).unwrap().value_or_default("gamma"), changed, "{:?}", app.notice);

        app.settings_tab = DISPLAY;
        app.settings_row = items.iter().position(|item| matches!(item, SettingsItem::Ini(def) if def.key == "gamma")).unwrap();
        let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[NavAction::SquareAction, NavAction::TriangleAction]);
        assert_eq!(IniFile::load(&app.paths.ini_path).unwrap().value_or_default("gamma"), "default", "{:?}", app.notice);
        assert!(app.ini_drafts.is_empty());

        // Exercise the Next controls and runtime save against the copied catalog only.
        if let Some(idx) = app.snap.versions.iter().position(|v| v.entry.is_sant_vi_next()) {
            app.select_version(idx);
            assert_eq!(app.paths.catalog_path, root.join("versoes.json"));
            let before = app.active_version().entry.runtime_config();
            let other = if before.console == "series-x" { "series-s" } else { "series-x" };
            app.settings_tab = DISPLAY;
            let display = build_items_for_tab(&app);
            app.settings_row = display.iter().position(|i| matches!(i, SettingsItem::ConsoleProfile)).unwrap();
            let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[NavAction::Right]);
            assert_eq!(app.active_console, other);
            app.settings_tab = MEMORY;
            let memory = build_items_for_tab(&app);
            app.settings_row = memory.iter().position(|i| matches!(i, SettingsItem::StreamBudget)).unwrap();
            let _ = frame(&ctx, &mut app, 1280.0, 720.0, &[NavAction::Right]);
            let expected = app.current_runtime_draft();
            assert_ne!(expected.budget, before.budget);
            assert!(app.ini_drafts.is_empty());
            app.commit_unsaved(false, true);
            assert_eq!(app.active_version().entry.runtime_config(), expected, "{:?}", app.notice);
            app.set_runtime_draft(before.clone());
            app.commit_unsaved(false, true);
            assert_eq!(app.active_version().entry.runtime_config(), before, "{:?}", app.notice);
        }
    }
}
