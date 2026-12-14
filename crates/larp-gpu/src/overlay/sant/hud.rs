//! F9: compact strip and a detailed, translucent telemetry panel.
use super::*;

const WIDTH: i32 = 365;
const BAR: i32 = 536;
pub(super) struct Layout {
    pub size: (u32, u32),
}

struct Data<'a> {
    rate: &'a str,
    ms: &'a str,
    rows: &'a [Row],
}
impl<'a> Data<'a> {
    fn read(panel: &'a Panel) -> Self {
        let head = &panel.rows[1].spans;
        Self {
            rate: &head[0].text,
            ms: head.get(2).map_or("— ms", |s| s.text.as_str()),
            rows: &panel.rows[2..panel.rows.len() - 1],
        }
    }
    fn value(&self, label: &str) -> Option<&'a str> {
        self.rows
            .iter()
            .find(|r| r.spans.first().is_some_and(|s| s.text == label))
            .and_then(|r| r.spans.get(1))
            .map(|s| s.text.as_str())
    }
    fn get(&self, label: &str) -> &'a str {
        self.value(label).unwrap_or("—")
    }
    fn pools(&self) -> impl Iterator<Item = &'a Row> + '_ {
        self.rows
            .iter()
            .filter(|r| matches!(r.band, Band::Pool { .. }))
    }
    fn chart(&self) -> &'a [(u8, Tone)] {
        self.rows
            .iter()
            .find_map(|r| {
                if let Band::Bars(ref b) = r.band {
                    Some(b.as_slice())
                } else {
                    None
                }
            })
            .unwrap_or(&[])
    }
}

pub(super) fn layout(panel: &Panel, wide: bool, compact: bool) -> Layout {
    if compact {
        return Layout {
            size: (BAR as u32, 34),
        };
    }
    let d = Data::read(panel);
    let memory = 160 + d.pools().count() as i32 * 19;
    let h = if wide {
        650.max(memory + 40)
    } else {
        626 + memory
    };
    Layout {
        size: ((if wide { WIDTH * 2 } else { WIDTH }) as u32, h as u32),
    }
}
fn graph(c: &mut Canvas<'_, '_>, x: i32, y: i32, w: i32, h: i32, bars: &[(u8, Tone)], top: f32) {
    c.rect(x, y, w, h, [32; 3]);
    if top >= 33.33 && h > 25 {
        let line = y + h - (33.33 / top * h as f32) as i32;
        c.rect(x, line, w, 1, [93; 3]);
        c.label(
            x + 3,
            (line - 6).max(y + 7),
            60,
            10,
            c.p.fg_muted,
            "33,3 ms",
        );
    }
    let mut old = None;
    for (i, (value, _)) in bars.iter().enumerate() {
        let pt = (
            x + (i as i32 * (w - 1) / bars.len().saturating_sub(1).max(1) as i32),
            y + h - 1 - (i32::from(*value) * (h - 1) / 255),
        );
        if let Some(prev) = old {
            c.line(prev, pt, 1.3, [175; 3]);
        }
        old = Some(pt);
    }
}
fn row(c: &mut Canvas<'_, '_>, x: i32, y: i32, label: &str, value: &str) {
    c.label(x, y, 161, 13, c.p.fg_muted, label);
    c.right(
        x + WIDTH - 32,
        y,
        171,
        -14,
        c.p.fg,
        &value.replace('.', ","),
    );
}
fn heading(c: &mut Canvas<'_, '_>, x: i32, y: i32, label: &str) {
    c.label(x, y, 130, -11, c.p.fg_muted, label);
    c.rect(x + 132, y, WIDTH - 164, 1, c.p.border_strong);
}
fn usage(c: &mut Canvas<'_, '_>, x: i32, y: i32, value: &str) {
    let pct = value
        .trim_end_matches('%')
        .trim()
        .parse::<f32>()
        .ok()
        .filter(|n| n.is_finite())
        .unwrap_or(0.0)
        .clamp(0.0, 100.0);
    c.rect(x, y, WIDTH - 32, 3, c.p.surface_hover);
    c.rect(x, y, ((WIDTH - 32) as f32 * pct / 100.0) as i32, 3, c.p.fg);
}
fn strip(c: &mut Canvas<'_, '_>, d: &Data<'_>) {
    c.label(12, 17, 76, -16, c.p.fg, &format!("{} FPS", d.rate));
    if let Some(shown) = d.value("FPS apresentados") {
        c.label(90, 17, 76, -14, [203; 3], &format!("FG {shown}"));
    } else {
        c.label(96, 17, 75, -14, c.p.fg, &d.ms.replace('.', ","));
    }
    c.label(
        180,
        17,
        102,
        14,
        c.p.fg_muted,
        &format!(
            "1% {}",
            d.get("1% mais lentos")
                .split_whitespace()
                .next()
                .unwrap_or("—")
        ),
    );
    graph(c, 290, 7, 100, 20, d.chart(), 33.33);
    c.right(525, 17, 125, 14, c.p.fg, &format!("GPU {}", d.get("GPU")));
}
pub(super) fn paint(c: &mut Canvas<'_, '_>, panel: &Panel, wide: bool, compact: bool) {
    let d = Data::read(panel);
    if compact {
        strip(c, &d);
        return;
    }
    let x = 16;
    c.label(x, 20, 140, -12, [214; 3], "SANT-VI NEXT");
    let names = format!("{} · {}", d.get("Nome CPU"), d.get("Nome GPU"));
    c.right(WIDTH - 16, 20, 224, 11, c.p.fg_muted, &names);
    c.label(x, 55, 110, -40, c.p.fg, d.rate);
    let fps_x = (x + c.units(d.rate, -40) + 8).min(120);
    c.label(fps_x, 62, 42, -14, [214; 3], "FPS");
    if let Some(shown) = d.value("FPS apresentados") {
        c.rect(165, 47, 74, 22, [49; 3]);
        c.label(174, 58, 62, -14, [203; 3], &format!("FG {shown}"));
    }
    c.right(WIDTH - 16, 59, 100, -18, c.p.fg, &d.ms.replace('.', ","));
    let top = d
        .value("Tempo de quadro")
        .and_then(|v| v.split('–').nth(1))
        .and_then(|v| v.trim().split_whitespace().next())
        .and_then(|v| v.parse::<f32>().ok())
        .unwrap_or(33.33);
    graph(c, x, 78, WIDTH - 32, 50, d.chart(), top);
    heading(c, x, 145, "DESEMPENHO");
    for (i, (label, key)) in [
        ("1% low", "1% mais lentos"),
        ("0,1% low", "0,1% mais lentos"),
        ("pior quadro", "Quadro mais longo"),
        ("PSOs prontos / comp.", "Pipelines"),
    ]
    .iter()
    .enumerate()
    {
        row(c, x, 164 + i as i32 * 19, label, d.get(key));
    }
    row(
        c,
        x,
        240,
        "Reflex / Warp",
        &format!("{} / {}", d.get("Reflex"), d.get("Warp")),
    );
    heading(c, x, 263, "GPU / CPU");
    row(c, x, 282, "GPU", d.get("GPU"));
    usage(c, x, 291, d.get("GPU"));
    row(c, x, 307, "clock GPU", d.get("GPU clock"));
    row(c, x, 326, "temperatura", d.get("Temperatura"));
    row(c, x, 345, "clock VRAM", d.get("Clock VRAM"));
    row(c, x, 364, "ventoinha", d.get("Ventoinha"));
    row(c, x, 383, "potência", d.get("Potência"));
    row(c, x, 402, "CPU", d.get("CPU"));
    usage(c, x, 411, d.get("CPU"));
    row(c, x, 427, "clock CPU", d.get("Clock CPU"));
    row(
        c,
        x,
        446,
        "núcleo mais ocupado",
        d.get("Núcleo mais ocupado"),
    );
    row(
        c,
        x,
        465,
        "thread mais ocupada",
        d.get("Thread mais ocupada"),
    );
    row(c, x, 484, "CPU do jogo", d.get("CPU do jogo"));
    row(c, x, 503, "cópias", d.get("Cópias"));
    heading(c, x, 526, "IMAGEM");
    row(c, x, 545, "render / escala", d.get("Render"));
    row(c, x, 564, "saída", d.get("Saída"));
    row(c, x, 583, "upscaler", d.get("Upscaler"));
    row(c, x, 602, "RR", d.get("RR"));
    row(c, x, 621, "geração de quadros", d.get("FG"));
    let (mx, my) = if wide { (WIDTH + 16, 20) } else { (x, 653) };
    heading(c, mx, my, "MEMÓRIA");
    row(c, mx, my + 19, "RAM jogo", d.get("RAM"));
    row(c, mx, my + 38, "RAM PC / total", d.get("RAM PC"));
    row(c, mx, my + 57, "commit", d.get("Commit"));
    row(c, mx, my + 76, "VRAM / alvo / budget", d.get("VRAM total"));
    let width = WIDTH - 32;
    c.rect(mx, my + 88, width, 7, c.p.surface_hover);
    if let Some((parts, mark)) = d.rows.iter().find_map(|r| {
        if let Band::Meter {
            ref parts,
            ref mark,
            ..
        } = r.band
        {
            Some((parts, mark))
        } else {
            None
        }
    }) {
        let mut at = 0;
        let mut sum = 0;
        for (share, color) in parts {
            sum += i32::from(*share);
            let n = (width * sum / 65535).min(width) - at;
            if n > 0 {
                c.rect(mx + at, my + 88, n, 7, *color);
                at += n;
            }
        }
        if let Some(mark) = mark {
            let at = mx + (width * i32::from(*mark) / 65535).min(width - 1);
            c.rect(at, my + 86, 1, 11, c.p.fg);
        }
    }
    let mut y = my + 109;
    for r in d.pools() {
        if let Band::Pool { colour, .. } = r.band {
            c.disc(mx + 3, y, 3, colour);
        }
        c.label(mx + 12, y, 200, 13, c.p.fg_muted, &r.spans[0].text);
        c.right(
            mx + width,
            y,
            110,
            -13,
            c.p.fg,
            &r.spans[1].text.replace('.', ","),
        );
        y += 19;
    }
    row(c, mx, y, "compartilhada", d.get("Memória compartilhada"));
}
