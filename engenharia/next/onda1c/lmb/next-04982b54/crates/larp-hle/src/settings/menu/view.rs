//! Layout of the settings panel, shared by the options and controls pages.

use larp_gpu::overlay::{Band, Panel, Row, Span, TableFill, Tone};

pub(super) const VISIBLE: usize = 10;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) enum Mode {
    Browse,
    Edit,
    Release,
    Capture,
}

impl Mode {
    fn badge(self) -> (&'static str, Tone) {
        match self {
            Self::Browse => ("EM FOCO", Tone::Value),
            Self::Edit => ("EDITANDO VALOR", Tone::Later),
            Self::Release => ("SOLTE O BOTÃO", Tone::Later),
            Self::Capture => ("CAPTURANDO TECLA", Tone::Later),
        }
    }

    fn editing(self) -> bool {
        self != Self::Browse
    }
}

pub(super) struct OptionRow {
    pub label: String,
    pub value: String,
    pub timing: &'static str,
    pub tone: Tone,
}

pub(super) struct Detail<'a> {
    pub about: &'a str,
    pub effect: String,
    pub status: String,
}

pub(super) struct View<'a> {
    pub page: usize,
    pub banner: &'a str,
    pub first: usize,
    pub selected: usize,
    pub total: usize,
    pub options: Vec<OptionRow>,
    pub detail: Detail<'a>,
    pub mode: Mode,
    pub action: &'a str,
}

fn span(column: u16, text: impl Into<String>, tone: Tone) -> Span {
    Span {
        column,
        text: text.into(),
        tone,
    }
}

fn row(band: Band, spans: Vec<Span>) -> Row {
    Row { band, spans }
}

fn hints(mode: Mode, action: &str) -> Row {
    let keys: &[(&str, &str)] = match mode {
        Mode::Browse => &[
            ("↕", "Mover"),
            ("↔", "Abas"),
            ("A/Enter", action),
            ("B/Esc", "Fechar"),
            ("F10", "Ocultar"),
        ],
        Mode::Edit => &[
            ("↕  ↔", "Escolher"),
            ("A/Enter", "Aplicar"),
            ("B/Esc", "Cancelar"),
            ("F10", "Ocultar"),
        ],
        Mode::Release | Mode::Capture => &[
            ("Tecla ou Mouse 1–5", "Vincular"),
            ("Esc", "Cancelar"),
            ("Delete", "Limpar"),
            ("F10", "Ocultar"),
        ],
    };
    let spans = keys
        .iter()
        .flat_map(|&(key, label)| [span(0, key, Tone::Key), span(1, label, Tone::Text)])
        .collect();
    row(Band::Plain, spans)
}

pub(super) fn panel(view: View<'_>) -> Panel {
    let View {
        page,
        banner,
        first,
        selected,
        total,
        options,
        detail,
        mode,
        action,
    } = view;
    let (badge, badge_tone) = mode.badge();
    let mut rows = vec![row(
        Band::Tabs {
            active: page,
            first,
            selected,
            total,
        },
        vec![
            span(0, "Imagem", Tone::Text),
            span(1, "Em teste", Tone::Text),
            span(2, "Controles", Tone::Text),
            span(3, banner, Tone::Dim),
        ],
    )];
    for (i, item) in options.into_iter().enumerate() {
        let fill = if first + i != selected {
            TableFill::Plain
        } else if mode.editing() {
            TableFill::Input
        } else {
            TableFill::Focus
        };
        rows.push(row(
            Band::Option(fill),
            vec![
                span(0, item.label, Tone::Text),
                span(1, item.value, Tone::Value),
                span(2, item.timing, item.tone),
            ],
        ));
    }
    rows.push(row(
        Band::Detail,
        vec![
            span(0, badge, badge_tone),
            span(1, detail.about, Tone::Text),
            span(2, detail.effect, Tone::Now),
            span(3, detail.status, Tone::Dim),
        ],
    ));
    rows.push(hints(mode, action));
    Panel { columns: 0, rows }
}
