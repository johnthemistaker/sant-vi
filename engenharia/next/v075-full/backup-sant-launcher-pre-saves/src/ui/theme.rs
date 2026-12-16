//! Camada visual 1:1 do GTA VI — Paleta de cores, tipografia e proporções medidas diretamente
//! nas telas reais de Pause e Configurações do jogo.
//!
//! Totalmente separada da camada funcional (`crate::core`).

#![allow(dead_code)]

use eframe::egui::{
    self, Color32, Context, FontData, FontDefinitions, FontFamily, FontId, Stroke, TextStyle,
    Visuals, vec2,
};
use std::sync::Arc;

// ─── Fontes embutidas (SIL OFL Barlow Condensed + Barlow) ───────────────────
const FONT_COND_BOLD: &[u8] = include_bytes!("../../assets/fonts/BarlowCondensed-Bold.ttf");
const FONT_COND_SEMI: &[u8] = include_bytes!("../../assets/fonts/BarlowCondensed-SemiBold.ttf");
const FONT_COND_MED: &[u8] = include_bytes!("../../assets/fonts/BarlowCondensed-Medium.ttf");
const FONT_BODY_REG: &[u8] = include_bytes!("../../assets/fonts/Barlow-Regular.ttf");
const FONT_BODY_MED: &[u8] = include_bytes!("../../assets/fonts/Barlow-Medium.ttf");
const FONT_BODY_SEMI: &[u8] = include_bytes!("../../assets/fonts/Barlow-SemiBold.ttf");

// ─── Paleta medida 1:1 — Modo Configurações (Vice Sunset Plum) ──────────────
pub const PLUM_TOP_LEFT: Color32 = Color32::from_rgb(0x7B, 0x41, 0x7D);
pub const PLUM_TOP_MID: Color32 = Color32::from_rgb(0x82, 0x44, 0x80);
pub const PLUM_TOP_RIGHT: Color32 = Color32::from_rgb(0x90, 0x48, 0x88);
pub const PLUM_MID_LEFT: Color32 = Color32::from_rgb(0x60, 0x35, 0x68);
pub const PLUM_MID_CENTER: Color32 = Color32::from_rgb(0x62, 0x37, 0x6A);
pub const PLUM_MID_RIGHT: Color32 = Color32::from_rgb(0x6E, 0x3B, 0x74);
pub const PLUM_BOT_LEFT: Color32 = Color32::from_rgb(0x41, 0x27, 0x4E);
pub const PLUM_BOT_MID: Color32 = Color32::from_rgb(0x4D, 0x2C, 0x57);
pub const PLUM_BOT_RIGHT: Color32 = Color32::from_rgb(0x46, 0x2E, 0x4E);

/// Constrói `Color32` com alfa corretamente pré-multiplicado em tempo de compilação.
const fn rgba(r: u8, g: u8, b: u8, a: u8) -> Color32 {
    let pr = ((r as u16 * a as u16 + 127) / 255) as u8;
    let pg = ((g as u16 * a as u16 + 127) / 255) as u8;
    let pb = ((b as u16 * a as u16 + 127) / 255) as u8;
    Color32::from_rgba_premultiplied(pr, pg, pb, a)
}

/// Caixa escura de prévia/diagrama à direita (ex.: High Contrast Shaders).
pub const PREVIEW_BOX_BG: Color32 = Color32::from_rgb(0x3F, 0x24, 0x4B);
pub const PREVIEW_BOX_STROKE: Color32 = rgba(255, 255, 255, 22);

/// Silhuetas sutis de palmeiras no canto inferior direito.
pub const PALM_SILHOUETTE: Color32 = rgba(44, 19, 56, 108);
pub const PALM_SILHOUETTE_DARK: Color32 = rgba(12, 8, 22, 124);

// ─── Paleta medida 1:1 — Modo Pause (Dark Charcoal Rail + Atmospheric Backdrop) ─
pub const PAUSE_RAIL_TOP: Color32 = Color32::from_rgb(0x27, 0x28, 0x34);
pub const PAUSE_RAIL_BOT: Color32 = Color32::from_rgb(0x1C, 0x1D, 0x2A);
pub const PAUSE_BG_DARK: Color32 = Color32::from_rgb(0x12, 0x13, 0x1E);
pub const PAUSE_BG_MID: Color32 = Color32::from_rgb(0x1B, 0x19, 0x2C);
pub const PAUSE_BG_GLOW: Color32 = Color32::from_rgb(0x32, 0x1D, 0x3C);

// ─── Acentos e Controles 1:1 ────────────────────────────────────────────────
/// Rosa Vice vibrante (Toggle ON, preenchimento de sliders, radio ativo, capítulo no Pause).
pub const VICE_PINK: Color32 = Color32::from_rgb(0xF2, 0x7B, 0xB4);
pub const VICE_PINK_SLIDER: Color32 = Color32::from_rgb(0xE6, 0x7A, 0xB0);
pub const VICE_MAGENTA: Color32 = Color32::from_rgb(0xEE, 0x52, 0x9A);
pub const VI_OUTLINE_PINK: Color32 = Color32::from_rgb(0xDC, 0x5B, 0xA0);

/// Trilha vazia do slider e pill desligada do toggle.
pub const SLIDER_TRACK_EMPTY: Color32 = Color32::from_rgb(0x8F, 0x72, 0x93);
pub const SLIDER_TRACK_SELECTED: Color32 = Color32::from_rgb(0x7C, 0x6A, 0x82);
pub const SLIDER_OUTLINE: Color32 = Color32::from_rgb(0x38, 0x1F, 0x42);
pub const TOGGLE_OFF_BG: Color32 = Color32::from_rgb(0x80, 0x6D, 0x86);
pub const TOGGLE_OFF_BORDER: Color32 = Color32::from_rgb(0xEE, 0xE7, 0xF2);

/// Texto e divisórias.
pub const TEXT_PRIMARY: Color32 = Color32::from_rgb(0xF6, 0xF2, 0xF8);
pub const TEXT_SECONDARY: Color32 = Color32::from_rgb(0xD5, 0xC6, 0xDB);
pub const TEXT_MUTED: Color32 = Color32::from_rgb(0xB3, 0x9D, 0xBC);
pub const TEXT_DARK: Color32 = Color32::from_rgb(0x16, 0x14, 0x1B);
pub const TEXT_DARK_MUTED: Color32 = Color32::from_rgb(0x52, 0x4A, 0x5B);

pub const DIVIDER_LINE: Color32 = rgba(255, 255, 255, 36);
pub const DIVIDER_STRONG: Color32 = rgba(255, 255, 255, 68);
pub const TAB_INACTIVE_BG: Color32 = rgba(255, 255, 255, 30);
pub const TAB_HOVER_BG: Color32 = rgba(255, 255, 255, 58);
pub const TAB_ACTIVE_BG: Color32 = Color32::from_rgb(0xFF, 0xFF, 0xFF);
pub const SCROLL_TRACK: Color32 = rgba(255, 255, 255, 32);
pub const SCROLL_THUMB: Color32 = rgba(235, 222, 240, 145);

/// Estados semânticos discretos e harmonizados com a paleta GTA VI (sem cara de dashboard genérico).
pub const STATE_OK: Color32 = Color32::from_rgb(0x8F, 0xE6, 0xBD);
pub const STATE_WARN: Color32 = Color32::from_rgb(0xFF, 0xC9, 0x7A);
pub const STATE_ERR: Color32 = Color32::from_rgb(0xFF, 0x85, 0x96);
pub const STATE_INFO: Color32 = Color32::from_rgb(0xA6, 0xD6, 0xFF);

// ─── Famílias tipográficas ──────────────────────────────────────────────────
pub fn fam_cond_bold() -> FontFamily {
    FontFamily::Name("cond_bold".into())
}
pub fn fam_cond_semi() -> FontFamily {
    FontFamily::Name("cond_semi".into())
}
pub fn fam_cond_med() -> FontFamily {
    FontFamily::Name("cond_med".into())
}
pub fn fam_body_med() -> FontFamily {
    FontFamily::Name("body_med".into())
}
pub fn fam_body_semi() -> FontFamily {
    FontFamily::Name("body_semi".into())
}

pub fn font_cond_bold(size: f32) -> FontId {
    FontId::new(size, fam_cond_bold())
}
pub fn font_cond_semi(size: f32) -> FontId {
    FontId::new(size, fam_cond_semi())
}
pub fn font_cond_med(size: f32) -> FontId {
    FontId::new(size, fam_cond_med())
}
pub fn font_body(size: f32) -> FontId {
    FontId::new(size, FontFamily::Proportional)
}
pub fn font_body_med(size: f32) -> FontId {
    FontId::new(size, fam_body_med())
}
pub fn font_body_semi(size: f32) -> FontId {
    FontId::new(size, fam_body_semi())
}
pub fn font_mono(size: f32) -> FontId {
    FontId::new(size, FontFamily::Monospace)
}

/// Instala as fontes embutidas e configura o estilo base do egui para o GTA VI.
pub fn install_theme(ctx: &Context) {
    let mut fonts = FontDefinitions::default();
    fonts.font_data.insert(
        "barlow_cond_bold".into(),
        Arc::new(FontData::from_static(FONT_COND_BOLD)),
    );
    fonts.font_data.insert(
        "barlow_cond_semi".into(),
        Arc::new(FontData::from_static(FONT_COND_SEMI)),
    );
    fonts.font_data.insert(
        "barlow_cond_med".into(),
        Arc::new(FontData::from_static(FONT_COND_MED)),
    );
    fonts.font_data.insert(
        "barlow_reg".into(),
        Arc::new(FontData::from_static(FONT_BODY_REG)),
    );
    fonts.font_data.insert(
        "barlow_med".into(),
        Arc::new(FontData::from_static(FONT_BODY_MED)),
    );
    fonts.font_data.insert(
        "barlow_semi".into(),
        Arc::new(FontData::from_static(FONT_BODY_SEMI)),
    );

    let fallback = fonts
        .families
        .get(&FontFamily::Proportional)
        .cloned()
        .unwrap_or_default();

    let with_fb = |primary: &str| {
        let mut v = vec![primary.to_owned()];
        v.extend(fallback.iter().cloned());
        v
    };

    fonts
        .families
        .insert(FontFamily::Proportional, with_fb("barlow_reg"));
    fonts.families.insert(fam_body_med(), with_fb("barlow_med"));
    fonts
        .families
        .insert(fam_body_semi(), with_fb("barlow_semi"));
    fonts
        .families
        .insert(fam_cond_bold(), with_fb("barlow_cond_bold"));
    fonts
        .families
        .insert(fam_cond_semi(), with_fb("barlow_cond_semi"));
    fonts
        .families
        .insert(fam_cond_med(), with_fb("barlow_cond_med"));

    fonts.font_data.insert("outfit".into(), Arc::new(FontData::from_static(
        include_bytes!("../../assets/fonts/Outfit-Regular.ttf"),
    )));
    fonts.families.insert(FontFamily::Name("settings_body".into()), with_fb("outfit"));
    ctx.set_fonts(fonts);

    let mut style = (*ctx.style()).clone();
    style.text_styles.insert(TextStyle::Body, font_body(15.0));
    style
        .text_styles
        .insert(TextStyle::Button, font_cond_semi(15.0));
    style.text_styles.insert(TextStyle::Small, font_body(13.0));
    style
        .text_styles
        .insert(TextStyle::Monospace, font_mono(12.5));
    style.spacing.item_spacing = vec2(8.0, 6.0);
    style.spacing.button_padding = vec2(10.0, 6.0);

    style.visuals = Visuals::dark();
    style.visuals.override_text_color = Some(TEXT_PRIMARY);
    style.visuals.panel_fill = Color32::TRANSPARENT;
    style.visuals.window_fill = PREVIEW_BOX_BG;
    style.visuals.extreme_bg_color = Color32::from_rgb(0x2B, 0x18, 0x35);
    style.visuals.faint_bg_color = PREVIEW_BOX_BG;
    style.visuals.selection.bg_fill = VICE_PINK;
    style.visuals.selection.stroke = Stroke::new(1.0_f32, Color32::WHITE);
    style.visuals.widgets.inactive.bg_fill = Color32::from_rgb(0x36, 0x1E, 0x41);
    style.visuals.widgets.inactive.bg_stroke = Stroke::new(1.0_f32, DIVIDER_STRONG);
    style.visuals.widgets.hovered.bg_fill = Color32::from_rgb(0x47, 0x28, 0x56);
    style.visuals.widgets.hovered.bg_stroke = Stroke::new(1.0_f32, VICE_PINK);
    style.visuals.widgets.active.bg_stroke = Stroke::new(1.0_f32, Color32::WHITE);
    style.visuals.window_corner_radius = egui::CornerRadius::same(2);
    ctx.set_style(style);
}

/// Interpolação linear de cor com alpha.
pub fn lerp_color(a: Color32, b: Color32, t: f32) -> Color32 {
    let t = t.clamp(0.0, 1.0);
    let mix = |x: u8, y: u8| (x as f32 + (y as f32 - x as f32) * t).round() as u8;
    Color32::from_rgba_unmultiplied(
        mix(a.r(), b.r()),
        mix(a.g(), b.g()),
        mix(a.b(), b.b()),
        mix(a.a(), b.a()),
    )
}
