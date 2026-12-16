//! Biblioteca de componentes visuais 1:1 do GTA VI (egui::Painter).
//!
//! Todos os elementos seguem as proporções, cores, transparências, tipografia e
//! interações observadas nas telas reais de Pause e Configurações do jogo.

use crate::input::PromptStyle;
use crate::ui::anim::MotionState;
use crate::ui::icons::{
    PauseIcon, PromptGlyph, paint_pause_icon, paint_prompt_glyph,
    paint_vi_monogram,
};
use crate::ui::theme::*;
use eframe::egui::{
    self, Align2, Color32, Context, CursorIcon, Id, LayerId, Mesh, Painter, Pos2, Rect, Response,
    Sense, Shape, Stroke, StrokeKind, Ui, pos2, vec2,
};

pub const ROW_HEIGHT: f32 = 45.0;

pub fn mods_status(ui: &mut Ui, mods: crate::core::model::NextMods) {
    use crate::core::model::NextMods;
    let active = mods == NextMods::Kerosene;
    let hint = if active { " · F8 abre o menu" } else { " · F8 inativo" };
    ui.label(egui::RichText::new(format!("Mods / Trainer: {}{hint}", mods.label()))
        .font(font_cond_bold(17.0)).color(if active { STATE_WARN } else { TEXT_PRIMARY }));
    ui.label(egui::RichText::new(NextMods::DIR).font(font_body(13.0)).color(TEXT_SECONDARY));
}

pub fn save_badge(ui: &mut Ui, profile: crate::core::model::NextSave) {
    let color = match profile {
        crate::core::model::NextSave::Personal => VICE_PINK,
        crate::core::model::NextSave::Test70 => STATE_WARN,
    };
    egui::Frame::NONE.fill(color).corner_radius(2).inner_margin(egui::Margin::symmetric(10, 3))
        .show(ui, |ui| {
            ui.label(egui::RichText::new(format!("Save: {}", profile.label()))
                .font(font_cond_bold(18.0)).color(TEXT_DARK));
        });
}

// ─── Fundos 1:1 ─────────────────────────────────────────────────────────────

fn paint_artwork(ctx: &Context, name: &'static str, bytes: &[u8], tint: Color32) {
    let id = Id::new(("launcher_artwork", name));
    let cached = ctx.data(|d| d.get_temp::<egui::TextureHandle>(id));
    let texture = cached.unwrap_or_else(|| {
        let image = image::load_from_memory(bytes).expect("arte embutida").into_rgb8();
        let size = [image.width() as usize, image.height() as usize];
        let handle = ctx.load_texture(name, egui::ColorImage::from_rgb(size, image.as_raw()), egui::TextureOptions::LINEAR);
        ctx.data_mut(|d| d.insert_temp(id, handle.clone()));
        handle
    });
    let rect = ctx.screen_rect();
    let ratio = rect.aspect_ratio() / texture.aspect_ratio();
    let uv = Rect::from_center_size(pos2(0.5, 0.5), vec2(ratio.min(1.0), ratio.recip().min(1.0)));
    ctx.layer_painter(LayerId::background()).image(texture.id(), rect, uv, tint);
}

pub fn paint_screen_backdrop(ctx: &Context, daytime: bool) {
    if daytime {
        paint_artwork(ctx, "day", include_bytes!("../../assets/day.jpg"), Color32::from_gray(176));
    } else {
        paint_artwork(ctx, "night", include_bytes!("../../assets/night.jpg"), Color32::from_gray(176));
    }
}

pub fn paint_pause_rail(ctx: &Context, rail_width: f32) {
    let rect = ctx.screen_rect();
    let painter = ctx.layer_painter(LayerId::background());

    // 2. Painel esquerdo do Menu de Pausa (dark slate sólido com gradiente vertical suave)
    let rail_rect = Rect::from_min_max(rect.min, pos2(rect.left() + rail_width, rect.bottom()));
    let mut lmesh = Mesh::default();
    lmesh.colored_vertex(rail_rect.left_top(), PAUSE_RAIL_TOP);
    lmesh.colored_vertex(rail_rect.right_top(), PAUSE_RAIL_TOP);
    lmesh.colored_vertex(rail_rect.left_bottom(), PAUSE_RAIL_BOT);
    lmesh.colored_vertex(rail_rect.right_bottom(), PAUSE_RAIL_BOT);
    lmesh.add_triangle(0, 1, 2);
    lmesh.add_triangle(1, 3, 2);
    painter.add(Shape::mesh(lmesh));

    // Transição quase imperceptível na borda direita do painel esquerdo
    painter.line_segment(
        [rail_rect.right_top(), rail_rect.right_bottom()],
        Stroke::new(1.0_f32, Color32::from_rgba_unmultiplied(255, 255, 255, 14)),
    );
}

// ─── Destaque de seleção 1:1 (Faixa branca com fade horizontal) ─────────────

/// Desenha o icônico destaque horizontal do GTA VI: branco sólido à esquerda esmaecendo
/// suavemente até translúcido à direita, sem bordas arredondadas.
pub fn paint_white_sweep(painter: &Painter, rect: Rect, strength: f32) {
    if strength <= 0.01 {
        return;
    }
    let s = strength.clamp(0.0, 1.0);
    let stops: [(f32, Color32); 4] = [
        (0.00, Color32::from_rgba_unmultiplied(252, 251, 254, (255.0 * s) as u8)),
        (0.46, Color32::from_rgba_unmultiplied(245, 243, 248, (248.0 * s) as u8)),
        (0.75, Color32::from_rgba_unmultiplied(212, 198, 218, (192.0 * s) as u8)),
        (1.00, Color32::from_rgba_unmultiplied(154, 128, 162, (112.0 * s) as u8)),
    ];
    let mut mesh = Mesh::default();
    for (frac, col) in stops {
        let x = rect.left() + rect.width() * frac;
        mesh.colored_vertex(pos2(x, rect.top()), col);
        mesh.colored_vertex(pos2(x, rect.bottom()), col);
    }
    for i in 0..3u32 {
        let p = i * 2;
        mesh.add_triangle(p, p + 2, p + 1);
        mesh.add_triangle(p + 2, p + 3, p + 1);
    }
    painter.add(Shape::mesh(mesh));
}

/// Versão suave de hover (antes de clicar/selecionar).
fn paint_hover_tint(painter: &Painter, rect: Rect, hover: f32) {
    if hover <= 0.01 {
        return;
    }
    painter.rect_filled(
        rect,
        0.0,
        Color32::from_rgba_unmultiplied(255, 255, 255, (24.0 * hover.clamp(0.0, 1.0)) as u8),
    );
}

// ─── Menu lateral do Pause ──────────────────────────────────────────────────

pub struct PauseNavItem {
    pub icon: PauseIcon,
    pub label: &'static str,
    pub badge: Option<&'static str>,
}

/// Desenha o cabeçalho VI + itens verticais do Pause Menu. Retorna o índice clicado (se houver).
pub fn gta_pause_sidebar(
    ui: &mut Ui,
    rail_rect: Rect,
    items: &[PauseNavItem],
    selected: usize,
    focus_in_rail: bool,
    build_stamp: &str,
    motion: &MotionState,
) -> (Option<usize>, Option<usize>) {
    let painter = ui.painter();
    paint_vi_monogram(
        painter,
        pos2(rail_rect.left() + 28.0, rail_rect.top() + 26.0),
        58.0,
        VI_OUTLINE_PINK,
    );

    let mut clicked = None;
    let mut hovered_idx = None;
    let list_top = rail_rect.top() + 122.0;
    let row_h = 50.0;
    let inset_x = 18.0;
    let row_w = rail_rect.width() - inset_x * 2.0;

    for (idx, item) in items.iter().enumerate() {
        let r = Rect::from_min_size(pos2(rail_rect.left() + inset_x, list_top + idx as f32 * row_h), vec2(row_w, row_h));
        let resp = ui.interact(r, Id::new(("pause_nav", idx)), Sense::click());
        let is_sel = idx == selected;
        let sel_anim = motion.animate_bool(
            ui.ctx(),
            Id::new(("pause_nav_sel", idx)),
            is_sel,
            0.13,
        );
        let hov_anim = motion.animate_bool(
            ui.ctx(),
            Id::new(("pause_nav_hov", idx)),
            resp.hovered() && !is_sel,
            0.10,
        );

        let sweep_strength = if focus_in_rail { sel_anim } else { sel_anim * 0.45 };
        paint_white_sweep(ui.painter(), r, sweep_strength);
        paint_hover_tint(ui.painter(), r, hov_anim);

        let fg = if is_sel && focus_in_rail {
            TEXT_DARK
        } else {
            TEXT_PRIMARY
        };
        paint_pause_icon(
            ui.painter(),
            pos2(r.left() + 20.0, r.center().y),
            18.5,
            item.icon,
            fg,
        );
        ui.painter().text(
            pos2(r.left() + 42.0, r.center().y),
            Align2::LEFT_CENTER,
            item.label,
            font_body_med(16.5),
            fg,
        );

        if let Some(badge) = item.badge {
            ui.painter().text(
                pos2(r.right() - 10.0, r.center().y),
                Align2::RIGHT_CENTER,
                badge,
                font_cond_bold(12.5),
                if is_sel && focus_in_rail {
                    Color32::from_rgb(0x64, 0x1E, 0x48)
                } else {
                    VICE_PINK
                },
            );
        }

        if resp.hovered() {
            hovered_idx = Some(idx);
            ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
        }
        if resp.clicked() { clicked = Some(idx); }
        if is_sel && focus_in_rail { crate::ui::help::focus(ui.ctx(), item.label); }
        crate::ui::help::tooltip(resp, item.label);
    }

    // Estampa discreta de build no rodapé esquerdo (como "Build 930.0+18.033" no menu Game do GTA VI)
    ui.painter().text(
        pos2(rail_rect.left() + 22.0, rail_rect.bottom() - 22.0),
        Align2::LEFT_CENTER,
        build_stamp,
        font_body(12.0),
        Color32::from_rgba_unmultiplied(195, 186, 210, 145),
    );

    (clicked, hovered_idx)
}

// ─── Cabeçalho + Barra de Abas (1:1 com SETTINGS do GTA VI) ─────────────────

/// Desenha o título condensado em caixa alta e a barra de abas retangular com L1/R1 (ou Q/E).
/// Retorna o índice da aba clicada, se houver.
pub fn gta_top_header(
    ui: &mut Ui,
    screen: Rect,
    title: &str,
    tabs: &[&str],
    active_tab: usize,
    style: PromptStyle,
    right_badge: Option<(&str, Color32)>,
) -> Option<usize> {
    let left = screen.left() + 24.0;
    let top = screen.top() + 18.0;

    // Título principal ("CONFIGURAÇÕES", "VERSÕES", etc.)
    ui.painter().text(
        pos2(left, top),
        Align2::LEFT_TOP,
        title.to_uppercase(),
        font_cond_bold(26.0),
        TEXT_PRIMARY,
    );

    // Indicador discreto à direita (ex.: status do runtime/fila)
    if let Some((txt, col)) = right_badge {
        let p = pos2(screen.right() - 28.0, top + 12.0);
        ui.painter().text(p, Align2::RIGHT_CENTER, txt, font_cond_semi(14.0), col);
        let galley = ui
            .painter()
            .layout_no_wrap(txt.to_owned(), font_cond_semi(14.0), col);
        ui.painter().circle_filled(
            pos2(p.x - galley.size().x - 10.0, p.y),
            3.5,
            col,
        );
    }

    if tabs.is_empty() {
        return None;
    }

    let mut clicked = None;
    let tab_y = top + 36.0;
    let tab_h = 25.0;
    let mut x = left;

    // Badge L1 / Q
    let l1_w = paint_prompt_glyph(
        ui.painter(),
        pos2(x + 13.0, tab_y + tab_h * 0.5),
        PromptGlyph::L1,
        style,
        true,
    );
    let l1_rect = Rect::from_min_size(pos2(x, tab_y), vec2(l1_w.max(26.0), tab_h));
    let previous = ui.interact(l1_rect, Id::new(("tab_l1", title)), Sense::click());
    if previous.clicked() {
        clicked = Some(if active_tab == 0 { tabs.len() - 1 } else { active_tab - 1 });
    }
    crate::ui::help::tooltip(previous, "Trocar aba");
    x += l1_w.max(26.0) + 10.0;

    for (idx, &label) in tabs.iter().enumerate() {
        let upper = label.to_uppercase();
        let font = if idx == active_tab {
            font_cond_bold(15.0)
        } else {
            font_cond_semi(15.0)
        };
        let galley = ui.painter().layout_no_wrap(upper.clone(), font.clone(), TEXT_PRIMARY);
        let w = galley.size().x + 24.0;
        let rect = Rect::from_min_size(pos2(x, tab_y), vec2(w, tab_h));
        let resp = ui.interact(rect, Id::new(("top_tab", title, idx)), Sense::click());

        let bg = if idx == active_tab {
            TAB_ACTIVE_BG
        } else if resp.hovered() {
            TAB_HOVER_BG
        } else {
            TAB_INACTIVE_BG
        };
        let fg = if idx == active_tab {
            TEXT_DARK
        } else {
            TEXT_PRIMARY
        };

        // Retângulo afiado 1:1 com `DISPLAY` / `CONTROL SCHEME` do GTA VI
        ui.painter().rect_filled(rect, 0.5, bg);
        ui.painter()
            .text(rect.center(), Align2::CENTER_CENTER, upper, font, fg);

        if resp.hovered() {
            ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
        }
        if resp.clicked() {
            clicked = Some(idx);
        }
        crate::ui::help::tooltip(resp, label);
        x += w + 4.0;
    }

    // Badge R1 / E
    let r1_w = paint_prompt_glyph(
        ui.painter(),
        pos2(x + 16.0, tab_y + tab_h * 0.5),
        PromptGlyph::R1,
        style,
        true,
    );
    let r1_rect = Rect::from_min_size(pos2(x + 3.0, tab_y), vec2(r1_w.max(26.0), tab_h));
    let next = ui.interact(r1_rect, Id::new(("tab_r1", title)), Sense::click());
    if next.clicked() {
        clicked = Some((active_tab + 1) % tabs.len());
    }
    crate::ui::help::tooltip(next, "Trocar aba");

    clicked
}

// ─── Subcabeçalho de seção dentro da lista ──────────────────────────────────

fn option_font(ui: &Ui, fallback: egui::FontId) -> egui::FontId {
    ui.style().override_font_id.clone().unwrap_or(fallback)
}

pub(super) fn option_height(ui: &Ui) -> f32 {
    ui.style().override_font_id.as_ref().map_or(ROW_HEIGHT, |font| font.size * 2.15)
}

pub fn gta_section_header(ui: &mut Ui, title: &str, top_space: f32) {
    if top_space > 0.0 {
        ui.add_space(top_space);
    }
    let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), option_height(ui) * 0.81), Sense::hover());
    ui.painter().text(
        pos2(rect.left(), rect.center().y),
        Align2::LEFT_CENTER,
        title.to_uppercase(),
        font_cond_semi(option_height(ui) * 0.49),
        TEXT_PRIMARY,
    );
}

// ─── Linhas de opção 1:1 (Stepper, Slider, Toggle, Radio, Action) ───────────

#[derive(Default, Debug)]
pub struct RowInteraction {
    pub clicked: bool,
    pub hovered: bool,
    pub delta: i32,
    pub slider_value: Option<f32>,
    pub toggled: bool,
    response: Option<Response>,
}

impl RowInteraction {
    pub fn with_help(mut self, topic: &str, selected: bool) -> Self {
        if let Some(response) = self.response.take() {
            if selected {
                crate::ui::help::focus(&response.ctx, topic);
            }
            crate::ui::help::tooltip(response, topic);
        }
        self
    }
}

fn begin_option_row_width(
    ui: &mut Ui,
    id: Id,
    label: &str,
    selected: bool,
    modified: bool,
    motion: &MotionState,
    right_reserve: f32,
) -> (Rect, Response, bool) {
    let (rect, resp) = ui.allocate_exact_size(vec2(ui.available_width(), option_height(ui)), Sense::click());
    let sel_t = motion.animate_bool(ui.ctx(), id.with("sel"), selected, 0.12);
    let hov_t = motion.animate_bool(ui.ctx(), id.with("hov"), resp.hovered() && !selected, 0.09);

    if sel_t > 0.01 {
        let mut fill = Mesh::default();
        let opacity = (sel_t * 255.0) as u8;
        let left = Color32::from_rgba_unmultiplied(250, 248, 250, opacity);
        let right = Color32::from_rgba_unmultiplied(200, 181, 202, opacity);
        for (point, color) in [
            (rect.left_top(), left), (rect.right_top(), right),
            (rect.left_bottom(), left), (rect.right_bottom(), right),
        ] {
            fill.colored_vertex(point, color);
        }
        fill.add_triangle(0, 1, 2);
        fill.add_triangle(1, 2, 3);
        ui.painter().add(Shape::mesh(fill));
    }
    paint_hover_tint(ui.painter(), rect, hov_t);

    // Divisória inferior fina 1px
    if sel_t < 0.5 {
        ui.painter().line_segment(
            [rect.left_bottom(), rect.right_bottom()],
            Stroke::new(1.0_f32, DIVIDER_LINE),
        );
    }

    let dark_fg = sel_t > 0.5;
    let label_col = if dark_fg { TEXT_DARK } else { TEXT_PRIMARY };

    // Pequeno ponto rosa se a opção foi modificada mas ainda não salva
    let mut text_x = rect.left() + 14.0;
    if modified {
        ui.painter().circle_filled(
            pos2(rect.left() + 7.0, rect.center().y),
            3.0,
            if dark_fg { VICE_MAGENTA } else { VICE_PINK },
        );
        text_x = rect.left() + 16.0;
    }

    let max_label_w = (rect.right() - right_reserve - text_x - 12.0).max(32.0);
    let font = option_font(ui, font_body(16.0));
    let wrapped = ui.painter().layout(label.to_owned(), font.clone(), label_col, max_label_w);
    if wrapped.size().y <= rect.height() - 5.0 {
        ui.painter().galley(
            pos2(text_x, rect.center().y - wrapped.size().y * 0.5), wrapped, label_col,
        );
    } else {
        paint_clipped_text(ui.painter(), pos2(text_x, rect.center().y), max_label_w, label, font, label_col);
    }

    if resp.hovered() {
        ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
    }
    if resp.clicked() { resp.surrender_focus(); }

    if selected { crate::ui::help::focus(ui.ctx(), label); }
    crate::ui::help::tooltip(resp.clone(), label);
    (rect, resp, dark_fg)
}

fn begin_option_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    selected: bool,
    modified: bool,
    motion: &MotionState,
) -> (Rect, Response, bool) {
    begin_option_row_width(ui, id, label, selected, modified, motion, 180.0)
}

/// Linha com seletor `Valor   i / N   <  >` (idêntica a "Blood & Gore Intensity" e "Flashbang").
pub fn gta_stepper_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    value_text: &str,
    index_1based: usize,
    total: usize,
    selected: bool,
    modified: bool,
    motion: &MotionState,
) -> RowInteraction {
    let val_w = ui
        .painter()
        .layout_no_wrap(value_text.to_owned(), option_font(ui, font_body_med(15.0)), TEXT_PRIMARY)
        .size()
        .x;
    let counter = if index_1based == 0 && total > 0 {
        Some(format!("— / {total}"))
    } else if total > 1 {
        Some(format!("{index_1based} / {total}"))
    } else {
        None
    };
    let count_w = counter.as_ref().map_or(0.0, |text| {
        ui.painter().layout_no_wrap(text.clone(), option_font(ui, font_body(13.5)), TEXT_MUTED).size().x + 14.0
    });
    let right_reserve = 14.0 + 46.0 + 12.0 + count_w + val_w + 10.0;
    let (rect, resp, dark_fg) =
        begin_option_row_width(ui, id, label, selected, modified, motion, right_reserve);
    let mut out = RowInteraction {
        clicked: resp.clicked(),
        hovered: resp.hovered(),
        ..Default::default()
    };

    let right_fg = if dark_fg { TEXT_DARK } else { TEXT_PRIMARY };
    let muted_fg = if dark_fg { TEXT_DARK_MUTED } else { TEXT_MUTED };

    // Áreas clicáveis das setas < e >
    let right_x = rect.right() - 14.0;
    let r_arrow_rect = Rect::from_center_size(pos2(right_x - 6.0, rect.center().y), vec2(22.0, rect.height()));
    let l_arrow_rect = Rect::from_center_size(pos2(right_x - 28.0, rect.center().y), vec2(22.0, rect.height()));

    let l_resp = ui.interact(l_arrow_rect, id.with("prev"), Sense::click());
    let r_resp = ui.interact(r_arrow_rect, id.with("next"), Sense::click());

    if total > 0 && l_resp.clicked() {
        l_resp.surrender_focus();
        out.delta = -1;
        out.clicked = true;
    } else if total > 0 && r_resp.clicked() {
        r_resp.surrender_focus();
        out.delta = 1;
        out.clicked = true;
    }
    if l_resp.hovered() || r_resp.hovered() {
        ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
        out.hovered = true;
    }

    // Desenhar chevrons vetoriais crisp `<` e `>`
    let chevron = |center: Pos2, dir: f32, hovered: bool| {
        let col = if hovered {
            if dark_fg { VICE_MAGENTA } else { Color32::WHITE }
        } else {
            right_fg
        };
        let st = Stroke::new(1.7_f32, col);
        let dx = 4.2 * dir;
        let dy = 5.0;
        ui.painter().line_segment([pos2(center.x - dx, center.y - dy), pos2(center.x + dx, center.y)], st);
        ui.painter().line_segment([pos2(center.x + dx, center.y), pos2(center.x - dx, center.y + dy)], st);
    };
    chevron(l_arrow_rect.center(), -1.0, l_resp.hovered());
    chevron(r_arrow_rect.center(), 1.0, r_resp.hovered());

    // Contador `i / N`
    let counter_x = l_arrow_rect.left() - 12.0;
    if let Some(count_str) = counter {
        ui.painter().text(pos2(counter_x, rect.center().y), Align2::RIGHT_CENTER, count_str, option_font(ui, font_body(13.5)), muted_fg);
    }
    let cursor_x = counter_x - count_w;

    // Valor atual
    ui.painter().text(
        pos2(cursor_x, rect.center().y),
        Align2::RIGHT_CENTER,
        value_text,
        option_font(ui, font_body_med(15.0)),
        right_fg,
    );

    out
}

/// Linha com barra deslizante Rosa Vice + marcador vertical + valor (idêntica a "Awareness Effects Intensity").
pub fn gta_slider_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    value_text: &str,
    fraction: f32,
    selected: bool,
    modified: bool,
    motion: &MotionState,
) -> RowInteraction {
    let val_w = ui
        .painter()
        .layout_no_wrap(value_text.to_owned(), option_font(ui, font_body_med(15.0)), TEXT_PRIMARY)
        .size()
        .x
        .max(46.0);
    let track_w = 132.0_f32.min(ui.available_width() * 0.25).max(80.0);
    let right_reserve = 14.0 + val_w + 18.0 + track_w + 10.0;
    let (rect, resp, dark_fg) =
        begin_option_row_width(ui, id, label, selected, modified, motion, right_reserve);
    let mut out = RowInteraction {
        clicked: resp.clicked(),
        hovered: resp.hovered(),
        ..Default::default()
    };

    let right_fg = if dark_fg { TEXT_DARK } else { TEXT_PRIMARY };
    let val_x = rect.right() - 14.0;
    ui.painter().text(
        pos2(val_x, rect.center().y),
        Align2::RIGHT_CENTER,
        value_text,
        option_font(ui, font_body_med(15.0)),
        right_fg,
    );

    let track_h = 6.0;
    let track_right = val_x - val_w - 18.0;
    let track_rect = Rect::from_min_size(
        pos2(track_right - track_w, rect.center().y - track_h * 0.5),
        vec2(track_w, track_h),
    );
    let hit_rect = track_rect.expand2(vec2(6.0, 14.0));
    let s_resp = ui.interact(hit_rect, id.with("slider"), Sense::click_and_drag());
    if s_resp.clicked() || s_resp.dragged() {
        if let Some(pos) = s_resp.interact_pointer_pos() {
            let f = ((pos.x - track_rect.left()) / track_rect.width()).clamp(0.0, 1.0);
            s_resp.surrender_focus();
            out.slider_value = Some(f);
            out.clicked = true;
        }
    }
    if s_resp.hovered() {
        ui.ctx().set_cursor_icon(CursorIcon::ResizeHorizontal);
        out.hovered = true;
    }

    let anim_f = motion.animate_value(ui.ctx(), id.with("sval"), fraction.clamp(0.0, 1.0), 0.10);

    // Trilha vazia com contorno fino escuro (como na captura real)
    let empty_col = if dark_fg {
        SLIDER_TRACK_SELECTED
    } else {
        SLIDER_TRACK_EMPTY
    };
    ui.painter().rect(
        track_rect,
        0.5,
        empty_col,
        Stroke::new(1.0_f32, SLIDER_OUTLINE),
        StrokeKind::Outside,
    );

    // Preenchimento Rosa Vice
    let fill_w = track_rect.width() * anim_f;
    if fill_w > 0.5 {
        let fill_rect = Rect::from_min_size(track_rect.min, vec2(fill_w, track_rect.height()));
        ui.painter().rect_filled(fill_rect, 0.5, VICE_PINK_SLIDER);
    }

    // Marcador vertical característico do GTA VI
    let tick_x = track_rect.left() + fill_w;
    let tick_rect = Rect::from_center_size(pos2(tick_x, track_rect.center().y), vec2(4.0, 14.0));
    ui.painter().rect(
        tick_rect,
        0.5,
        if dark_fg { Color32::WHITE } else { VICE_PINK },
        Stroke::new(1.0_f32, SLIDER_OUTLINE),
        StrokeKind::Outside,
    );

    out
}

/// Linha com interruptor pill Rosa Vice / Cinza (idêntica a "Dismemberment" e "High Contrast Shaders").
pub fn gta_toggle_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    is_on: bool,
    status_text: &str,
    selected: bool,
    modified: bool,
    motion: &MotionState,
) -> RowInteraction {
    let status_width = ui.painter().layout_no_wrap(
        status_text.to_owned(), option_font(ui, font_body_med(15.0)), TEXT_PRIMARY,
    ).size().x;
    let (rect, resp, dark_fg) =
        begin_option_row_width(ui, id, label, selected, modified, motion, 68.0 + status_width);
    let mut out = RowInteraction {
        clicked: resp.clicked(),
        hovered: resp.hovered(),
        ..Default::default()
    };

    let pill_w = 40.0;
    let pill_h = 20.0;
    let pill_rect = Rect::from_min_size(
        pos2(rect.right() - 14.0 - pill_w, rect.center().y - pill_h * 0.5),
        vec2(pill_w, pill_h),
    );
    let pill_resp = ui.interact(pill_rect.expand(6.0), id.with("tog"), Sense::click());
    if pill_resp.clicked() {
        pill_resp.surrender_focus();
        out.toggled = true;
        out.clicked = true;
    }
    if pill_resp.hovered() {
        ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
        out.hovered = true;
    }

    let t = motion.animate_bool(ui.ctx(), id.with("on"), is_on, 0.13);
    let bg = lerp_color(TOGGLE_OFF_BG, VICE_PINK, t);
    let border = if is_on {
        Stroke::NONE
    } else {
        Stroke::new(1.3_f32, if dark_fg { Color32::from_rgb(0x4E, 0x42, 0x56) } else { TOGGLE_OFF_BORDER })
    };

    ui.painter().rect(pill_rect, pill_h * 0.5, bg, border, StrokeKind::Inside);

    let knob_r = 7.3;
    let knob_x = pill_rect.left() + 10.0 + (pill_rect.width() - 20.0) * t;
    ui.painter()
        .circle_filled(pos2(knob_x, pill_rect.center().y), knob_r, Color32::WHITE);

    let right_fg = if dark_fg { TEXT_DARK } else { TEXT_PRIMARY };
    ui.painter().text(
        pos2(pill_rect.left() - 14.0, rect.center().y),
        Align2::RIGHT_CENTER,
        status_text,
        option_font(ui, font_body_med(15.0)),
        right_fg,
    );

    out
}

/// Linha com indicador circular duplo e ponto rosa central (idêntica a Control Scheme Preview em `gamesgg_5.webp`).
pub fn gta_radio_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    right_hint: &str,
    is_active: bool,
    selected: bool,
    motion: &MotionState,
) -> RowInteraction {
    let (rect, resp, dark_fg) = begin_option_row(ui, id, label, selected, false, motion);
    let right_fg = if dark_fg { TEXT_DARK_MUTED } else { TEXT_SECONDARY };

    let radio_center = pos2(rect.right() - 22.0, rect.center().y);
    let outer_col = if is_active {
        if dark_fg { Color32::from_rgb(0x40, 0x26, 0x3D) } else { Color32::from_rgba_unmultiplied(255, 255, 255, 190) }
    } else if dark_fg {
        Color32::from_rgba_unmultiplied(70, 60, 80, 140)
    } else {
        Color32::from_rgba_unmultiplied(255, 255, 255, 90)
    };
    ui.painter()
        .circle_stroke(radio_center, 8.8, Stroke::new(1.3_f32, outer_col));
    if is_active {
        ui.painter().circle_filled(radio_center, 5.2, VICE_PINK);
    }

    if !right_hint.is_empty() {
        ui.painter().text(
            pos2(radio_center.x - 18.0, rect.center().y),
            Align2::RIGHT_CENTER,
            right_hint,
            font_cond_semi(13.5),
            right_fg,
        );
    }

    RowInteraction {
        clicked: resp.clicked(),
        hovered: resp.hovered(),
        response: Some(resp),
        ..Default::default()
    }
}

/// Linha de ação limpa (para listas de ações, sessões, backups ou menu rápido do Pause).
pub fn gta_action_row(
    ui: &mut Ui,
    id: Id,
    label: &str,
    right_text: &str,
    right_color: Option<Color32>,
    selected: bool,
    enabled: bool,
    motion: &MotionState,
) -> RowInteraction {
    let (rect, resp) = ui.allocate_exact_size(
        vec2(ui.available_width(), ROW_HEIGHT),
        if enabled { Sense::click() } else { Sense::hover() },
    );
    let sel_t = motion.animate_bool(ui.ctx(), id.with("sel"), selected, 0.12);
    let hov_t = motion.animate_bool(
        ui.ctx(),
        id.with("hov"),
        enabled && resp.hovered() && !selected,
        0.09,
    );

    paint_white_sweep(ui.painter(), rect, if enabled { sel_t } else { sel_t * 0.45 });
    paint_hover_tint(ui.painter(), rect, hov_t);

    if sel_t < 0.5 {
        ui.painter().line_segment(
            [rect.left_bottom(), rect.right_bottom()],
            Stroke::new(1.0_f32, DIVIDER_LINE),
        );
    }

    let on_light = sel_t > 0.5;
    let fg = if !enabled {
        if on_light {
            TEXT_DARK_MUTED
        } else {
            Color32::from_rgba_unmultiplied(220, 205, 225, 128)
        }
    } else if on_light {
        TEXT_DARK
    } else {
        TEXT_PRIMARY
    };

    paint_clipped_text(
        ui.painter(),
        pos2(rect.left() + 14.0, rect.center().y),
        if right_text.is_empty() { rect.width() - 28.0 } else { rect.width() * 0.62 },
        label,
        font_body_med(15.5),
        fg,
    );

    if !right_text.is_empty() {
        let rc = if !enabled {
            if on_light {
                TEXT_DARK_MUTED
            } else {
                Color32::from_rgba_unmultiplied(210, 190, 215, 128)
            }
        } else if on_light {
            right_color
                .map(|c| {
                    if c == STATE_ERR {
                        Color32::from_rgb(0x8C, 0x1D, 0x35)
                    } else if c == STATE_WARN {
                        Color32::from_rgb(0x7A, 0x45, 0x05)
                    } else if c == STATE_OK {
                        Color32::from_rgb(0x13, 0x5B, 0x3B)
                    } else {
                        TEXT_DARK_MUTED
                    }
                })
                .unwrap_or(TEXT_DARK_MUTED)
        } else {
            right_color.unwrap_or(TEXT_SECONDARY)
        };
        ui.painter().text(
            pos2(rect.right() - 14.0, rect.center().y),
            Align2::RIGHT_CENTER,
            right_text,
            font_cond_semi(14.0),
            rc,
        );
    }

    if enabled && resp.hovered() {
        ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
    }

    if selected { crate::ui::help::focus(ui.ctx(), label); }
    crate::ui::help::tooltip(resp.clone(), label);
    RowInteraction {
        clicked: enabled && resp.clicked(),
        hovered: resp.hovered(),
        response: Some(resp),
        ..Default::default()
    }
}

// ─── Painel de descrição à direita + Caixa visual escura ────────────────────

pub fn gta_description_header(ui: &mut Ui, title: &str, subtitle: Option<&str>) {
    ui.label(
        egui::RichText::new(title.to_uppercase())
            .font(font_cond_bold(21.0))
            .color(TEXT_PRIMARY),
    );
    if let Some(sub) = subtitle {
        ui.label(
            egui::RichText::new(sub)
                .font(font_mono(12.0))
                .color(VICE_PINK),
        );
    }
    let (r, _) = ui.allocate_exact_size(vec2(ui.available_width(), 8.0), Sense::hover());
    ui.painter().line_segment(
        [pos2(r.left(), r.center().y), pos2(r.right(), r.center().y)],
        Stroke::new(1.0_f32, DIVIDER_STRONG),
    );
    ui.add_space(6.0);
}

/// Caixa retangular roxo-escura `#3F244B` (exatamente como a caixa de High Contrast Shaders).
pub fn gta_preview_box(ui: &mut Ui, height: f32, paint: impl FnOnce(&Painter, Rect)) {
    let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), height), Sense::hover());
    ui.painter().rect(
        rect,
        1.0,
        PREVIEW_BOX_BG,
        Stroke::new(1.0_f32, PREVIEW_BOX_STROKE),
        StrokeKind::Inside,
    );
    paint(ui.painter(), rect);
}

pub fn gta_kv_line(ui: &mut Ui, key: &str, value: &str, value_color: Color32) {
    let (rect, _) = ui.allocate_exact_size(vec2(ui.available_width(), 26.0), Sense::hover());
    ui.painter().text(
        pos2(rect.left(), rect.center().y),
        Align2::LEFT_CENTER,
        key,
        font_body(13.5),
        TEXT_MUTED,
    );
    paint_clipped_text_right(
        ui.painter(),
        pos2(rect.right(), rect.center().y),
        rect.width() * 0.64,
        value,
        font_body_med(14.0),
        value_color,
    );
    ui.painter().line_segment(
        [rect.left_bottom(), rect.right_bottom()],
        Stroke::new(1.0_f32, Color32::from_rgba_unmultiplied(255, 255, 255, 22)),
    );
}

/// Aviso/feedback arquitetural sem cara de cartão web (faixa fina com barra lateral de 3px).
pub fn gta_notice_strip(ui: &mut Ui, accent: Color32, title: &str, body: &str) {
    let w = ui.available_width();
    let title_g = ui.painter().layout(title.to_owned(), font_cond_bold(14.5), accent, w - 24.0);
    let body_g = ui.painter().layout(body.to_owned(), font_body(13.5), TEXT_PRIMARY, w - 24.0);
    let h = (title_g.size().y + body_g.size().y + 20.0).max(46.0);
    let (rect, _) = ui.allocate_exact_size(vec2(w, h), Sense::hover());
    ui.painter().rect_filled(rect, 0.0, PREVIEW_BOX_BG);
    ui.painter().rect_filled(
        Rect::from_min_size(rect.min, vec2(3.0, rect.height())),
        0.0,
        accent,
    );
    ui.painter()
        .galley(pos2(rect.left() + 12.0, rect.top() + 8.0), title_g, accent);
    ui.painter().galley(
        pos2(rect.left() + 12.0, rect.top() + 10.0 + 18.0),
        body_g,
        TEXT_PRIMARY,
    );
}

// ─── Contador de lista (`12 / 12`) e Rodapé de botões 1:1 ───────────────────

pub fn paint_list_counter(painter: &Painter, pos: Pos2, current: usize, total: usize) {
    let cur = format!("{current}");
    let g1 = painter.layout_no_wrap(cur.clone(), font_body_med(13.5), TEXT_PRIMARY);
    painter.text(pos, Align2::LEFT_CENTER, cur, font_body_med(13.5), TEXT_PRIMARY);
    painter.text(
        pos2(pos.x + g1.size().x + 6.0, pos.y),
        Align2::LEFT_CENTER,
        format!("/  {total}"),
        font_body(13.5),
        TEXT_MUTED,
    );
}

pub struct FooterPrompt {
    pub label: &'static str,
    pub glyph: PromptGlyph,
    pub enabled: bool,
    pub id: &'static str,
}

/// Barra de dicas no canto inferior direito (1:1 com `RESTORE ALL △  RESTORE DEFAULT □  BACK ○`).
/// Também clicável com o mouse! Retorna o `id` do prompt clicado.
pub fn gta_footer_prompts(
    ui: &mut Ui,
    screen: Rect,
    prompts: &[FooterPrompt],
    style: PromptStyle,
) -> Option<&'static str> {
    let mut clicked = None;
    let y = screen.bottom() - 24.0;
    let mut x = screen.right() - 28.0;

    for prompt in prompts.iter().rev() {
        let alpha = if prompt.enabled { 255 } else { 105 };
        let col = Color32::from_rgba_unmultiplied(246, 242, 248, alpha);
        let text = prompt.label.to_uppercase();
        let font = font_cond_bold(15.0);
        let galley = ui.painter().layout_no_wrap(text.clone(), font.clone(), col);

        // Largura estimada do símbolo
        let glyph_w = match (style, prompt.glyph) {
            (PromptStyle::Keyboard, PromptGlyph::Confirm) => 48.0,
            (PromptStyle::Keyboard, PromptGlyph::Back) => 34.0,
            (PromptStyle::Keyboard, _) => 28.0,
            (PromptStyle::PlayStation | PromptStyle::Xbox, PromptGlyph::L1 | PromptGlyph::R1 | PromptGlyph::L2 | PromptGlyph::R2) => 26.0,
            _ => 20.0,
        };

        let total_w = galley.size().x + 8.0 + glyph_w;
        let hit = Rect::from_min_size(pos2(x - total_w - 6.0, y - 14.0), vec2(total_w + 12.0, 28.0));
        let resp = ui.interact(
            hit,
            Id::new(("footer_prompt", prompt.id)),
            if prompt.enabled { Sense::click() } else { Sense::hover() },
        );

        let gx = x - glyph_w * 0.5;
        let actual_gw = paint_prompt_glyph(ui.painter(), pos2(gx, y), prompt.glyph, style, prompt.enabled);
        ui.painter().text(
            pos2(x - actual_gw - 8.0, y),
            Align2::RIGHT_CENTER,
            text,
            font,
            if resp.hovered() && prompt.enabled {
                VICE_PINK
            } else {
                col
            },
        );

        if prompt.enabled && resp.hovered() {
            ui.ctx().set_cursor_icon(CursorIcon::PointingHand);
        }
        if prompt.enabled && resp.clicked() {
            clicked = Some(prompt.id);
        }

        crate::ui::help::tooltip(resp, prompt.label);
        x -= total_w + 22.0;
    }

    clicked
}

// ─── Auxiliares de texto truncado ───────────────────────────────────────────

pub fn paint_clipped_text(
    painter: &Painter,
    left_center: Pos2,
    max_width: f32,
    text: &str,
    font: egui::FontId,
    color: Color32,
) {
    let full = painter.layout_no_wrap(text.to_owned(), font.clone(), color);
    if full.size().x <= max_width {
        painter.galley(
            pos2(left_center.x, left_center.y - full.size().y * 0.5),
            full,
            color,
        );
        return;
    }
    let mut chars: Vec<char> = text.chars().collect();
    while chars.pop().is_some() {
        let s: String = chars.iter().collect::<String>() + "…";
        let g = painter.layout_no_wrap(s, font.clone(), color);
        if g.size().x <= max_width || chars.len() <= 3 {
            painter.galley(
                pos2(left_center.x, left_center.y - g.size().y * 0.5),
                g,
                color,
            );
            return;
        }
    }
}

pub fn paint_clipped_text_right(
    painter: &Painter,
    right_center: Pos2,
    max_width: f32,
    text: &str,
    font: egui::FontId,
    color: Color32,
) {
    let full = painter.layout_no_wrap(text.to_owned(), font.clone(), color);
    if full.size().x <= max_width {
        painter.galley(
            pos2(right_center.x - full.size().x, right_center.y - full.size().y * 0.5),
            full,
            color,
        );
        return;
    }
    let mut chars: Vec<char> = text.chars().collect();
    while chars.pop().is_some() {
        let s: String = chars.iter().collect::<String>() + "…";
        let g = painter.layout_no_wrap(s, font.clone(), color);
        if g.size().x <= max_width || chars.len() <= 3 {
            painter.galley(
                pos2(right_center.x - g.size().x, right_center.y - g.size().y * 0.5),
                g,
                color,
            );
            return;
        }
    }
}
