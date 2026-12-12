use super::*;

const WIDTH: i32 = 392;

pub(super) struct Layout {
    pub size: (u32, u32),
    split: usize,
    tail: usize,
}

fn height(row: &Row) -> i32 {
    match row.band {
        Band::Section => 39,
        Band::Bars(_) => 76,
        Band::Meter { .. } | Band::Pool { .. } => 21,
        _ => 25,
    }
}

fn metrics(panel: &Panel) -> (&[Row], Option<&str>) {
    let presented = matches!(panel.rows[2].band, Band::Plain);
    let start = if presented { 3 } else { 2 };
    (
        &panel.rows[start..panel.rows.len() - 1],
        presented.then(|| panel.rows[2].spans[1].text.as_str()),
    )
}

pub(super) fn layout(panel: &Panel, wide: bool, compact: bool) -> Layout {
    if compact {
        return Layout {
            size: (346, 155),
            split: 0,
            tail: 0,
        };
    }
    let (rows, _) = metrics(panel);
    let split = if wide {
        rows.iter()
            .position(|r| matches!(r.band, Band::Meter { .. }))
            .map(|i| i.saturating_sub(1))
            .unwrap_or_else(|| {
                rows.iter()
                    .enumerate()
                    .skip(2)
                    .find(|(_, r)| r.band == Band::Section)
                    .map_or(rows.len(), |(i, _)| i)
            })
    } else {
        rows.len()
    };
    let left = 122 + rows[..split].iter().map(height).sum::<i32>();
    let right = 16 + rows[split..].iter().map(height).sum::<i32>();
    // Keep each section together. If the pool list dominates the right
    // column, put the final section in the free space below the CPU data.
    let mut tail = rows.len();
    let mut body = left.max(right);
    if wide && right > left {
        for i in (split..rows.len())
            .rev()
            .filter(|&i| rows[i].band == Band::Section)
        {
            let moved = rows[i..].iter().map(height).sum::<i32>();
            let new_height = (left + moved).max(right - moved);
            if new_height < body {
                tail = i;
                body = new_height;
            }
        }
    }
    Layout {
        size: (
            (if wide { 2 * WIDTH } else { WIDTH }) as u32,
            (body + 53) as u32,
        ),
        split,
        tail,
    }
}

pub(super) fn paint(c: &mut Canvas<'_, '_>, panel: &Panel, wide: bool, compact: bool) {
    let p = c.p;
    let Layout {
        size: (w, h),
        split,
        tail,
    } = layout(panel, wide, compact);
    let (w, h) = (w as i32, h as i32);
    let head = &panel.rows[1].spans;
    let hint = &panel.rows.last().unwrap().spans;
    let (rows, presented) = metrics(panel);
    let rate = &head[0].text;
    let time = head
        .get(2)
        .map_or("—", |v| v.text.as_str())
        .replace('.', ",");
    let end = if compact { w - 16 } else { WIDTH - 20 };
    if compact {
        c.rect(0, 0, 4, h, p.accent);
        let em = if rate.len() > 3 { -32 } else { -41 };
        c.label(17, 28, 89, em, p.fg, rate);
        c.label(17, 59, 95, -15, p.fg_muted, "FPS reais");
        if let Band::Bars(bars) = &rows[0].band {
            graph(c, 109, 14, 110, 50, bars);
        }
        c.right(end, 22, 105, -20, p.ok, &time);
        if let Some(n) = presented {
            c.right(end, 50, 111, -15, p.fg, &format!("{n} exibidos"));
        }
        c.label(18, 89, 143, 16, p.fg_muted, &rows[1].spans[0].text);
        c.right(
            end,
            89,
            166,
            -16,
            p.fg,
            &rows[1].spans[1].text.replace('.', ","),
        );
        c.rect(16, 109, w - 32, 1, p.border);
        let next = c.key(17, 132, &hint[0].text, 14);
        c.label(next + 9, 132, 180, 15, p.fg_muted, &hint[1].text);
        c.right(end, 132, 85, -15, p.accent, "SANT-VI");
        return;
    }
    c.rect(0, 0, WIDTH, 122, p.bg_elevated);
    c.brand(22, 27);
    c.right(end, 27, 193, -14, p.fg_muted, &panel.rows[0].spans[1].text);
    c.label(
        18,
        80,
        114,
        if rate.len() > 3 { -38 } else { -58 },
        p.fg,
        rate,
    );
    let offset = 20
        + c.units(rate, if rate.len() > 3 { -38 } else { -58 })
            .min(114)
        + 10;
    c.label(offset, 72, 105, -17, p.fg, &head[1].text);
    c.label(offset, 96, 105, -17, p.ok, &time);
    if let Some(n) = presented {
        c.right(end, 70, 130, -30, p.accent, n);
        c.right(end, 101, 149, 15, p.fg_muted, "FPS apresentados");
    }
    if wide {
        c.rect(WIDTH, 12, 1, h - 66, p.border);
    }
    let mut offsets = [122, 16];
    for (i, row) in rows.iter().enumerate() {
        let col = usize::from((split..tail).contains(&i));
        let x = 20 + WIDTH * col as i32;
        let y = offsets[col];
        let w = WIDTH - 40;
        let h = height(row);
        let mid = y + h / 2;
        let end = x + w;
        match &row.band {
            Band::Bars(bars) => graph(c, x, y + 3, w, h - 14, bars),
            Band::Meter { parts, mark, .. } => {
                c.rect(x, mid - 4, w, 8, p.surface);
                let at = |v: i32| x + w * v.min(65535) / 65535;
                let mut pos = 0;
                for &(n, color) in parts {
                    let next = pos + i32::from(n);
                    c.rect(at(pos), mid - 4, at(next) - at(pos), 8, color);
                    pos = next;
                }
                if let Some(m) = mark {
                    c.rect(at(i32::from(*m)) - 1, mid - 7, 2, 14, p.fg);
                }
            }
            Band::Pool { share, colour } => {
                c.label(x, mid, 159, 15, p.fg_muted, &row.spans[0].text);
                c.rect(x + 166, mid - 2, 112, 4, p.surface);
                c.rect(
                    x + 166,
                    mid - 2,
                    (112 * i32::from(*share) / 65535).max(2),
                    4,
                    *colour,
                );
                c.right(
                    end,
                    mid,
                    72,
                    -15,
                    p.fg,
                    &row.spans[1].text.replace('.', ","),
                );
            }
            Band::Section => {
                let label = &row.spans[0].text;
                let extra = &row.spans[1].text;
                c.label(x, mid + 2, 188, -19, p.accent, label);
                let start = x + c.units(label, -19) + 13;
                let gap = if extra.is_empty() {
                    0
                } else {
                    c.units(extra, 15) + 12
                };
                c.rect(start, mid + 2, end - start - gap, 1, p.border_strong);
                c.right(end, mid + 2, 145, 15, p.fg_muted, extra);
            }
            _ => {
                let v = &row.spans[1];
                let ink = match v.tone {
                    Tone::Later | Tone::Fixed => p.warn,
                    Tone::Now => p.ok,
                    _ => p.fg,
                };
                let text = &v.text.replace('.', ",");
                let value_width = c.units(text, -16).min(200) + 3;
                c.label(
                    x,
                    mid,
                    w - value_width - 7,
                    16,
                    p.fg_muted,
                    &row.spans[0].text,
                );
                c.right(end, mid, value_width, -16, ink, text);
            }
        }
        offsets[col] += h;
    }
    c.rect(0, h - 44, w, 44, p.bg_elevated);
    let next = c.key(20, h - 22, &hint[0].text, 15);
    c.label(next + 10, h - 22, 215, 16, p.fg_muted, &hint[1].text);
}

fn graph(c: &mut Canvas<'_, '_>, x: i32, y: i32, w: i32, h: i32, bars: &[(u8, Tone)]) {
    let p = c.p;
    for i in 0..=3 {
        c.rect(x, y + h * i / 3, w, 1, p.border);
    }
    let base = y + h;
    let mut prev = None;
    for (i, &(value, _)) in bars.iter().rev().enumerate() {
        let u = x + w - (i as i32 * w / 120);
        let v = base - i32::from(value) * h / 255;
        if let Some((a, b)) = prev {
            for col in u..a {
                let top = v + (b - v) * (col - u) / (a - u);
                c.rect(col, top, 1, base - top, blend(p.bg, p.ok, 0.16));
            }
            c.line((u, v), (a, b), 1.9, p.ok);
        }
        prev = Some((u, v));
    }
    for (i, &(value, tone)) in bars.iter().rev().enumerate() {
        if tone == Tone::Fixed {
            c.disc(
                x + w - (i as i32 * w / 120),
                base - i32::from(value) * h / 255,
                if w > 200 { 3 } else { 2 },
                p.accent,
            );
        }
    }
}
