//! Ícones vetoriais puros (egui::Painter) 1:1 do GTA VI:
//! - Monograma vazado "VI" (Pause Menu topo esquerdo)
//! - Ícones monoline do menu lateral de Pause (Jogar, Versões, Perfis, Sessões, Saves/Cache, Configurações)
//! - Símbolos PlayStation / DualShock 4 (✕ ○ □ △ L1 R1 L2 R2 D-Pad Sticks) e teclas de PC
//! - Diagrama vetorial interativo do DualShock 4 (idêntico à tela Control Scheme do GTA VI)
//! - Silhuetas vetoriais procedurais das palmeiras de Leonida (sem nenhuma imagem estática ou IA)

use crate::input::PromptStyle;
use crate::input::gamepad::LivePadSnapshot;
use crate::ui::theme::*;
use eframe::egui::{
    Align2, Color32, ColorImage, Context, Painter, Pos2, Rect, Shape, Stroke, TextureHandle,
    TextureOptions, Vec2, pos2, vec2,
};
use std::cell::RefCell;

const DS4_WHITE_PNG: &[u8] = include_bytes!("../../assets/ds4_white.png");

thread_local! {
    static DS4_TEX: RefCell<Option<TextureHandle>> = const { RefCell::new(None) };
}

fn ds4_texture(ctx: &Context) -> Option<TextureHandle> {
    DS4_TEX.with(|slot| {
        if let Some(tex) = slot.borrow().as_ref() {
            return Some(tex.clone());
        }
        let img = image::load_from_memory(DS4_WHITE_PNG).ok()?.to_rgba8();
        let size = [img.width() as usize, img.height() as usize];
        let color_img = ColorImage::from_rgba_unmultiplied(size, img.as_raw());
        let handle = ctx.load_texture("ds4_white_controller", color_img, TextureOptions::LINEAR);
        *slot.borrow_mut() = Some(handle.clone());
        Some(handle)
    })
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PauseIcon {
    Play,     // Mapa / Jogar
    Versions, // Jogo / Versões
    Profiles, // Perfis / Predefinições
    Cache,    // Saves e Cache
    Settings, // 3 faders verticais — ícone exato de Configurações no GTA VI!
}

#[allow(dead_code)]
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PromptGlyph {
    Confirm,  // ✕ / A / ENTER
    Back,     // ○ / B / ESC
    Square,   // □ / X / R
    Triangle, // △ / Y / F5
    L1,       // L1 / LB / Q
    R1,       // R1 / RB / E
    L2,       // L2 / LT / PGUP
    R2,       // R2 / RT / PGDN
    Options,  // OPTIONS / F1
}

/// Desenha o monograma vazado "VI" característico do canto superior esquerdo do menu de pausa do GTA VI.
pub fn paint_vi_monogram(painter: &Painter, origin: Pos2, height: f32, color: Color32) {
    let s = height / 52.0;
    let stroke = Stroke::new((1.65 * s).max(1.2), color);

    // Letra "V" vazada (polígono fechado)
    let v_pts = vec![
        pos2(origin.x + 0.0 * s, origin.y + 0.0 * s),
        pos2(origin.x + 11.5 * s, origin.y + 0.0 * s),
        pos2(origin.x + 21.0 * s, origin.y + 33.5 * s),
        pos2(origin.x + 30.5 * s, origin.y + 0.0 * s),
        pos2(origin.x + 42.0 * s, origin.y + 0.0 * s),
        pos2(origin.x + 26.2 * s, origin.y + 52.0 * s),
        pos2(origin.x + 15.8 * s, origin.y + 52.0 * s),
    ];
    painter.add(Shape::closed_line(v_pts, stroke));

    // Letra "I" vazada (retângulo vertical elegante ao lado do V)
    let i_rect = Rect::from_min_size(pos2(origin.x + 47.0 * s, origin.y), vec2(11.0 * s, 52.0 * s));
    painter.rect_stroke(i_rect, 0.0, stroke, eframe::egui::StrokeKind::Middle);
}

/// Ícones monoline do menu lateral de pausa (traço fino branco/escuro como no GTA VI real).
pub fn paint_pause_icon(painter: &Painter, center: Pos2, size: f32, icon: PauseIcon, color: Color32) {
    let r = size * 0.5;
    let st = Stroke::new(1.55_f32, color);
    match icon {
        PauseIcon::Play => {
            // Mapa dobrado em 3 painéis (idêntico ao ícone "Mapa" no topo do Pause do GTA VI)
            let w = size * 0.92;
            let h = size * 0.72;
            let l = center.x - w * 0.5;
            let t = center.y - h * 0.5;
            let p1 = l + w / 3.0;
            let p2 = l + 2.0 * w / 3.0;
            let dip = h * 0.14;
            let pts = vec![
                pos2(l, t + dip),
                pos2(p1, t),
                pos2(p2, t + dip),
                pos2(l + w, t),
                pos2(l + w, t + h - dip),
                pos2(p2, t + h),
                pos2(p1, t + h - dip),
                pos2(l, t + h),
            ];
            painter.add(Shape::closed_line(pts, st));
            painter.line_segment([pos2(p1, t), pos2(p1, t + h - dip)], st);
            painter.line_segment([pos2(p2, t + dip), pos2(p2, t + h)], st);
        }
        PauseIcon::Versions => {
            // Cartão / disco de jogo (idêntico ao ícone "Jogo" no Pause do GTA VI)
            let rect = Rect::from_center_size(center, vec2(size * 0.78, size * 0.82));
            painter.rect_stroke(rect, 1.5, st, eframe::egui::StrokeKind::Middle);
            // Três dentes superiores como no ícone "Game/Jogo"
            for dx in [-0.20, 0.0, 0.20] {
                let x = center.x + dx * size;
                painter.line_segment(
                    [pos2(x, rect.top() + 1.0), pos2(x, rect.top() + size * 0.25)],
                    st,
                );
            }
        }
        PauseIcon::Profiles => {
            // Etiqueta / Perfil (inspirado no ícone angular de "Loja" / tag do Pause do GTA VI)
            let pts = vec![
                pos2(center.x - r * 0.78, center.y - r * 0.15),
                pos2(center.x - r * 0.15, center.y - r * 0.78),
                pos2(center.x + r * 0.78, center.y - r * 0.78),
                pos2(center.x + r * 0.78, center.y + r * 0.15),
                pos2(center.x + r * 0.15, center.y + r * 0.78),
            ];
            painter.add(Shape::closed_line(pts, st));
            painter.circle_filled(pos2(center.x + r * 0.36, center.y - r * 0.36), 1.6, color);
        }
        PauseIcon::Cache => {
            // Escudo / cofre de integridade (Saves e Cache)
            let pts = vec![
                pos2(center.x, center.y - r * 0.85),
                pos2(center.x + r * 0.75, center.y - r * 0.50),
                pos2(center.x + r * 0.65, center.y + r * 0.25),
                pos2(center.x, center.y + r * 0.88),
                pos2(center.x - r * 0.65, center.y + r * 0.25),
                pos2(center.x - r * 0.75, center.y - r * 0.50),
            ];
            painter.add(Shape::closed_line(pts, st));
            painter.line_segment(
                [
                    pos2(center.x - r * 0.26, center.y + r * 0.02),
                    pos2(center.x - r * 0.04, center.y + r * 0.26),
                ],
                st,
            );
            painter.line_segment(
                [
                    pos2(center.x - r * 0.04, center.y + r * 0.26),
                    pos2(center.x + r * 0.34, center.y - r * 0.22),
                ],
                st,
            );
        }
        PauseIcon::Settings => {
            // EXATO ícone de Configurações do GTA VI: 3 faders verticais com marcadores!
            let xs = [center.x - r * 0.56, center.x, center.x + r * 0.56];
            let knobs = [-0.28, 0.28, -0.10];
            for (x, ky) in xs.into_iter().zip(knobs) {
                painter.line_segment([pos2(x, center.y - r * 0.78), pos2(x, center.y + r * 0.78)], st);
                let cy = center.y + ky * r;
                painter.circle_filled(pos2(x, cy), 2.3, color);
            }
        }
    }
}

/// Desenha um ícone de botão de rodapé ou aba (DualShock 4 / Xbox / Teclado) com largura retornada.
pub fn paint_prompt_glyph(
    painter: &Painter,
    center: Pos2,
    glyph: PromptGlyph,
    style: PromptStyle,
    enabled: bool,
) -> f32 {
    let alpha = if enabled { 255 } else { 105 };
    let white = Color32::from_rgba_unmultiplied(248, 245, 250, alpha);
    let dark = Color32::from_rgba_unmultiplied(24, 20, 30, alpha);

    match style {
        PromptStyle::PlayStation => match glyph {
            PromptGlyph::L1 | PromptGlyph::R1 | PromptGlyph::L2 | PromptGlyph::R2 => {
                let txt = match glyph {
                    PromptGlyph::L1 => "L1",
                    PromptGlyph::R1 => "R1",
                    PromptGlyph::L2 => "L2",
                    PromptGlyph::R2 => "R2",
                    _ => "",
                };
                let rect = Rect::from_center_size(center, vec2(26.0, 17.0));
                painter.rect_filled(rect, 3.0, white);
                painter.text(rect.center(), Align2::CENTER_CENTER, txt, font_cond_bold(12.0), dark);
                26.0
            }
            PromptGlyph::Options => {
                let rect = Rect::from_center_size(center, vec2(44.0, 17.0));
                painter.rect_filled(rect, 3.0, white);
                painter.text(rect.center(), Align2::CENTER_CENTER, "OPT", font_cond_bold(11.5), dark);
                44.0
            }
            PromptGlyph::Confirm | PromptGlyph::Back | PromptGlyph::Square | PromptGlyph::Triangle => {
                // Exato botão circular branco do GTA VI PS5/DS4 (como em yt_all_settings_maxresdefault.jpg!)
                let radius = 9.2;
                painter.circle_filled(center, radius, white);
                let sym = Stroke::new(1.85_f32, dark);
                match glyph {
                    PromptGlyph::Confirm => {
                        // Cross (✕)
                        let d = 4.2;
                        painter.line_segment([pos2(center.x - d, center.y - d), pos2(center.x + d, center.y + d)], sym);
                        painter.line_segment([pos2(center.x + d, center.y - d), pos2(center.x - d, center.y + d)], sym);
                    }
                    PromptGlyph::Back => {
                        // Circle (○)
                        painter.circle_stroke(center, 4.7, sym);
                    }
                    PromptGlyph::Square => {
                        // Square (□)
                        painter.rect_stroke(
                            Rect::from_center_size(center, vec2(8.6, 8.6)),
                            0.5,
                            sym,
                            eframe::egui::StrokeKind::Middle,
                        );
                    }
                    PromptGlyph::Triangle => {
                        // Triangle (△)
                        let pts = vec![
                            pos2(center.x, center.y - 4.9),
                            pos2(center.x + 5.0, center.y + 3.8),
                            pos2(center.x - 5.0, center.y + 3.8),
                        ];
                        painter.add(Shape::closed_line(pts, sym));
                    }
                    _ => {}
                }
                radius * 2.0
            }
        },
        PromptStyle::Xbox => {
            let (txt, pill_w) = match glyph {
                PromptGlyph::Confirm => ("A", 19.0),
                PromptGlyph::Back => ("B", 19.0),
                PromptGlyph::Square => ("X", 19.0),
                PromptGlyph::Triangle => ("Y", 19.0),
                PromptGlyph::L1 => ("LB", 26.0),
                PromptGlyph::R1 => ("RB", 26.0),
                PromptGlyph::L2 => ("LT", 26.0),
                PromptGlyph::R2 => ("RT", 26.0),
                PromptGlyph::Options => ("MENU", 38.0),
            };
            if pill_w <= 20.0 {
                painter.circle_filled(center, 9.2, white);
                painter.text(center, Align2::CENTER_CENTER, txt, font_cond_bold(13.0), dark);
                18.4
            } else {
                let rect = Rect::from_center_size(center, vec2(pill_w, 17.5));
                painter.rect_filled(rect, 3.0, white);
                painter.text(rect.center(), Align2::CENTER_CENTER, txt, font_cond_bold(12.0), dark);
                pill_w
            }
        }
        PromptStyle::Keyboard => {
            let txt = match glyph {
                PromptGlyph::Confirm => "ENTER",
                PromptGlyph::Back => "ESC",
                PromptGlyph::Square => "R",
                PromptGlyph::Triangle => "F5",
                PromptGlyph::L1 => "Q",
                PromptGlyph::R1 => "E",
                PromptGlyph::L2 => "PGUP",
                PromptGlyph::R2 => "PGDN",
                PromptGlyph::Options => "F1",
            };
            let w = (txt.len() as f32 * 7.2 + 12.0).max(22.0);
            let rect = Rect::from_center_size(center, vec2(w, 18.0));
            painter.rect(
                rect,
                2.5,
                Color32::from_rgba_unmultiplied(30, 18, 38, (alpha as f32 * 0.72) as u8),
                Stroke::new(1.2_f32, white),
                eframe::egui::StrokeKind::Inside,
            );
            painter.text(rect.center(), Align2::CENTER_CENTER, txt, font_cond_bold(11.5), white);
            w
        }
    }
}

/// Desenha silhuetas vetoriais procedurais de palmeiras no canto inferior direito
/// (100% vetorial, recriando o fundo característico das telas de Configurações do GTA VI).
pub fn paint_palm_silhouettes(painter: &Painter, screen: Rect, dark_mode: bool) {
    let base_col = if dark_mode {
        PALM_SILHOUETTE_DARK
    } else {
        PALM_SILHOUETTE
    };
    let back_col = Color32::from_rgba_premultiplied(
        (base_col.r() as f32 * 0.65) as u8,
        (base_col.g() as f32 * 0.65) as u8,
        (base_col.b() as f32 * 0.65) as u8,
        (base_col.a() as f32 * 0.65) as u8,
    );

    // 4 palmeiras exuberantes em planos diferentes no quadrante inferior direito (1:1 com yt_all_settings_maxresdefault.jpg)
    let w = screen.width();
    let h = screen.height();
    let trees = [
        // (base_x, crown_x, crown_y, radius, trunk_w, bend, color)
        (0.585, 0.562, 0.845, 0.105, 7.0, -14.0, back_col),
        (0.760, 0.736, 0.745, 0.148, 10.0, 20.0, base_col),
        (0.958, 0.922, 0.785, 0.142, 9.5, -16.0, base_col),
        (0.678, 0.652, 0.885, 0.088, 6.0, 12.0, back_col),
    ];

    for (bx_f, cx_f, cy_f, rad_f, tw, bend, col) in trees {
        let base = pos2(screen.left() + w * bx_f, screen.bottom() + 10.0);
        let crown = pos2(screen.left() + w * cx_f, screen.top() + h * cy_f);
        let radius = w.min(h * 1.65) * rad_f;

        // Tronco levemente curvado afinando até a copa
        let steps = 14;
        let mut prev = base;
        for i in 1..=steps {
            let t = i as f32 / steps as f32;
            let curve_x = (t * (1.0 - t)) * bend * 2.0;
            let cur = pos2(
                base.x + (crown.x - base.x) * t + curve_x,
                base.y + (crown.y - base.y) * t,
            );
            let width = tw * (1.0 - t * 0.48);
            painter.line_segment([prev, cur], Stroke::new(width, col));
            prev = cur;
        }
        // Coroa densa no topo do tronco
        painter.circle_filled(crown, tw * 0.85, col);

        // 11 folhas arqueadas exuberantes com folíolos densos caídos
        let frond_angles: [(f32, f32, f32); 11] = [
            (-2.90, 0.96, 0.42),
            (-2.52, 1.10, 0.34),
            (-2.12, 1.06, 0.24),
            (-1.72, 0.94, 0.14),
            (-1.32, 0.90, 0.08),
            (-0.92, 1.02, 0.16),
            (-0.52, 1.14, 0.28),
            (-0.14, 1.08, 0.38),
            (0.22, 0.92, 0.48),
            (2.85, 0.86, 0.50),
            (2.48, 0.78, 0.56),
        ];

        for (ang, len_mul, droop) in frond_angles {
            let flen = radius * len_mul;
            let dx = ang.cos();
            let dy = ang.sin();
            let mut spine = Vec::with_capacity(10);
            for k in 0..=9 {
                let u = k as f32 / 9.0;
                let px = crown.x + dx * flen * u;
                let py = crown.y + dy * flen * u + u * u * flen * (0.42 + droop * 0.28);
                spine.push(pos2(px, py));
            }
            painter.add(Shape::line(spine.clone(), Stroke::new(2.8_f32, col)));
            for k in 1..spine.len() - 1 {
                let p = spine[k];
                let u = k as f32 / 9.0;
                let env = (1.0 - ((u - 0.42) * 1.48).powi(2)).clamp(0.24, 1.0);
                let leaf_len = env * radius * 0.34;
                let side = if dx >= 0.0 { 0.32 } else { -0.32 };
                // Folíolo principal caído (triângulo fino preenchido para silhueta cheia!)
                let tip1 = pos2(p.x + side * leaf_len, p.y + leaf_len * 0.98);
                let base_a = pos2(p.x - 1.5, p.y);
                let base_b = pos2(p.x + 1.5, p.y);
                painter.add(Shape::convex_polygon(vec![base_a, base_b, tip1], col, Stroke::NONE));
                // Folíolo secundário
                let tip2 = pos2(p.x - side * leaf_len * 0.42, p.y + leaf_len * 0.78);
                painter.line_segment([p, tip2], Stroke::new(1.5_f32, col));
            }
        }
    }
}

/// Diagrama interativo do DualShock 4 com imagem real Glacier White PNG + destaques ao vivo em Rosa Vice
/// (1:1 com a tela Control Scheme do GTA VI em `gamesgg_5.webp`).
pub fn paint_ds4_diagram(ctx: &Context, painter: &Painter, rect: Rect, pad: &LivePadSnapshot) {
    let cx = rect.center().x;
    let cy = rect.center().y + 10.0;
    let s = (rect.width() / 560.0).min(rect.height() / 285.0).clamp(0.55, 1.25);

    // Dimensões do controle real (proporção exata 806 x 599 do asset oficial!)
    let ctrl_w = 276.0 * s;
    let ctrl_h = ctrl_w * (599.0 / 806.0);
    let ctrl_rect = Rect::from_center_size(pos2(cx, cy), vec2(ctrl_w, ctrl_h));

    // Linha vertical fina acima do controle (exata linha sob "ON FOOT" em gamesgg_5.webp)
    painter.line_segment(
        [pos2(cx, rect.top() + 2.0), pos2(cx, ctrl_rect.top() + 28.0 * s)],
        Stroke::new(1.0_f32, DIVIDER_STRONG),
    );

    // Renderiza a imagem real transparente do DualShock 4 (Glacier White PNG embutido)
    if let Some(tex) = ds4_texture(ctx) {
        let uv = Rect::from_min_max(pos2(0.0, 0.0), pos2(1.0, 1.0));
        // Sombra suave por baixo do controle (deslocada +4px em Y)
        let shadow_rect = ctrl_rect.translate(vec2(0.0, 5.0 * s));
        painter.image(
            tex.id(),
            shadow_rect,
            uv,
            Color32::from_rgba_unmultiplied(16, 8, 24, 90),
        );
        // Controle principal em alta definição
        painter.image(tex.id(), ctrl_rect, uv, Color32::WHITE);
    }

    // Sobreposição ao vivo em Rosa Vice (`VICE_PINK`) usando as coordenadas exatas 806x599 do controle!
    let pt = |px: f32, py: f32| -> Pos2 {
        pos2(
            ctrl_rect.left() + (px / 806.0) * ctrl_w,
            ctrl_rect.top() + (py / 599.0) * ctrl_h,
        )
    };
    let glow = Color32::from_rgba_unmultiplied(242, 123, 180, 195);
    let ring_st = Stroke::new(2.2 * s, VICE_PINK);
    let b = pad.buttons;

    // L2 / R2 triggers
    if b.l2 {
        painter.rect_filled(Rect::from_center_size(pt(158.0, 45.0), vec2(32.0 * s, 26.0 * s)), 8.0 * s, glow);
    }
    if b.r2 {
        painter.rect_filled(Rect::from_center_size(pt(648.0, 45.0), vec2(32.0 * s, 26.0 * s)), 8.0 * s, glow);
    }
    // L1 / R1 bumpers
    if b.l1 {
        painter.rect_filled(Rect::from_center_size(pt(158.0, 105.0), vec2(34.0 * s, 9.0 * s)), 4.0 * s, glow);
    }
    if b.r1 {
        painter.rect_filled(Rect::from_center_size(pt(648.0, 105.0), vec2(34.0 * s, 9.0 * s)), 4.0 * s, glow);
    }
    // Touchpad + barra de luz conectada
    let tp_rect = Rect::from_min_max(pt(276.0, 124.0), pt(530.0, 268.0));
    if b.touchpad {
        painter.rect_filled(tp_rect, 6.0 * s, Color32::from_rgba_unmultiplied(242, 123, 180, 125));
    }
    if pad.connected {
        painter.line_segment(
            [pos2(tp_rect.left() + 8.0 * s, tp_rect.top() + 2.5 * s), pos2(tp_rect.right() - 8.0 * s, tp_rect.top() + 2.5 * s)],
            Stroke::new(2.2 * s, VICE_MAGENTA),
        );
    }
    // Share / Options
    if b.share {
        painter.rect_filled(Rect::from_center_size(pt(241.0, 165.0), vec2(11.0 * s, 17.0 * s)), 4.0 * s, glow);
    }
    if b.options {
        painter.rect_filled(Rect::from_center_size(pt(565.0, 165.0), vec2(11.0 * s, 17.0 * s)), 4.0 * s, glow);
    }
    // D-Pad
    if b.up {
        painter.circle_filled(pt(154.0, 207.0), 8.5 * s, glow);
    }
    if b.down {
        painter.circle_filled(pt(154.0, 281.0), 8.5 * s, glow);
    }
    if b.left {
        painter.circle_filled(pt(118.0, 244.0), 8.5 * s, glow);
    }
    if b.right {
        painter.circle_filled(pt(191.0, 244.0), 8.5 * s, glow);
    }
    // Botões de face PlayStation (△ ○ ✕ □)
    if b.triangle {
        painter.circle_filled(pt(652.0, 186.0), 10.5 * s, glow);
        painter.circle_stroke(pt(652.0, 186.0), 12.5 * s, ring_st);
    }
    if b.circle {
        painter.circle_filled(pt(709.0, 244.0), 10.5 * s, glow);
        painter.circle_stroke(pt(709.0, 244.0), 12.5 * s, ring_st);
    }
    if b.cross {
        painter.circle_filled(pt(652.0, 302.0), 10.5 * s, glow);
        painter.circle_stroke(pt(652.0, 302.0), 12.5 * s, ring_st);
    }
    if b.square {
        painter.circle_filled(pt(595.0, 244.0), 10.5 * s, glow);
        painter.circle_stroke(pt(595.0, 244.0), 12.5 * s, ring_st);
    }
    // Analógicos L3 / R3 com deflexão ao vivo
    for (center, ax, ay, pressed) in [
        (pt(275.0, 355.0), pad.lx, pad.ly, b.l3),
        (pt(531.0, 355.0), pad.rx, pad.ry, b.r3),
    ] {
        let mag = ax.hypot(ay);
        if pressed || mag > 0.20 {
            let shifted = pos2(center.x + ax * 10.0 * s, center.y + ay * 10.0 * s);
            painter.circle_filled(shifted, 13.0 * s, glow);
            painter.circle_stroke(shifted, 15.0 * s, ring_st);
        }
    }

    // Legendas laterais no estilo exato de `gamesgg_5.webp`
    let left_labels: [(&str, &str, bool); 6] = [
        ("ABA ANTERIOR", "L1", b.l1),
        ("GRUPO ANTERIOR", "L2", b.l2),
        ("NAVEGAR", "D-PAD", b.up || b.down || b.left || b.right),
        ("AJUSTAR VALOR", "ESQ / DIR", b.left || b.right),
        ("MOVER FOCO", "L-STICK", pad.lx.hypot(pad.ly) > 0.38),
        ("ATUALIZAR", "SHARE", b.share),
    ];
    let right_labels: [(PromptGlyph, &str, bool); 6] = [
        (PromptGlyph::R1, "PRÓXIMA ABA", b.r1),
        (PromptGlyph::R2, "PRÓXIMO GRUPO", b.r2),
        (PromptGlyph::Triangle, "SALVAR / AÇÃO 2", b.triangle),
        (PromptGlyph::Square, "PADRÃO / CONFERIR", b.square),
        (PromptGlyph::Confirm, "CONFIRMAR / JOGAR", b.cross),
        (PromptGlyph::Back, "VOLTAR", b.circle),
    ];

    let start_y = ctrl_rect.top() + 26.0 * s;
    let step_y = 31.0 * s;
    let active_col = VICE_PINK;
    for (i, (label, tag, hi)) in left_labels.into_iter().enumerate() {
        let y = start_y + i as f32 * step_y;
        let x_edge = ctrl_rect.left() - 16.0 * s;
        let pill_w = (tag.len() as f32 * 5.8 + 10.0).max(24.0) * s;
        let pill = Rect::from_center_size(pos2(x_edge - pill_w * 0.5, y), vec2(pill_w, 16.5 * s));
        painter.rect_filled(pill, 2.5 * s, if hi { active_col } else { Color32::WHITE });
        painter.text(
            pill.center(),
            Align2::CENTER_CENTER,
            tag,
            font_cond_bold(10.5 * s),
            if hi { Color32::WHITE } else { TEXT_DARK },
        );
        painter.text(
            pos2(pill.left() - 8.0 * s, y),
            Align2::RIGHT_CENTER,
            label,
            font_cond_semi(13.0 * s),
            if hi { active_col } else { TEXT_PRIMARY },
        );
    }
    for (i, (glyph, label, hi)) in right_labels.into_iter().enumerate() {
        let y = start_y + i as f32 * step_y;
        let x_edge = ctrl_rect.right() + 16.0 * s;
        let badge_w = paint_prompt_glyph(
            painter,
            pos2(x_edge + 12.0 * s, y),
            glyph,
            PromptStyle::PlayStation,
            true,
        );
        painter.text(
            pos2(x_edge + 12.0 * s + badge_w * 0.5 + 8.0 * s, y),
            Align2::LEFT_CENTER,
            label,
            font_cond_semi(13.0 * s),
            if hi { active_col } else { TEXT_PRIMARY },
        );
    }
}

/// Garante alinhamento com `Vec2` exportado caso necessário.
#[allow(dead_code)]
fn _unused(_: Vec2) {}
