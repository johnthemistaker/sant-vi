//! Two F9 density levels share the same samples, measured on the CPU.
use super::*;

const WIDTH: i32 = 300;
const BAR: i32 = 536;

pub(super) struct Layout {
    pub size: (u32, u32),
}
struct Data<'a> {
    rate: &'a str,
    ms: String,
    shown: Option<&'a str>,
    chart: &'a [(u8, Tone)],
    rows: &'a [Row],
}
impl<'a> Data<'a> {
    fn read(panel: &'a Panel) -> Self {
        let head = &panel.rows[1].spans;
        let rows = &panel.rows[2..panel.rows.len() - 1];
        let chart = rows
            .iter()
            .find_map(|r| match &r.band {
                Band::Bars(v) => Some(v.as_slice()),
                _ => None,
            })
            .unwrap_or(&[]);
        let shown = rows
            .first()
            .filter(|r| r.band == Band::Plain)
            .map(|r| r.spans[1].text.as_str());
        Self {
            rate: &head[0].text,
            ms: head
                .get(2)
                .map_or_else(|| "— ms".into(), |s| s.text.replace('.', ",")),
            shown,
            chart,
            rows,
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
    fn vram(&self) -> &'a str {
        self.value("VRAM total").unwrap_or("—")
    }
    fn warp_height(&self) -> i32 {
        22 * ["Frame Warp", "Aval. / Present / falhas", "Entrada / giro"]
            .iter()
            .filter(|k| self.value(k).is_some())
            .count() as i32
    }
    fn extra_lines(&self) -> i32 {
        i32::from(self.value("Memória compartilhada").is_some())
    }
}

pub(super) fn layout(panel: &Panel, wide: bool, compact: bool) -> Layout {
    if compact {
        return Layout {
            size: (BAR as u32, 34),
        };
    }
    let data = Data::read(panel);
    let memory = 51 + 26 * (data.pools().count() as i32 + data.extra_lines());
    let h = if wide {
        341.max(memory + 19) + 84
    } else {
        321 + memory + 84
    };
    Layout {
        size: (
            (if wide { 2 * WIDTH } else { WIDTH }) as u32,
            (h + data.warp_height()) as u32,
        ),
    }
}

fn graph(c: &mut Canvas<'_, '_>, x: i32, y: i32, w: i32, h: i32, bars: &[(u8, Tone)]) {
    let ink = c.p.ok;
    let mut previous = None;
    let n = bars.len();
    if n < 2 {
        c.rect(x, y + h / 2, w, 1, c.p.border_strong);
        return;
    }
    for (i, &(v, _)) in bars.iter().enumerate() {
        let here = (
            x + (i as i32 * (w - 1) / (n - 1) as i32),
            y + h - i32::from(v) * h / 255,
        );
        if let Some(old) = previous {
            c.line(old, here, 1.0, ink);
        }
        previous = Some(here);
    }
}

fn metric(c: &mut Canvas<'_, '_>, x: i32, w: i32, label: &str, value: &str, unit_first: bool) {
    let p = c.p;
    let (left, right, before) = if unit_first {
        (label, value, true)
    } else {
        (value, label, false)
    };
    let mut em = 13;
    while em > 10 && c.units(left, em) + c.units(right, em) + 6 > w {
        em -= 1;
    }
    let space = if left.is_empty() || right.is_empty() {
        0
    } else {
        c.units(" ", em)
    };
    let a = c.units(left, em);
    let b = c.units(right, em);
    let at = x + ((w - a - b - space) / 2).max(0);
    c.label(
        at,
        17,
        a.min(w),
        em,
        if before { p.fg_muted } else { p.fg },
        left,
    );
    c.label(
        at + a + space,
        17,
        (x + w - at - a - space).max(0),
        em,
        if before { p.fg } else { p.fg_muted },
        right,
    );
}

fn strip(c: &mut Canvas<'_, '_>, d: &Data<'_>) {
    for x in [62, 132, 212, 330, 466] {
        c.rect(x, 10, 1, 14, c.p.border_strong);
    }
    metric(c, 3, 58, "FPS", d.rate, false);
    metric(c, 63, 68, "ms", d.ms.trim_end_matches(" ms"), false);
    metric(
        c,
        133,
        78,
        "1% MÍN",
        d.get("1% mais lentos")
            .split_whitespace()
            .next()
            .unwrap_or("—"),
        true,
    );
    graph(c, 224, 10, 94, 14, d.chart);
    metric(c, 331, 134, "VRAM", &d.get("VRAM").replace('.', ","), true);
    metric(c, 467, 68, "GPU", d.get("GPU"), true);
}

pub(super) fn paint(c: &mut Canvas<'_, '_>, panel: &Panel, wide: bool, compact: bool) {
    let p = c.p;
    let d = Data::read(panel);
    if compact {
        strip(c, &d);
        return;
    }
    let (w, h) = layout(panel, wide, false).size;
    let (w, h) = (w as i32, h as i32);
    let end = WIDTH - 18;
    let big = if d.rate.len() > 3 { -32 } else { -47 };
    c.label(17, 40, 111, big, p.fg, d.rate);
    let x_fps = 24 + c.units(d.rate, big);
    c.label(x_fps, 31, 54, -20, p.fg, "FPS");
    c.right(
        end,
        if d.shown.is_some() { 31 } else { 40 },
        125,
        -17,
        p.fg,
        &d.ms,
    );
    if let Some(n) = d.shown {
        c.right(end, 51, 134, 15, p.fg_muted, &format!("{n} exibidos"));
    }
    graph(c, 18, 87, WIDTH - 36, 35, d.chart);
    for (i, (tag, key)) in [("1%", "1% mais lentos"), ("0,1%", "0,1% mais lentos")]
        .iter()
        .enumerate()
    {
        let y = 151 + i as i32 * 26;
        c.label(18, y, 54, 17, p.fg_muted, tag);
        let val = d.get(key).replace('.', ",").replace("  ·  ", " · ");
        c.label(75, y, 207, -17, p.fg, &val);
    }
    c.rect(18, 201, WIDTH - 36, 1, p.border_strong);
    for (i, k) in ["GPU", "CPU", "RAM"].iter().enumerate() {
        let y = 226 + i as i32 * 26;
        c.label(18, y, 52, 17, p.fg_muted, k);
        let v = d
            .get(k)
            .split(" ·")
            .next()
            .unwrap_or("—")
            .trim()
            .replace('.', ",");
        c.label(75, y, 113, -17, p.fg, &v);
        if i == 1
            && let Some(n) = d.value("Thread mais ocupada")
        {
            let x = 75 + c.units(&v, -17) + 7;
            c.label(x, y, end - x, 17, p.ok, &format!("· máx {n}"));
        }
    }
    let (x, y) = if wide {
        c.rect(WIDTH, 15, 1, h - 106, p.border);
        (WIDTH + 18, 32)
    } else {
        c.rect(18, 303, WIDTH - 36, 1, p.border_strong);
        (18, 329)
    };
    let edge = x + WIDTH - 36;
    c.label(x, y, 55, 17, p.fg_muted, "VRAM");
    c.label(x + 57, y, 205, -17, p.fg, &d.vram().replace('.', ","));
    let width = WIDTH - 36;
    c.rect(x, y + 17, width, 13, p.surface_hover);
    if let Some((parts, mark)) = d.rows.iter().find_map(|r| match &r.band {
        Band::Meter { parts, mark, .. } => Some((parts, mark)),
        _ => None,
    }) {
        let at = |n: u16| (width * i32::from(n) / 65535).min(width - 1);
        if let Some((n, colour)) = parts.first() {
            c.rect(x, y + 17, at(*n), 13, *colour);
        }
        if let Some(m) = mark {
            let u = x + at(*m).clamp(2, width - 3);
            c.rect(u - 2, y + 15, 5, 17, p.bg);
            c.rect(u, y + 14, 1, 19, p.fg);
        }
    }
    let mut at = y + 53;
    for r in d.pools() {
        c.label(x, at, 162, 17, p.fg_muted, &r.spans[0].text);
        c.right(edge, at, 100, -17, p.fg, &r.spans[1].text.replace('.', ","));
        at += 26;
    }
    if let Some(shared) = d.value("Memória compartilhada") {
        c.label(x, at, 154, 16, p.fg_muted, "Compartilhada");
        c.right(
            edge,
            at,
            108,
            -16,
            p.fg,
            &shared
                .split(" /")
                .next()
                .map_or_else(|| "—".to_owned(), |v| format!("{} GB", v.replace('.', ","))),
        );
    }
    let end = if wide { w - 18 } else { edge };
    let origin = if wide { WIDTH + 18 } else { 18 };
    let base = h - 77 - d.warp_height();
    c.rect(origin, base, WIDTH - 36, 1, p.border_strong);
    c.label(origin, base + 25, 55, 17, p.fg_muted, "PSOs");
    let ready = d.get("Pipelines");
    let off = origin + 55;
    let stat = d
        .value("Compilação")
        .map(|v| {
            let mut words = v.split_whitespace();
            let active = words.next().unwrap_or("0");
            if active == "0" {
                format!("· {} fila", words.nth(2).unwrap_or("0"))
            } else {
                format!("· {active} comp.")
            }
        })
        .unwrap_or_default();
    let mut em = 17;
    while em > 12 && c.units(ready, -em) + c.units(&stat, -em) + 5 > end - off {
        em -= 1;
    }
    let a = c.units(ready, -em);
    c.label(off, base + 25, a + 1, -em, p.fg, ready);
    if !stat.is_empty() {
        c.label(
            off + a + 5,
            base + 25,
            end - off - a - 4,
            -em,
            p.warn,
            &stat,
        );
    }
    if let Some(phase) = d.value("Frame Warp") {
        c.label(
            origin,
            base + 49,
            263,
            14,
            p.fg,
            &format!("Reflex 2 · {phase}"),
        );
        if let Some(counts) = d.value("Aval. / Present / falhas") {
            c.label(
                origin,
                base + 71,
                263,
                13,
                p.fg_muted,
                &format!("Aval./Present/falhas  {counts}"),
            );
        }
        if let Some(turn) = d.value("Entrada / giro") {
            c.label(
                origin,
                base + 93,
                263,
                14,
                p.fg,
                &format!("Entrada / giro   {turn}"),
            );
        }
    }
    let base = base + d.warp_height();
    {
        c.label(origin, base + 51, 150, 17, p.fg_muted, "Pior quadro");
        let ms = d
            .get("Quadro mais longo")
            .split('·')
            .next_back()
            .unwrap_or("—")
            .trim()
            .replace('.', ",");
        c.right(end, base + 51, 113, -17, p.fg, &ms);
    }
}
