//! A little stretch of the waterfront, drawn at output scale.
use super::*;

pub(super) fn draw(c: &mut Canvas<'_, '_>, x: i32, y: i32, w: i32, h: i32) {
    let p = c.p;
    let sky = blend(p.bg_elevated, [98, 99, 157], 0.65);
    let haze = blend(p.accent, [255, 148, 153], 0.54);
    let sun = blend([255, 235, 167], p.fg, 0.18);
    let shore = [15, 25, 46];
    let sea = [47, 61, 92];
    let horizon = y + h - 43;
    for i in 0..h - 43 {
        let t = i as f32 / (h - 43) as f32;
        let color = if t < 0.7 {
            blend(sky, haze, t / 0.7)
        } else {
            blend(haze, [255, 181, 113], (t - 0.7) / 0.3)
        };
        c.rect(x, y + i, w, 1, color);
    }
    let cx = x + w * 61 / 100;
    c.disc(cx, y + 101, 64, sun);
    for i in 0..6 {
        let d = 92 + i * 10;
        c.rect(
            cx - 66,
            y + d,
            132,
            1 + i,
            blend(haze, [255, 181, 113], (d - 92) as f32 / 62.),
        );
    }
    for (a, b, n) in [
        (6, 46, 122),
        (90, 42, 62),
        (182, 74, 57),
        (77, 89, 100),
        (397, 58, 131),
        (360, 64, 76),
        (379, 68, 38),
    ] {
        c.rect(x + a, y + b, n, 1, blend(haze, sun, 0.22));
    }

    // Two layers of buildings with setbacks, rooftop masts and lit windows.
    let mut seed = 395_u32;
    let mut next = |n: i32| {
        seed = seed.wrapping_mul(1664525).wrapping_add(1013904223);
        ((seed >> 16) as i32) % n
    };
    for layer in 0..2 {
        let mut i = 0;
        while i < w {
            let span = (9 + next(25)).min(w - i);
            let dist = (x + i - cx).abs().min(180);
            let high = 9 + next(13 + dist / 3) + (1 - layer) * 6;
            let tint = if layer == 0 {
                blend([135, 87, 120], haze, 0.2)
            } else {
                blend(shore, [116, 83, 119], next(5) as f32 / 10.)
            };
            let l = x + i;
            let top = horizon - high;
            c.rect(l, top, span, high, tint);
            if high > 29 && span > 9 {
                c.rect(l + 3, top - 4, span - 6, 5, tint);
                if next(3) == 0 {
                    c.rect(l + 6, top - 17, 1, 15, tint);
                }
                if layer == 1 {
                    for k in (3..high - 2).step_by(6) {
                        for u in (3..span - 2).step_by(5) {
                            if next(5) == 1 {
                                c.rect(l + u, top + k, 2, 2, blend(tint, sun, 0.62));
                            }
                        }
                    }
                }
            }
            i += span + next(3);
        }
    }
    c.rect(x, horizon, w, 43, sea);
    for i in 0..43 {
        let a = blend(sea, p.bg_elevated, i as f32 / 42.);
        c.rect(x, horizon + i, w, 1, a);
        for _ in 0..5 {
            let l = next(w);
            let b = if (x + l - cx).abs() < 60 { haze } else { sky };
            c.rect(
                x + l,
                horizon + i,
                (5 + next(66)).min(w - l),
                1,
                blend(a, b, 0.34),
            );
        }
        if i % 3 == 0 {
            c.rect(
                cx - next(44),
                horizon + i,
                22 + next(53),
                1,
                blend(sun, sea, i as f32 / 54.),
            );
        }
    }
    for (a, b, s) in [(83, 69, 73), (143, 105, 42), (454, 46, 89)] {
        palm(c, x + a, y + b, s, y + h, shore);
    }
    for i in 0..w {
        let height = ((i - w / 2).abs() - 146).max(0) / 4;
        if height > 0 {
            c.rect(x + i, y + h - height, 1, height, shore);
        }
    }
}

fn palm(c: &mut Canvas<'_, '_>, x: i32, y: i32, s: i32, bottom: i32, ink: Color) {
    let dir = if s > 80 { 1 } else { -1 };
    let mut last = (x, y);
    for i in 1..=16 {
        let pt = (x + dir * (i * i * s / 650), y + (bottom - y - 7) * i / 16);
        c.line(last, pt, (4. + 0.46 * i as f32) * s as f32 / 80., ink);
        last = pt;
    }
    for (dx, dy, arch) in [
        (-89, 13, 21),
        (-67, -28, 16),
        (-27, -49, 12),
        (23, -45, 20),
        (68, -13, 24),
        (87, 18, 19),
        (57, 49, 17),
        (-52, 47, 22),
        (-23, 61, 9),
        (17, 54, 12),
    ] {
        let mut prev = (x, y);
        for i in 1..=17 {
            let pt = (
                x + dx * i * s / 1700,
                y + (dy * i / 17 - arch * i * (17 - i) / 72) * s / 100,
            );
            let thick = (18 - i) as f32 * s as f32 / 315.;
            c.line(prev, pt, thick, ink);
            let length = (18 - i) * s / 121;
            c.line(
                pt,
                (pt.0 + dx.signum() * length / 2, pt.1 + length),
                thick * 0.63,
                ink,
            );
            prev = pt;
        }
    }
}
