//! Pixel layout for the F9 and F10 panels. All geometry is in design pixels,
//! text is measured and rasterized at the final output resolution.
mod hud;
mod menu;
mod typeface;

use super::{Band, Look, OverlayPalette, Panel, Picture, Row, TableFill, Tone, palette};

type Color = [u8; 3];
const MENU: (u32, u32) = (608, 562);

pub(super) fn size(panel: &Panel, look: &Look) -> (u32, u32) {
    match panel.rows[0].band {
        Band::Masthead { compact } => hud::layout(panel, look.wide, compact).size,
        _ => MENU,
    }
}

pub(super) fn fit(panel: &Panel, w: u32, h: u32, preferred: f32, inset: u32) -> Option<Look> {
    let menu = matches!(panel.rows[0].band, Band::Tabs { .. });
    let mut look = if menu {
        Look::menu(preferred)
    } else {
        Look::perf(preferred)
    };
    let (width, height) = size(panel, &look);
    if matches!(panel.rows[0].band, Band::Masthead { compact: false })
        && height + 2 * inset > h
        && w >= 680
        && h <= 720
    {
        look.wide = true;
    }
    let (width, height) = if look.wide {
        size(panel, &look)
    } else {
        (width, height)
    };
    // The two-column layout trades height for width on small screens.
    let preferred = if look.wide {
        preferred.min(0.86)
    } else {
        preferred
    };
    look.scale = preferred
        .min(w as f32 / (width + 2 * inset) as f32)
        .min(h as f32 / (height + 2 * inset) as f32);
    (look.scale >= 0.4).then_some(look)
}

pub(super) fn raster(panel: &Panel, look: Look) -> Picture {
    const HUD: OverlayPalette = OverlayPalette {
        bg: [18; 3],
        surface_hover: [53; 3],
        border_strong: [66; 3],
        fg: [234; 3],
        fg_muted: [191; 3],
        ..OverlayPalette::OBSIDIAN
    };
    let p = if matches!(panel.rows[0].band, Band::Masthead { .. }) {
        &HUD
    } else { palette(true) };
    let (w, h) = size(panel, &look);
    let (width, height) = (look.px(w), look.px(h));
    typeface::draw(|face| {
        face.mono = matches!(panel.rows[0].band, Band::Masthead { .. });
        let mut c = Canvas {
            pic: Picture {
                width,
                height,
                pixels: vec![
                    [p.bg[0], p.bg[1], p.bg[2], if face.mono { 170 } else { 255 }];
                    (width * height) as usize
                ],
            },
            scale: look.scale,
            p,
            face,
        };
        let radius = match panel.rows[0].band {
            Band::Masthead { compact: true } => 5,
            _ => 10,
        };
        c.frame(w as i32, h as i32, radius);
        match panel.rows[0].band {
            Band::Masthead { compact } => hud::paint(&mut c, panel, look.wide, compact),
            _ => menu::paint(&mut c, panel),
        }
        c.pic
    })
}

struct Canvas<'a, 'b> {
    pic: Picture,
    p: &'static OverlayPalette,
    scale: f32,
    face: &'a mut typeface::Face<'b>,
}

impl Canvas<'_, '_> {
    fn px(&self, v: i32) -> i32 {
        (v as f32 * self.scale).round() as i32
    }

    fn rect(&mut self, x: i32, y: i32, w: i32, h: i32, color: Color) {
        let pitch = self.pic.width as i32;
        let left = self.px(x).max(0);
        let right = self.px(x + w).min(pitch);
        if left >= right || h <= 0 {
            return;
        }
        let top = self.px(y);
        let bottom = self.px(y + h).max(top + 1).min(self.pic.height as i32);
        for row in top.max(0)..bottom {
            let at = row * pitch;
            self.pic.pixels[(at + left) as usize..(at + right) as usize]
                .fill([color[0], color[1], color[2], 255]);
        }
    }

    fn dot(&mut self, x: i32, y: i32, color: Color, alpha: f32) {
        if x < 0 || y < 0 || x >= self.pic.width as i32 || y >= self.pic.height as i32 {
            return;
        }
        let pixel = &mut self.pic.pixels[y as usize * self.pic.width as usize + x as usize];
        // Source-over with unassociated RGB; glyph edges remain crisp over
        // the translucent panel and the compositor receives straight alpha.
        let a = alpha.clamp(0.0, 1.0);
        let old = f32::from(pixel[3]) / 255.0;
        let out = a + old * (1.0 - a);
        if out > 0.0 {
            for i in 0..3 {
                pixel[i] = ((f32::from(color[i]) * a + f32::from(pixel[i]) * old * (1.0 - a)) / out)
                    .round() as u8;
            }
        }
        pixel[3] = (out * 255.0).round() as u8;
    }

    // Distance to a line segment, with a one-device-pixel antialiased edge.
    fn line(&mut self, from: (i32, i32), to: (i32, i32), width: f32, color: Color) {
        let (x, y) = (from.0 as f32 * self.scale, from.1 as f32 * self.scale);
        let (dx, dy) = (
            (to.0 - from.0) as f32 * self.scale,
            (to.1 - from.1) as f32 * self.scale,
        );
        let r = (width * self.scale).max(1.0) * 0.5 + 0.5;
        let len = (dx * dx + dy * dy).max(0.001);
        for v in (y.min(y + dy) - r).floor() as i32..=(y.max(y + dy) + r).ceil() as i32 {
            for u in (x.min(x + dx) - r).floor() as i32..=(x.max(x + dx) + r).ceil() as i32 {
                let (a, b) = (u as f32 + 0.5 - x, v as f32 + 0.5 - y);
                let t = ((a * dx + b * dy) / len).clamp(0., 1.);
                let cover = r - ((a - dx * t).powi(2) + (b - dy * t).powi(2)).sqrt();
                if cover > 0. {
                    self.dot(u, v, color, cover);
                }
            }
        }
    }

    fn path(&mut self, points: &[(i32, i32)], width: f32, color: Color) {
        for pair in points.windows(2) {
            self.line(pair[0], pair[1], width, color);
        }
    }

    fn disc(&mut self, x: i32, y: i32, r: i32, color: Color) {
        self.line((x, y), (x, y), 2.0 * r as f32, color);
    }

    fn font(&self, em: i32) -> i32 {
        self.px(em.abs()).max(11)
    }

    // Negative em selects the semibold cut.
    fn measure(&mut self, text: &str, em: i32) -> i32 {
        let size = self.font(em);
        text.chars()
            .map(|ch| self.face.get(size, em < 0, ch).advance)
            .sum()
    }

    fn units(&mut self, text: &str, em: i32) -> i32 {
        (self.measure(text, em) as f32 / self.scale).ceil() as i32
    }

    fn label(&mut self, x: i32, cy: i32, width: i32, em: i32, color: Color, text: &str) {
        self.text(x, cy, width, em, color, text, false)
    }

    fn right(&mut self, end: i32, cy: i32, width: i32, em: i32, color: Color, text: &str) {
        self.text(end - width, cy, width, em, color, text, true)
    }

    #[allow(clippy::too_many_arguments)]
    fn text(
        &mut self,
        x: i32,
        cy: i32,
        width: i32,
        em: i32,
        color: Color,
        text: &str,
        right: bool,
    ) {
        let (size, bold) = (self.font(em), em < 0);
        let (mut left, top) = (self.px(x), self.px(cy));
        let end = self.px(x + width);
        let measured = self.measure(text, em);
        if right && measured < end - left {
            left = end - measured;
        }
        let clipped = measured > end - left;
        let stop = if clipped {
            end - self.measure("…", em)
        } else {
            end
        };
        for mut ch in text.chars() {
            let last = left + self.face.get(size, bold, ch).advance > stop;
            if last {
                ch = '…';
            }
            let g = self.face.get(size, bold, ch);
            let (gx, gy, stride, advance, mask) = (g.x, g.y, g.stride, g.advance, g.mask.clone());
            let origin = left + gx;
            let pitch = self.pic.width as i32;
            for (dy, row) in mask.chunks(stride).enumerate() {
                let y = top + gy + dy as i32;
                if y < 0 || y >= self.pic.height as i32 {
                    continue;
                }
                for (dx, &coverage) in row.iter().enumerate() {
                    let x = origin + dx as i32;
                    if coverage == 0 || x < 0 || x >= end.min(pitch) {
                        continue;
                    }
                    self.dot(x, y, color, f32::from(coverage.min(64)) / 64.0);
                }
            }
            left += advance;
            if last {
                break;
            }
        }
    }

    fn wrap(&mut self, mut text: &str, width: i32, em: i32, limit: usize) -> Vec<String> {
        let mut lines = Vec::new();
        let room = self.px(width) - 1;
        text = text.trim();
        while !text.is_empty() && lines.len() < limit {
            let mut space = 0;
            let mut split = text.len();
            let mut used = 0;
            for (i, ch) in text.char_indices() {
                if ch.is_whitespace() {
                    space = i;
                }
                used += self.face.get(self.font(em), em < 0, ch).advance;
                if used > room && i > 0 {
                    split = if space > 0 { space } else { i };
                    break;
                }
            }
            if split < text.len() && lines.len() + 1 == limit {
                // Keep the filename or error at the end of long status messages.
                let mut tail = self.measure("…", em);
                let mut at = text.len();
                for (i, ch) in text.char_indices().rev() {
                    tail += self.face.get(self.font(em), em < 0, ch).advance;
                    if tail > room {
                        break;
                    }
                    at = i;
                }
                lines.push(format!("…{}", &text[at..]));
                break;
            }
            lines.push(text[..split].trim_end().to_owned());
            text = text[split..].trim_start();
        }
        lines
    }

    fn frame(&mut self, w: i32, h: i32, r: i32) {
        let p = self.p;
        let border = if self.face.mono {
            p.border_strong
        } else {
            p.border
        };
        self.rect(r, 0, w - 2 * r, 1, border);
        self.rect(r, h - 1, w - 2 * r, 1, border);
        self.rect(0, r, 1, h - 2 * r, border);
        self.rect(w - 1, r, 1, h - 2 * r, border);
        let (width, height) = (self.pic.width as i32, self.pic.height as i32);
        let radius = self.px(r).max(1);
        for y in 0..radius {
            for x in 0..radius {
                let a = (radius - x) as f32 - 0.5;
                let b = (radius - y) as f32 - 0.5;
                let d = (a * a + b * b).sqrt() - radius as f32;
                let coverage = (0.5 - d).clamp(0.0, 1.0);
                for (u, v) in [
                    (x, y),
                    (width - 1 - x, y),
                    (x, height - 1 - y),
                    (width - 1 - x, height - 1 - y),
                ] {
                    let pixel = &mut self.pic.pixels[(v * width + u) as usize];
                    pixel[3] = (f32::from(pixel[3]) * coverage).round() as u8;
                    if coverage > 0.0 && d > -1.0 {
                        self.dot(
                            u,
                            v,
                            border,
                            (1.0 - (d + 0.5).abs()).clamp(0.0, 1.0) * coverage,
                        );
                    }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::overlay::{Span, Tone};

    fn sample(compact: bool) -> Panel {
        let span = |s: &str| Span {
            column: 0,
            text: s.to_owned(),
            tone: Tone::Text,
        };
        let pair = |label: &str, value: &str| Row {
            band: Band::Plain,
            spans: vec![span(label), span(value)],
        };
        Panel {
            columns: 40,
            rows: vec![
                Row {
                    band: Band::Masthead { compact },
                    spans: vec![span("SANT-VI")],
                },
                Row {
                    band: Band::Head,
                    spans: vec![span("30"), span("FPS"), span("33.3 ms")],
                },
                pair("FPS apresentados", "60"),
                Row {
                    band: Band::Bars((0..120).map(|i| (if i == 86 {245} else {100 + (i*13%24) as u8}, Tone::Value)).collect()),
                    spans: vec![],
                },
                pair("Nome CPU","Ryzen 5 8400F"),
                pair("Nome GPU","RTX 5060 Ti"),
                pair("1% mais lentos", "18 fps  ·  55.6 ms"),
                pair("0,1% mais lentos", "12 fps  ·  83.3 ms"),
                pair("Quadro mais longo", "8 fps  ·  125 ms"),
                pair("Pipelines","94511 / 2"),
                pair("Reflex","XeLL"),
                pair("Warp","calibrando"),
                pair("GPU clock","2.94 GHz"),
                pair("Temperatura","65 °C"),
                pair("Clock VRAM","14.00 GHz"),
                pair("Ventoinha","1350 rpm"),
                pair("Potência","123 W / 65 %"),
                pair("Clock CPU","4.20 GHz"),
                pair("Núcleo mais ocupado","97%"),
                pair("Thread mais ocupada","85%"),
                pair("CPU do jogo","76%"),
                pair("Cópias","8.2 MB/quadro"),
                pair("Render","1472 × 832  77%"),
                pair("Saída","1920 × 1080 SDR"),
                pair("Upscaler","DLSS"),
                pair("RR","ativo"),
                pair("FG","XeFG 2×"),
                pair("RAM","8.2 GB"),
                pair("RAM PC","16.7 / 32.0 GB"),
                pair("Commit","21.5 / 42.0 GB"),
                pair("VRAM total","6.4 / 6.6 / 6.8 GB"),
                pair("Memória compartilhada","0.1 / 16.0 GB"),
                pair("GPU", "80%"),
                pair("CPU", "55%"),
                Row {
                    band: Band::Meter {
                        parts: vec![(30000, [80, 160, 250])],
                        mark: Some(40000),
                        thick: 6,
                    },
                    spans: vec![],
                },
                Row {
                    band: Band::Pool {
                        share: 30000,
                        colour: [80, 160, 250],
                    },
                    spans: vec![span("Streaming"), span("2 GB")],
                },
                pair("F9", "Ocultar"),
            ],
        }
    }
    #[test]
    fn hud_raster_has_straight_alpha_and_can_export_preview() {
        for compact in [false, true] {
            let panel = sample(compact);
            let pic = raster(&panel, Look::perf(1.0));
            assert!(pic.pixels.iter().filter(|p|p[3]==170).count() > pic.pixels.len()/2);
            for (w,h) in [(1280,720),(1920,1080),(2560,1440),(3840,2160)] {
                let fit=fit(&panel,w,h,1.0,12).unwrap();
                let (width,height)=size(&panel,&fit);
                assert!(fit.px(width+24)<=w && fit.px(height+24)<=h);
            }
            assert!(pic.pixels.iter().any(|p| p[3] == 255));
            // Header and FG badge are deliberately neutral even with the default accent.
            assert!(pic.pixels[..pic.width as usize * pic.height.min(77) as usize].iter().all(|p|p[0]==p[1] && p[1]==p[2]));
            assert!(pic.pixels.iter().any(|p| p[3] == 0));
            assert!(pic.pixels.iter().any(|p| p[3] > 170 && p[3] < 255));
            if !compact {
                if let Some(path) = std::env::var_os("LARP_HUD_PREVIEW_PAM") {
                    let started=std::time::Instant::now();
                    for _ in 0..20 {std::hint::black_box(raster(&panel, Look::perf(1.0)));}
                    println!("20 detailed HUD rasters: {:?}",started.elapsed());
                    use std::io::Write;
                    let mut f = std::fs::File::create(path).unwrap();
                    write!(f, "P7\nWIDTH {}\nHEIGHT {}\nDEPTH 4\nMAXVAL 255\nTUPLTYPE RGB_ALPHA\nENDHDR\n", pic.width, pic.height).unwrap();
                    for pixel in &pic.pixels {
                        f.write_all(pixel).unwrap();
                    }
                }
            }
        }
    }
}
