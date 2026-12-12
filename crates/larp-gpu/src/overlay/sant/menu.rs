use super::*;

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
    c.rect(842, 0, 538, 754, p.bg_elevated);
    coast::draw(c, 842, 0, 538, 196);
    c.brand(44, 48);
    c.rect(187, 28, 1, 40, p.border_strong);
    c.label(216, 47, 556, -40, p.fg, "Configurações");
    c.rect(40, 147, 762, 1, p.border);
    for (i, tab) in tabs.spans[..3].iter().enumerate() {
        let x = [44, 218, 403][i];
        let on = i == active;
        let ink = if on { p.accent } else { p.fg_muted };
        let y = 116;
        match i {
            0 => {
                c.path(
                    &[
                        (x, y - 8),
                        (x + 22, y - 8),
                        (x + 22, y + 6),
                        (x, y + 6),
                        (x, y - 8),
                    ],
                    2.,
                    ink,
                );
                c.line((x + 6, y + 11), (x + 16, y + 11), 2., ink);
                c.line((x + 11, y + 6), (x + 11, y + 11), 2., ink);
            }
            1 => {
                c.path(&[(x + 6, y - 10), (x + 16, y - 10)], 2., ink);
                c.path(
                    &[
                        (x + 8, y - 10),
                        (x + 8, y - 3),
                        (x + 1, y + 10),
                        (x + 21, y + 10),
                        (x + 14, y - 3),
                        (x + 14, y - 10),
                    ],
                    2.,
                    ink,
                );
                c.line((x + 6, y + 3), (x + 16, y + 3), 2., ink);
            }
            _ => {
                c.path(
                    &[
                        (x, y - 8),
                        (x + 25, y - 8),
                        (x + 25, y + 8),
                        (x, y + 8),
                        (x, y - 8),
                    ],
                    2.,
                    ink,
                );
                for i in 0..4 {
                    c.disc(x + 5 + i * 5, y - 2, 1, ink);
                }
                c.line((x + 8, y + 3), (x + 17, y + 3), 2., ink);
            }
        }
        c.label(x + 36, y, 142, -22, if on { p.fg } else { ink }, &tab.text);
        if on {
            let w = c.units(&tab.text, -22);
            c.rect(x - 3, 144, w + 43, 4, p.accent);
        }
    }
    c.right(
        799,
        117,
        190,
        -18,
        p.fg_muted,
        &format!("{:02}  /  {:02}", (selected + 1).min(total), total),
    );

    let mut selected_item = None;
    for (i, row) in body.iter().enumerate() {
        let Band::Option(fill) = row.band else {
            continue;
        };
        let focus = fill != TableFill::Plain;
        let hot = fill == TableFill::Input;
        let cy = 185 + i as i32 * 40;
        let value = &row.spans[1].text;
        let timing = &row.spans[2];
        let ink = if focus { p.bg } else { p.text() };
        if focus {
            selected_item = Some(&row.spans);
            c.rect(32, cy - 20, 756, 40, if hot { p.accent } else { p.fg });
            c.path(&[(45, cy - 5), (50, cy), (45, cy + 5)], 2.5, p.bg);
        }
        c.label(
            65,
            cy,
            387,
            if focus { -21 } else { 21 },
            ink,
            &row.spans[0].text,
        );
        let fixed = matches!(timing.tone, Tone::Fixed | Tone::Later);
        let tint = if focus {
            p.bg
        } else if fixed {
            p.warn
        } else {
            p.fg_muted
        };
        c.right(755, cy, 294, -19, tint, value);
        if !hot {
            match timing.tone {
                Tone::Fixed => {
                    c.path(
                        &[
                            (768, cy),
                            (768, cy - 4),
                            (771, cy - 7),
                            (774, cy - 7),
                            (777, cy - 4),
                            (777, cy),
                        ],
                        1.8,
                        tint,
                    );
                    c.rect(766, cy - 1, 13, 9, tint);
                }
                Tone::Later => {
                    c.disc(772, cy, 7, tint);
                    c.disc(772, cy, 5, if focus { p.fg } else { p.bg });
                    c.path(&[(772, cy - 3), (772, cy), (775, cy + 1)], 1.4, tint);
                }
                Tone::Now if timing.text.ends_with('*') => {
                    c.label(
                        767,
                        cy + 3,
                        18,
                        -19,
                        if focus { p.bg } else { p.fg_subtle },
                        "*",
                    );
                }
                _ => {}
            }
        }
    }
    if total > body.len() {
        c.rect(802, 165, 3, 560, p.border);
        let start = first * 560 / total;
        let end = (first + body.len()) * 560 / total;
        c.rect(802, 165 + start as i32, 3, (end - start) as i32, p.accent);
    }

    let x = 877;
    let width = 468;
    let mut y = 226;
    let editing = detail[0].tone == Tone::Later;
    let badge = if editing {
        detail[0].text.clone()
    } else {
        tabs.spans[active].text.to_uppercase()
    };
    c.label(
        x,
        y,
        287,
        -16,
        if editing { p.warn } else { p.accent },
        &badge,
    );
    if let Some(item) = selected_item {
        let state = &item[2];
        let ink = if matches!(state.tone, Tone::Fixed | Tone::Later) {
            p.warn
        } else {
            p.ok
        };
        c.right(1345, y, 180, -18, ink, &state.text);
        y += 45;
        for line in c.wrap(&item[0].text, width, -32, 2) {
            c.label(x, y, width, -32, p.fg, &line);
            y += 38;
        }
        for line in c.wrap(&item[1].text, width, -23, 2) {
            c.label(x, y, width, -23, if editing { p.warn } else { p.ok }, &line);
            y += 29;
        }
        y += 19;
        let mut em = 20;
        let mut lines = loop {
            let blocks = [
                c.wrap(&detail[1].text, width, em, 11),
                c.wrap(&detail[2].text, width, em - 1, 5),
                c.wrap(&detail[3].text, width, em - 2, 4),
            ];
            let need: i32 = blocks
                .iter()
                .filter(|b| !b.is_empty())
                .map(|b| b.len() as i32 * (em + 6) + 14)
                .sum();
            if y + need <= 710 || em <= 16 {
                break blocks;
            }
            em -= 1;
        };
        // Reserve space for the effect and the last line of status even when
        // the driver supplies a long diagnostic. Shorten the help body first.
        let available = ((694 - y - 28) / (em + 6) + 1).max(3) as usize;
        let extra = lines[1].len() + lines[2].len();
        if lines[0].len() + extra > available {
            lines[0] = c.wrap(
                &detail[1].text,
                width,
                em,
                available.saturating_sub(extra).max(1),
            );
        }
        for (i, block) in lines.iter().enumerate() {
            if block.is_empty() {
                continue;
            }
            let color = [p.text(), ink, p.fg_muted][i];
            for line in block {
                if y > 694 {
                    break;
                }
                c.label(x, y, width, em - i as i32, color, line);
                y += em + 6;
            }
            y += 14;
        }
    }
    c.rect(x, 705, width, 1, p.border_strong);
    c.label(x, 729, width, 17, p.fg_muted, &tabs.spans[3].text);
    c.rect(0, 754, 1380, 1, p.border);
    let mut x = 40;
    let y = 794;
    for hint in footer[1].spans.chunks_exact(2) {
        if hint[0].text == "F10" {
            x = 1182;
        }
        x = c.key(x, y, &hint[0].text, 17) + 12;
        c.label(x, y, 191, 19, p.fg, &hint[1].text);
        x += c.units(&hint[1].text, 19) + 44;
    }
}
