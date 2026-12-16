//! A single scan path: current tab, ten values, focused help, controls.
use super::*;

fn arrow(c: &mut Canvas<'_, '_>, x: i32, y: i32, left: bool, ink: Color) {
    let dx = if left { 3 } else { -3 };
    c.path(&[(x + dx, y - 5), (x - dx, y), (x + dx, y + 5)], 1.45, ink);
}
fn human(value: &str) -> &str {
    let clean = value
        .strip_prefix("< ")
        .and_then(|v| v.strip_suffix(" >"))
        .unwrap_or(value);
    clean
        .strip_prefix("Padrão (")
        .and_then(|s| s.strip_suffix(')'))
        .unwrap_or(clean)
}
fn fitted(c: &mut Canvas<'_, '_>, s: &str, width: i32, em: i32) -> i32 {
    let mut n = em;
    while n > 13 && c.units(s, n) > width {
        n -= 1;
    }
    n
}

pub(super) fn paint(c: &mut Canvas<'_, '_>, panel: &Panel) {
    let p = c.p;
    let tabs = &panel.rows[0];
    let Band::Tabs {
        active,
        first,
        selected,
        total,
    } = tabs.band
    else {
        return;
    };
    let (body, footer) = panel.rows[1..].split_at(panel.rows.len() - 3);
    let detail = &footer[0].spans;
    let editing = detail[0].tone == Tone::Later;
    let (left, end) = (32, 576);
    c.rect(left, 65, end - left, 1, p.border);
    let mut x = left;
    for (i, tab) in tabs.spans.iter().take(3).enumerate() {
        let text = tab.text.to_uppercase();
        let ink = if i == active { p.fg } else { p.fg_subtle };
        let width = c.units(&text, -15);
        c.label(x, 43, width + 1, -15, ink, &text);
        if i == active {
            c.rect(x, 64, width, 2, p.fg);
        }
        x += width + 32;
    }
    if editing {
        c.right(end, 43, 202, -13, p.fg, &detail[0].text);
    } else if first > 0 || active != 0 {
        c.right(
            end,
            43,
            110,
            14,
            p.fg_subtle,
            &format!("{} / {}", selected + 1, total),
        );
    }
    let mut focus = None;
    for (index, row) in body.iter().enumerate() {
        let Band::Option(fill) = row.band else {
            continue;
        };
        let focused = fill != TableFill::Plain;
        let hot = fill == TableFill::Input;
        let lock = row.spans[2].tone == Tone::Fixed;
        let y = 101 + index as i32 * 35;
        if focused {
            focus = Some(&row.spans);
            let color = if hot { p.surface_hover } else { p.surface };
            c.rect(left + 2, y - 17, end - left - 4, 34, color);
            c.rect(left, y - 15, end - left, 30, color);
            c.rect(left, y - 16, 3, 32, p.fg);
        }
        let ink = if focused { p.fg } else { p.ok };
        let tint = if focused { p.fg } else { p.fg_muted };
        let name = &row.spans[0].text;
        let raw = &row.spans[1].text;
        let value = if hot {
            raw.strip_prefix("< ")
                .and_then(|v| v.strip_suffix(" >"))
                .unwrap_or(raw)
        } else {
            human(raw)
        };
        let em = fitted(c, value, 218, 16);
        let em = if hot { -em } else { em };
        let need = (c.units(value, em) + 5).min(218);
        let x = 538 - need;
        let space = x - 46 - 32;
        let label_size = fitted(c, name, space, 16);
        c.label(46, y, space, label_size, ink, name);
        c.right(538, y, need, em, tint, value);
        if lock {
            c.path(
                &[
                    (552, y - 1),
                    (552, y - 5),
                    (555, y - 7),
                    (558, y - 7),
                    (561, y - 5),
                    (561, y - 1),
                ],
                1.25,
                tint,
            );
            c.rect(551, y - 1, 11, 8, tint);
        } else if !value.is_empty() && row.spans[2].text != "Captura" {
            arrow(c, x - 12, y, true, tint);
            arrow(c, 556, y, false, tint);
        }
    }
    c.rect(left, 450, end - left, 1, p.border);
    // Real status takes precedence over a long description; never replace
    // the action instructions when changing, locking or capturing a key.
    let status = if detail[2].text.starts_with("Valor fixado")
        && detail[3].text.starts_with("Valor fixado")
    {
        ""
    } else {
        detail[3].text.as_str()
    };
    let effect = &detail[2].text;
    let note = &detail[1].text;
    let mut description = note.clone();
    if let Some(row) = focus {
        let value = human(&row[1].text);
        if c.units(value, 13) > 218 || c.units(&row[0].text, 13) > 280 {
            description = format!("{} · {}. {}", row[0].text, value, note);
        }
    }
    let mut em = 14;
    let width = end - left;
    let mut blocks;
    loop {
        blocks = [
            c.wrap(&description, width, em, 6),
            c.wrap(effect, width, em, 4),
            c.wrap(status, width, em, 3),
        ];
        if blocks.iter().map(Vec::len).sum::<usize>() <= 4 || em <= 12 {
            break;
        }
        em -= 1;
    }
    let mut left_lines = 4usize;
    for i in [2, 1, 0] {
        let max = left_lines
            .saturating_sub(blocks[..i].iter().filter(|z| !z.is_empty()).count())
            .max(1);
        if blocks[i].len() > max {
            blocks[i] = c.wrap([description.as_str(), effect, status][i], width, em, max);
        }
        left_lines = left_lines.saturating_sub(blocks[i].len());
    }
    let mut y = 471;
    for (block, color) in blocks.iter().zip([p.ok, p.fg_muted, p.fg]) {
        for line in block {
            c.label(left, y, width, em, color, line);
            y += 16;
        }
    }
    let mut x = left;
    let hints = &footer[1].spans;
    for pair in hints.chunks_exact(2) {
        let key = pair[0].text.as_str();
        if key == "F10" {
            continue;
        }
        let (key, action) = match (key, pair[1].text.as_str()) {
            ("↕", _) => ("↑↓", "Navegar"),
            ("↔", _) => ("←→", "Abas"),
            ("A/Enter", v) => ("Enter", v),
            ("B/Esc", v) => ("Esc", v),
            (_, v) => (key, v),
        };
        let a = c.units(key, 13);
        let b = c.units(action, 13);
        c.label(x, 539, a + 1, 13, p.fg_muted, key);
        c.label(x + a + 6, 539, b + 1, 13, p.fg_muted, action);
        x += a + b + 30;
    }
}
