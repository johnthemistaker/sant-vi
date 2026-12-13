"""Render the runtime's own CPU panels with synthetic services and record their tests."""
import argparse
import os
from pathlib import Path
import subprocess
from PIL import Image

HERE = Path(__file__).resolve().parent
TEMP = HERE / "tmp"
DEFAULT_REPO = Path("S:/Sant-VI-dev/fase3-20261212/p0")


def literal(path):
    return str(path.resolve()).replace("\\", "/")


def write(name, text):
    path = TEMP / name
    path.write_text(text, encoding="utf-8")
    return literal(path)


def segment(text, start, end):
    return text[text.index(start):text.index(end, text.index(start))]


def build(repo, rustc):
    gpu = repo / "crates/larp-gpu/src"
    hle = repo / "crates/larp-hle/src"
    temp_env = {**os.environ, "TEMP": str(TEMP), "TMP": str(TEMP), "SANT_PREVIEW_DIR": str(TEMP)}
    temp_env.pop("LARP_OVERLAY_THEME", None)

    overlay = (gpu / "overlay.rs").read_text(encoding="utf-8")
    overlay = overlay[:overlay.index("/// How a back buffer's texel")] + overlay[overlay.index("#[cfg(test)]\nmod theme_tests"):]
    overlay = overlay.replace("mod font;", '#[path = "' + literal(gpu / "overlay/font.rs") + '"] mod font;')
    overlay = overlay.replace("pub mod perf;", '#[path = "perf.rs"] pub mod perf;')
    for module in ("sant",):
        src = (gpu / f"overlay/{module}.rs").read_text(encoding="utf-8")
        for name in ("typeface", "menu", "hud"):
            src = src.replace(f"mod {name};", '#[path = "' + literal(gpu / f"overlay/{module}/{name}.rs") + f'"] mod {name};')
        overlay=overlay.replace(f"mod {module};", '#[path = "' + write(module+".rs", src) + f'"] mod {module};')
    overlay_path = write("overlay.rs", overlay + OVERLAY_FIXTURE)

    perf = (gpu / "overlay/perf.rs").read_text(encoding="utf-8")
    perf_head = segment(perf, "/// The panel's size:", "/// Presses of F9")
    lows = segment(perf, "/// Frame times (ms)", "mod sampler")
    constants = segment(perf, "    const COLUMNS:", "    /// The samples of the presents")
    draw = perf[perf.index("    fn span("):]
    draw = draw[:draw.rfind("}")]
    write("perf.rs", perf_head + lows + PERF_STUB + constants + draw + PERF_FIXTURE + "}\n")

    menu_path = hle / "settings/menu.rs"
    menu = menu_path.read_text(encoding="utf-8")
    menu = menu.replace("mod view;", '#[path = "' + literal(menu_path.parent / "menu/view.rs") + '"] mod view;')
    menu = menu.replace("mod pt;", '#[path = "' + literal(menu_path.parent / "menu/pt.rs") + '"] mod pt;')
    menu = write("menu.rs", menu + MENU_FIXTURE)

    mnk = (hle / "modules/gameinput/mnk.rs").read_text(encoding="utf-8")
    controls = segment(mnk, "/// On-screen button prompt style", "/// Vehicle controls settings")
    sprint_start = mnk.index("pub(crate) enum SprintMode")
    sprint_start = mnk.rfind("#[derive", 0, sprint_start)
    sprint_end = mnk.index("\n}", mnk.index("impl SprintMode", sprint_start)) + 2
    controls += mnk[sprint_start:sprint_end] + "\n"
    controls += segment(mnk, "/// Metadata for each live-rebindable control", "# Edit while the game is closed").split("];", 1)[0] + "];\n"
    controls = write("controls.rs", controls)

    state = (hle / "settings.rs").read_text(encoding="utf-8")
    option = write("option.rs", segment(state, "type Pick =", "\nstruct State"))
    root = (HERE / "offline.rs").read_text(encoding="utf-8")
    for tag, value in {
        "GAME_SETTINGS": literal(repo / "crates/larp-game/src/settings.rs"),
        "OVERLAY": overlay_path, "MENU": menu, "CONTROLS": controls, "OPTION": option,
    }.items():
        root = root.replace(f'"{tag}"', f'"{value}"')
    root = write("main.rs", root)
    binary = TEMP / "offline-tests.exe"
    subprocess.run([rustc, "-Copt-level=2", "-Ccodegen-units=1", "--edition=2024", "--test", root, "-o", binary], env=temp_env, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW, check=True)
    result = subprocess.run([binary, "--test-threads=1", "--nocapture"], env=temp_env, creationflags=subprocess.BELOW_NORMAL_PRIORITY_CLASS | subprocess.CREATE_NO_WINDOW, capture_output=True, text=True, encoding="utf-8")
    (HERE / "testes.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
    print(result.stdout + result.stderr, end="")
    result.check_returncode()
    for image in sorted(TEMP.glob("*.ppm")):
        with Image.open(image) as pixels:
            pixels.save(HERE / f"{image.stem}.png")


OVERLAY_FIXTURE = r"""
pub fn shown_panel() -> Option<Panel> {
    let slot = &SLOTS[Place::Middle as usize];
    slot.shown.load(Ordering::Acquire)
        .then(|| slot.panel.lock().unwrap().as_ref().unwrap().1.clone())
}

pub fn bounds(panel: &Panel) {
    assert!(panel.sant());
    assert!(!panel.rows.is_empty());
    if let Band::Tabs { first, selected, total, .. }=panel.rows[0].band {
        let options = panel.rows.iter().filter(|r|matches!(r.band,Band::Option(_))).count();
        assert!(options==10 && first+options<=total);
        assert!(selected>=first && selected<first+options);
        assert_eq!(panel.rows.iter().filter(|r|matches!(r.band,Band::Option(TableFill::Focus|TableFill::Input))).count(),1);
    }
}

fn fit_fixture(panel: &Panel, (w, h): (u32, u32), corner: bool) -> Look {
    bounds(panel);
    let look = if corner { corner_look(panel, w, h, 0.75) } else { menu_look(panel, w, h) }
        .unwrap_or_else(|| panic!("{w}x{h}: {} rows do not fit", panel.rows.len()));
    let (width, height) = size(panel, &look);
    assert!(look.px(width) <= w && look.px(height) <= h);
    look
}

pub fn check_fit(panel: &Panel, output: (u32, u32), corner: bool) {
    let look=fit_fixture(panel, output, corner);
    let pic=raster(panel,look);
    assert_eq!(pic.width as usize * pic.height as usize,pic.pixels.len());
}

pub fn export(name: &str, panel: &Panel, (w, h): (u32, u32), corner: bool) {
    use std::io::{BufWriter, Write};
    let look = fit_fixture(panel, (w, h), corner);
    let Picture { width, height, pixels } = raster(panel, look);
    if name.ends_with("1080p") {
        let mut times = Vec::new();
        for _ in 0..16 {
            let start = std::time::Instant::now();
            std::hint::black_box(raster(panel, look));
            times.push(start.elapsed().as_micros());
        }
        times.sort_unstable();
        println!("{name} CPU | mediana de 16 redesenhos com cache (sem upload) = {} us", times[8]);
    }
    let dir = std::path::PathBuf::from(std::env::var_os("SANT_PREVIEW_DIR").unwrap());
    let mut file = BufWriter::new(std::fs::File::create(dir.join(format!("{name}.ppm"))).unwrap());
    write!(file, "P6\n{width} {height}\n255\n").unwrap();
    for rgb in pixels { file.write_all(&rgb).unwrap(); }
    println!("{name}: {width}x{height} dentro de {w}x{h}; escala {:.3}", look.scale);
}

#[test]
fn portuguese_glyphs_have_distinct_shapes() {
    for (accented, ascii) in [('Á', 'A'), ('í', 'i'), ('é', 'e'), ('ç', 'c'), ('ã', 'a'), ('ü', 'u')] {
        assert_ne!(font::glyph(accented), font::glyph(ascii));
        assert_ne!(font::glyph(accented), font::glyph('\u{fffd}'));
    }
    for c in ['↑', '↓', '↔', '↕', '…', '·', '—'] {
        assert_ne!(font::glyph(c), font::glyph('\u{fffd}'));
    }
}
"""

PERF_STUB = r"""
fn cpu_percent() -> Option<(f32, f32, f32)> { Some((35.0, 56.0, 91.0)) }

mod sampler {
    use std::collections::VecDeque;
    use std::sync::atomic::{AtomicU32, Ordering};
    use std::time::{Duration, Instant};
    use super::Size;
    use crate::overlay::{Band, Panel, Row, Span, Tone};
    use crate::hostmem::{Place, Pool};

    static BUSY: AtomicU32 = AtomicU32::new(96.0f32.to_bits());
    static COPIED: AtomicU32 = AtomicU32::new(18.0f32.to_bits());
    struct Sampler {
        toggles: u32, times: VecDeque<f32>, minute: VecDeque<f32>, presents: VecDeque<(Instant, u64)>,
    }
"""

PERF_FIXTURE = r"""
    #[test]
    fn preview_sizes_and_modes() {
        use crate::overlay::{check_fit, export};
        use crate::hostmem::DENSE;
        assert_eq!((0..4).map(Size::of).collect::<Vec<_>>(), [Size::Off, Size::Simple, Size::Full, Size::Off]);
        let start = Instant::now();
        let times: VecDeque<f32> = (0..GRAPH).map(|i| {
            if i % 53 == 0 { 42.0 } else if i % 27 == 0 { 29.4 } else { 15.8 + (i % 12) as f32 * 0.21 }
        }).collect();
        let minute: VecDeque<f32> = (0..3300).map(|i| times[i % times.len()]).collect();
        let mut sampler = Sampler { toggles: 1, times, minute, presents: [(start, 0), (start + Duration::from_secs(1), 115)].into() };
        let compact = sampler.panel();
        assert!(compact.rows.iter().any(|r|r.spans.first().is_some_and(|s|s.text=="VRAM")));
        assert!(compact.rows.iter().any(|r|r.spans.first().is_some_and(|s|s.text=="GPU")));
        let mut extreme=compact.clone();
        extreme.rows[1].spans[0].text="1001".to_owned();
        extreme.rows[1].spans[2].text="10522.7 ms".to_owned();
        check_fit(&extreme,(800,450),true);
        export("f9-compacto-1080p", &compact, (1920, 1080), true);
        sampler.toggles = 2;
        let full = sampler.panel();
        export("f9-completo-1080p", &full, (1920, 1080), true);
        DENSE.store(true, Ordering::Relaxed);
        let dense = sampler.panel();
        DENSE.store(false, Ordering::Relaxed);
        export("f9-completo-720p", &dense, (1280, 720), true);
        export("f9-completo-450p", &dense, (800, 450), true);
        export("f9-completo-540p", &full, (960, 540), true);
        let mut minimal=full.clone();
        minimal.rows.retain(|r| !matches!(r.band,Band::Pool {..}|Band::Meter { .. }));
        check_fit(&minimal, (800,450),true);
        for panel in [&compact, &full, &dense] {
            for output in [(1920, 1080), (1280, 720), (960, 540), (800, 450)] {
                check_fit(panel, output, true);
            }
        }
        sampler.times.clear();
        sampler.minute.clear();
        sampler.presents.clear();
        crate::overlay::bounds(&sampler.panel());
        export("f9-inicio", &sampler.panel(), (1280,720),true);
    }
"""

MENU_FIXTURE = r"""
pub(super) fn check_series_s() {
    let def = larp_game::settings::SETTINGS.iter().find(|def| def.key == "upscaler_mode").unwrap();
    let i = def.choices.iter().position(|choice| choice.value >= 0.98).unwrap() + 1;
    assert!(hidden(def, i));
    assert_ne!(step_choice(def, i - 1, 1, def.choices.len() + 1), i);
}

pub(super) fn check_all_rows() {
    let mut guard = state();
    let s = guard.as_mut().unwrap();
    for page in 0..PAGE_COUNT {
        let total = if page == CONTROLS_PAGE { control_rows().len() } else { on_page(s, page).len() };
        s.menu.page = page;
        println!("Aba {page} | {total} seleções x 4 resoluções, rasterização completa");
        for at in 0..total {
            s.menu.cursor[page] = at;
            s.menu.top[page] = at.saturating_sub(VISIBLE - 1);
            let panel = if page == CONTROLS_PAGE { controls_panel(s) } else { settings_panel(s, page) };
            if page==0 && at==9 {
                crate::overlay::export("f10-ajuda-450p",&panel,(800,450),false);
            }
            for output in [(1920, 1080), (1280, 720), (960, 540), (800, 450)] {
                crate::overlay::check_fit(&panel, output, false);
            }
        }
    }
}
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=DEFAULT_REPO)
    parser.add_argument("--rustc", default="rustc")
    args = parser.parse_args()
    TEMP.mkdir(exist_ok=True)
    build(args.repo, args.rustc)

