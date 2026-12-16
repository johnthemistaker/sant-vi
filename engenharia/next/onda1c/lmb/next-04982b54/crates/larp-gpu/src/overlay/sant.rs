//! Pixel layout for the F9 and F10 panels. All geometry is in design pixels,
//! text is measured and rasterized at the final output resolution.
mod hud;
mod menu;
mod typeface;

use super::{Band, Look, OverlayPalette, Panel, Picture, Row, TableFill, Tone, blend, palette};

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
    let p = palette(true);
    let (w, h) = size(panel, &look);
    let (width, height) = (look.px(w), look.px(h));
    typeface::draw(|face| {
        face.mono = matches!(panel.rows[0].band, Band::Masthead { .. });
        let mut c = Canvas {
            pic: Picture {
                width,
                height,
                pixels: vec![p.bg; (width * height) as usize],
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
            self.pic.pixels[(at + left) as usize..(at + right) as usize].fill(color);
        }
    }

    fn dot(&mut self, x: i32, y: i32, color: Color, alpha: f32) {
        if x < 0 || y < 0 || x >= self.pic.width as i32 || y >= self.pic.height as i32 {
            return;
        }
        let pixel = &mut self.pic.pixels[y as usize * self.pic.width as usize + x as usize];
        *pixel = if alpha >= 1.0 {
            color
        } else {
            blend(*pixel, color, alpha)
        };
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
            let origin = left + g.x;
            let pitch = self.pic.width as i32;
            for (dy, row) in g.mask.chunks(g.stride).enumerate() {
                let y = top + g.y + dy as i32;
                if y < 0 || y >= self.pic.height as i32 {
                    continue;
                }
                for (dx, &coverage) in row.iter().enumerate() {
                    let x = origin + dx as i32;
                    if coverage == 0 || x < 0 || x >= end.min(pitch) {
                        continue;
                    }
                    let dst = &mut self.pic.pixels[(y * pitch + x) as usize];
                    let a = u32::from(coverage.min(64));
                    *dst = std::array::from_fn(|i| {
                        ((u32::from(dst[i]) * (64 - a) + u32::from(color[i]) * a + 32) >> 6) as u8
                    });
                }
            }
            left += g.advance;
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
                let value = if d > 0. {
                    blend(border, [5, 7, 9], d.min(1.))
                } else {
                    blend(border, p.bg, (-d - 0.45).clamp(0., 1.))
                };
                for (u, v) in [
                    (x, y),
                    (width - 1 - x, y),
                    (x, height - 1 - y),
                    (width - 1 - x, height - 1 - y),
                ] {
                    self.dot(u, v, value, 1.);
                }
            }
        }
    }
}
