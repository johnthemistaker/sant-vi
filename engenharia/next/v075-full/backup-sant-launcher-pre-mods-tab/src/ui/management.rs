use crate::core::launcher::resolve_pwsh;
use crate::input::NavAction;
use crate::ui::components::*;
use crate::ui::icons::PromptGlyph;
use crate::ui::theme::*;
use crate::ui::{LauncherApp, Screen, help};
use chrono::{DateTime, Local, Utc};
use eframe::egui::{self, Id, Rect, ScrollArea, Ui, pos2};
use serde::Deserialize;
use std::collections::BTreeMap;
use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;
use std::sync::mpsc::{self, Receiver};
use std::time::{Duration, Instant};

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct StorageRow {
    pub id: String,
    nome: String,
    exe: u64,
    dependencias: u64,
    cache: u64,
    build: u64,
    dados: u64,
    logs: u64,
    logs_removiveis: u64,
    cache_removivel: bool,
    segundos: u64,
    ultima: Option<String>,
    retirada: Option<Retirement>,
    retirada_bloqueio: Option<String>,
}

#[derive(Clone, Deserialize)]
struct Retirement {
    bytes: u64,
    token: String,
    pasta: String,
    substituta: String,
}

impl StorageRow {
    pub fn time(&self) -> String {
        let Some(last) = self.ultima.as_deref().and_then(|value| DateTime::parse_from_rfc3339(value).ok()) else {
            return "Sem partidas com horário no log".into();
        };
        let elapsed = (Utc::now() - last.with_timezone(&Utc)).num_minutes().max(0);
        let ago = if elapsed < 60 {
            format!("{elapsed} min")
        } else if elapsed < 24 * 60 {
            format!("{} h", elapsed / 60)
        } else {
            format!("{} d", elapsed / (24 * 60))
        };
        format!("{} h {:02} min registrados · última há {ago}", self.segundos / 3600, self.segundos / 60 % 60)
    }
}

pub const OFFICIAL_ID: &str = "larpcity-oficial";
pub const OFFICIAL_REPO: &str = "larpcity/larp";

#[derive(Clone, Deserialize)]
pub struct ReleaseTag {
    #[serde(default)]
    pub commit: String,
    #[serde(rename = "Tag")]
    pub tag: String,
    pub previa: bool,
}

#[derive(Clone, Deserialize)]
struct ReleaseSummary {
    novidades: String,
    riscos: String,
    #[serde(rename = "riscoAutor", default)]
    risco_autor: bool,
    evidencia: String,
    veredito: String,
}

#[derive(Clone, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Update {
    pub id: String,
    pub nome: String,
    atual: Option<String>,
    pub nova: String,
    novo_commit: Option<String>,
    compatibilidade: Option<String>,
    motivo: Option<String>,
    #[serde(default)]
    pub bloqueada: bool,
    #[serde(default)]
    pub previa: bool,
    #[serde(default)]
    limpa: bool,
    #[serde(default)]
    oficial: bool,
    pub instalada_id: Option<String>,
    pub origem: Option<String>,
    resumo: Option<ReleaseSummary>,
}

impl Update {
    pub fn commit(&self) -> Option<&str> { self.novo_commit.as_deref() }

    pub fn badge(&self) -> String {
        if self.bloqueada {
            "Atualização bloqueada: revisão necessária".into()
        } else {
            format!("Atualização disponível: {}", self.nova.trim_start_matches('v'))
        }
    }

    pub fn advice(&self) -> &'static str {
        match self.compatibilidade.as_deref() {
            Some("compatível") => "O cache aquecido vai para a nova instância. A versão anterior continua disponível.",
            Some("isolado") if self.limpa => "Usa a cópia dos dados originais do João. A nova instância prepara seu próprio cache.",
            Some("isolado") => "A nova instância oficial prepara seu próprio cache.",
            Some("frio") => "O cache é compatível. A instalação atual ainda está sem aquecimento.",
            _ if self.id.starts_with("fork-vodka-") => "Esta versão precisa reaquecer. Reserve cerca de 25 min.",
            _ => "Esta versão precisa reaquecer.",
        }
    }
    pub fn render_summary(&self, ui: &mut Ui) {
        if let Some(summary) = &self.resumo {
            ui.label(egui::RichText::new("Autor · notas e changelog").strong());
            ui.label(&summary.novidades);
            if summary.risco_autor { ui.label(&summary.riscos); }
            ui.label(egui::RichText::new("Análise do lançador").strong());
            if !summary.risco_autor { ui.label(&summary.riscos); }
            ui.label(&summary.evidencia);
            if let Some(reason) = &self.motivo { ui.label(reason); }
            if !self.bloqueada && self.instalada_id.is_none() { ui.label(self.advice()); }
            ui.colored_label(STATE_INFO, &summary.veredito);
        }
    }
}

#[derive(Default, Deserialize)]
#[serde(rename_all = "camelCase")]
struct Consultation {
    updates: Vec<Update>,
    #[serde(default)]
    tags: BTreeMap<String, Vec<ReleaseTag>>,
    next: String,
    limited_until: String,
    offline: bool,
    technical: Vec<String>,
}

impl Consultation {
    fn message(&self) -> Option<String> {
        let next = DateTime::parse_from_rfc3339(&self.next).ok()?;
        let notes = DateTime::parse_from_rfc3339(&self.limited_until).ok()
            .filter(|date| *date > Utc::now());
        let schedule = |date: DateTime<chrono::FixedOffset>| {
            let local = date.with_timezone(&Local);
            if local.date_naive() == Local::now().date_naive() {
                local.format("%H:%M").to_string()
            } else {
                local.format("%H:%M de %d/%m").to_string()
            }
        };
        let mut message = if self.offline {
            "A conexão não respondeu. Mostrando a última consulta. Isso não afeta o jogo. ".to_owned()
        } else if notes.is_some() {
            "O GitHub limitou a leitura das notas por agora. Isso não afeta o jogo. ".to_owned()
        } else {
            String::new()
        };
        message.push_str(&format!("Próxima consulta às {}.", schedule(next)));
        if let Some(release) = notes.filter(|date| *date > next) {
            message.push_str(&format!(" Nova tentativa de ler as notas às {}.", schedule(release)));
        }
        Some(message)
    }
}

#[derive(Clone)]
enum Action {
    Inventory,
    Check,
    PrepareXeFG,
    Update(Update),
    Detail { id: String, tag: String },
    Clear { id: String, category: &'static str, bytes: u64 },
    Retire { id: String, name: String, plan: Retirement },
}

#[derive(Deserialize)]
pub struct Outcome {
    pub id: Option<String>,
    pub mensagem: String,
}

#[derive(Default)]
pub struct Management {
    pub rows: Vec<StorageRow>,
    in_flight: Option<(Action, Receiver<Result<String, String>>)>,
    pending: Option<Action>,
    selected: usize,
    started: bool,
    consultation: Consultation,
    focused_update: Option<String>,
    check_started: bool,
    pub matrix_updated: bool,
    capture_check: bool,
    check_finished: Option<Instant>,
    notice: Option<String>,
    inventory_error: Option<String>,
    retire_error: Option<(String, String)>,
    pub release_browser: Option<String>,
    pub release_row: usize,
    pub release_detail: Option<Update>,
}

impl Management {
    pub fn busy(&self) -> bool {
        self.in_flight.as_ref().is_some_and(|(action, _)| matches!(
            action, Action::PrepareXeFG | Action::Update(_) | Action::Clear { .. } | Action::Retire { .. }
        ))
    }

    fn launch(&mut self, root: &Path, active: &str, action: Action) {
        if self.in_flight.is_some() {
            return;
        }
        let mut cmd = Command::new(resolve_pwsh());
        cmd.creation_flags(0x0800_0000)
            .current_dir(root)
            .args(["-NoProfile", "-File"])
            .arg(root.join("gerenciar-lancador.ps1"))
            .arg("-Acao");
        match &action {
            Action::Inventory => { cmd.arg("Inventario"); }
            Action::Check => { cmd.arg("Consultar"); }
            Action::PrepareXeFG => { cmd.args(["PrepararXeFG", "-Versao", active]); }
            Action::Detail { id, tag } => { cmd.args(["Detalhar", "-Versao", id, "-Tag", tag]); }
            Action::Update(new) => {
                let verb = if new.resumo.is_some() { "Instalar" } else { "Atualizar" };
                cmd.args([verb, "-Versao", &new.id, "-Tag", &new.nova,
                    "-CommitEsperado", new.novo_commit.as_deref().unwrap_or_default()]);
                if new.limpa { cmd.arg("-SemMigrar"); }
                if let Some(status) = &new.compatibilidade {
                    cmd.args(["-CacheConfirmado", status]);
                }
            }
            Action::Clear { id, category, bytes } => {
                cmd.args(["Limpar", "-Versao", id, "-Categoria", category, "-Ativa", active, "-BytesConfirmados"])
                    .arg(bytes.to_string());
            }
            Action::Retire { id, plan, .. } => {
                cmd.args(["Retirar", "-Versao", id, "-Ativa", active, "-RetiradaConfirmada", &plan.token,
                    "-BytesConfirmados"]).arg(plan.bytes.to_string());
            }
        }
        let (tx, rx) = mpsc::channel();
        std::thread::spawn(move || {
            let result = cmd.output().map_err(|e| e.to_string()).and_then(|result| {
                if result.status.success() {
                    Ok(String::from_utf8_lossy(&result.stdout).into_owned())
                } else {
                    let err = String::from_utf8_lossy(&result.stderr);
                    Err(format!("{} {}", result.status, err.trim()))
                }
            });
            let _ = tx.send(result);
        });
        self.notice = Some(match action {
            Action::Check => "Consultando releases públicas…",
            Action::PrepareXeFG => "Baixando o SDK oficial e conferindo assinatura e SHA-256…",
            Action::Inventory => "Calculando tamanhos e lendo os logs…",
            Action::Detail { .. } => "Lendo as notas e comparando a versão…",
            Action::Update(ref update) if update.oficial => "Baixando e conferindo o ZIP oficial…",
            Action::Update(_) => "Compilando e verificando a nova tag…",
            _ => "Aplicando a alteração confirmada…",
        }.into());
        self.in_flight = Some((action, rx));
    }

    pub fn prepare_xefg_sdk(&mut self, root: &Path, active: &str) {
        self.launch(root, active, Action::PrepareXeFG);
    }

    pub fn ensure_inventory(&mut self, root: &Path) {
        if !self.started && self.in_flight.is_none() {
            self.started = true;
            self.launch(root, "", Action::Inventory);
        }
    }

    pub fn invalidate(&mut self) {
        self.started = false;
    }

    pub fn poll(&mut self) -> Option<Outcome> {
        let (action, rx) = self.in_flight.as_ref()?;
        let result = match rx.try_recv() {
            Ok(result) => result,
            Err(mpsc::TryRecvError::Empty) => return None,
            Err(mpsc::TryRecvError::Disconnected) => Err("O processo de gerenciamento foi interrompido.".into()),
        };
        let action = action.clone();
        let updated = if let Action::Update(update) = &action { Some((update.id.clone(), update.nova.clone())) } else { None };
        let checking = matches!(action, Action::Check);
        let detailing = matches!(action, Action::Detail { .. });
        let inventory = matches!(action, Action::Inventory);
        let retiring = match &action { Action::Retire { id, .. } => Some(id.clone()), _ => None };
        if matches!(action, Action::Check) {
            self.check_finished = Some(Instant::now());
        }
        self.in_flight = None;
        let result = result.and_then(|text| match action {
            Action::Inventory => {
                self.rows = serde_json::from_str(&text).map_err(|e| e.to_string())?;
                self.inventory_error = None;
                self.notice = None;
                Ok(None)
            }
            Action::Detail { id, .. } => {
                let detail = serde_json::from_str(&text).map_err(|e| e.to_string())?;
                if self.release_browser.as_deref() == Some(id.as_str()) {
                    self.release_detail = Some(detail);
                }
                self.notice = None;
                Ok(None)
            }
            Action::Check => {
                self.consultation = serde_json::from_str(&text).map_err(|e| e.to_string())?;
                self.matrix_updated = true;
                self.notice = if !self.consultation.updates.is_empty() {
                    Some("As atualizações encontradas estão em Versões.".into())
                } else if self.consultation.offline {
                    None
                } else {
                    Some("Nenhuma atualização encontrada.".into())
                };
                Ok(None)
            }
            _ => serde_json::from_str::<Outcome>(&text).map(Some).map_err(|e| e.to_string()),
        });
        match result {
            Ok(Some(outcome)) => {
                if let Some((id, tag)) = updated {
                    self.consultation.updates.retain(|update| update.nova != tag || update.id != id);
                    if let Some(detail) = self.release_detail.as_mut().filter(|detail| detail.nova == tag) {
                        detail.instalada_id.clone_from(&outcome.id);
                    }
                }
                self.notice = Some(outcome.mensagem.clone());
                self.invalidate();
                Some(outcome)
            }
            Ok(None) => None,
            Err(error) => {
                if checking {
                    self.consultation.technical.push(error);
                    self.notice = Some("A consulta não pôde ser concluída. Isso não afeta o jogo.".into());
                } else if detailing {
                    self.consultation.technical.push(error);
                    self.notice = Some("O resumo não está disponível agora. Tente novamente mais tarde.".into());
                } else {
                    if inventory {
                        self.rows.clear();
                        self.inventory_error = Some(error.clone());
                    }
                    if let Some(id) = retiring {
                        self.retire_error = Some((id, error.clone()));
                    }
                    self.notice = Some(error);
                }
                None
            }
        }
    }

    pub fn show_releases(&mut self, id: &str) {
        if self.release_browser.as_deref() != Some(id) {
            self.release_browser = Some(id.to_owned());
            self.release_row = 0;
            self.release_detail = None;
        }
    }

    pub fn tags(&self, repo: &str) -> Vec<ReleaseTag> {
        let mut tags = self.consultation.tags.get(repo).cloned().unwrap_or_default();
        if repo == OFFICIAL_REPO {
            // A primeira opção é sempre a versão estável mais recente.
            if let Some(first_stable) = tags.iter().position(|t| !t.previa && !t.tag.contains('-')) {
                tags[..=first_stable].rotate_right(1);
            }
        }
        tags
    }

    pub fn load_detail(&mut self, root: &Path, id: &str, tag: &str) {
        if self.in_flight.is_none() {
            self.release_detail = None;
            self.launch(root, "", Action::Detail { id: id.to_owned(), tag: tag.to_owned() });
        }
    }

    pub fn prepare_install(&mut self, update: Update) {
        if !update.bloqueada && update.instalada_id.is_none() {
            self.pending = Some(Action::Update(update));
        }
    }

    pub fn notice(&self) -> Option<&str> {
        self.notice.as_deref()
    }

    pub fn checking_release(&self) -> bool {
        self.in_flight.is_some()
    }

    pub fn refresh_releases(&mut self, root: &Path) {
        self.launch(root, "", Action::Check);
    }

    pub fn ensure_update_check(&mut self, root: &Path) {
        if !self.check_started && self.in_flight.is_none() {
            self.check_started = true;
            self.launch(root, "", Action::Check);
        }
    }

    pub fn capture_update_check(&mut self, root: &Path) {
        self.check_finished = None;
        self.capture_check = true;
        self.launch(root, "", Action::Check);
    }

    pub fn capture_update_ready(&self) -> bool {
        self.check_finished.is_some_and(|finished| finished.elapsed() >= Duration::from_millis(400))
    }

    pub fn update(&self, id: &str) -> Option<&Update> {
        self.consultation.updates.iter().find(|update| update.id == id)
    }

    pub fn first_available(&self) -> Option<&Update> {
        self.consultation.updates.iter().find(|update| !update.bloqueada)
    }

    pub fn first_blocked(&self) -> Option<&Update> {
        self.consultation.updates.iter().find(|update| update.bloqueada)
    }

    pub fn focus_update(&mut self, id: &str) {
        self.focused_update = Some(id.to_owned());
    }

    pub fn prepare_update(&mut self, id: &str) {
        if let Some(update) = self.update(id).filter(|update| !update.bloqueada).cloned() {
            self.pending = Some(Action::Update(update));
        }
    }

    pub fn has_confirmation(&self) -> bool {
        self.pending.is_some()
    }

    pub fn clear_confirmation(&mut self) {
        self.pending = None;
        self.capture_check = false;
    }

    pub fn render_retire(&mut self, ui: &mut Ui, root: &Path, id: &str, protected: Option<&str>, keyboard: bool) {
        let row = self.rows.iter().find(|row| row.id == id);
        let plan = row.and_then(|row| row.retirada.as_ref());
        let working = self.in_flight.as_ref().map(|(action, _)| match action {
            Action::Retire { .. } => "Removendo a versão…",
            Action::Inventory => "Verificando os arquivos…",
            _ => "Aguarde a operação de gerenciamento em andamento.",
        });
        let blocked = protected.or(working)
            .or_else(|| row.and_then(|row| row.retirada_bloqueio.as_deref()))
            .or_else(|| self.inventory_error.as_deref())
            .or_else(|| plan.is_none().then_some("Verificação da instalação pendente."));
        let button = ui.add_enabled(blocked.is_none(), egui::Button::new(if keyboard {
            "Remover versão  ·  Del"
        } else {
            "Remover versão"
        }));
        let shortcut = keyboard && ui.input(|i| i.events.iter().any(|event| matches!(
            event, egui::Event::Key { key: egui::Key::Delete, pressed: true, repeat: false, .. }
        )));
        if blocked.is_none() && self.pending.is_none() && (button.clicked() || shortcut)
            && let Some((row, plan)) = row.zip(plan)
        {
            self.retire_error = None;
            self.pending = Some(Action::Retire { id: id.to_owned(), name: row.nome.clone(), plan: plan.clone() });
        }
        if let Some(reason) = blocked {
            ui.colored_label(TEXT_MUTED, reason);
        }
        let failed = self.retire_error.as_ref().filter(|(target, _)| target == id);
        if let Some((_, error)) = failed {
            ui.colored_label(STATE_ERR, error);
        }
        if self.in_flight.is_none() && protected.is_none() && (plan.is_none() || failed.is_some())
            && ui.button("Atualizar verificação").clicked()
        {
            self.retire_error = None;
            self.launch(root, "", Action::Inventory);
        }
    }

    pub fn cache_comparison_reason(&self) -> Option<&str> {
        let update = if let Some(Action::Update(update)) = &self.pending {
            Some(update)
        } else {
            self.focused_update.as_deref().and_then(|id| self.update(id))
        };
        update.and_then(|update| update.motivo.as_deref())
    }

    pub fn diagnostic_notes(&self) -> &[String] {
        &self.consultation.technical
    }

}

fn bytes(value: u64) -> String {
    format!("{:.1} MiB", value as f64 / 1_048_576.0)
}

pub fn retire_block(app: &LauncherApp, id: &str) -> Option<&'static str> {
    if app.snap.versions.iter().any(|v| v.entry.id == id && v.entry.estado == "em-uso") {
        Some("Versão em uso no catálogo. A instalação está protegida.")
    } else if app.active_version().entry.id == id {
        Some("Esta versão está ativa. Use outra versão primeiro e volte a destacar esta na lista.")
    } else if app.system.runtime_running {
        Some("Feche o jogo para remover uma versão.")
    } else if app.system.archive_locked {
        Some("Aguarde o arquivamento em andamento.")
    } else if app.system.heavy_locked || !app.system.heavy_processes.is_empty() || app.is_busy() {
        Some("Aguarde a operação em andamento para remover a versão.")
    } else {
        None
    }
}

pub fn render(app: &mut LauncherApp, ui: &mut Ui, actions: &[NavAction]) {
    let ctx = ui.ctx().clone();
    let screen = ctx.screen_rect();
    let style = app.prompt_style();
    let active = app.active_version().entry.id.clone();
    let locked = app.is_busy();
    let retire_blocks: BTreeMap<_, _> = app.snap.versions.iter()
        .map(|v| (v.entry.id.clone(), retire_block(app, &v.entry.id))).collect();
    let state = &mut app.management;
    if state.pending.is_none() {
        state.ensure_inventory(&app.paths.launcher_root);
    }
    let max = state.rows.len().saturating_sub(1);
    state.selected = state.selected.min(max);
    let mut back = false;
    let mut refresh = false;
    let mut check = false;
    let mut scroll = false;
    if state.pending.is_none() {
        for action in actions {
            match action {
                NavAction::Back if !locked => back = true,
                NavAction::Up => { state.selected = state.selected.saturating_sub(1); scroll = true; }
                NavAction::Down => { state.selected = (state.selected + 1).min(max); scroll = true; }
                NavAction::Confirm if !locked => check = true,
                NavAction::TriangleAction if !locked => refresh = true,
                _ => {}
            }
        }
    }

    gta_top_header(ui, screen, "Armazenamento", &[], 0, style, None);
    let split = screen.left() + screen.width() * 0.47;
    let left = Rect::from_min_max(pos2(screen.left() + 24.0, screen.top() + 95.0), pos2(split, screen.bottom() - 62.0));
    let right = Rect::from_min_max(pos2(split + 38.0, left.top()), pos2(screen.right() - 28.0, left.bottom()));
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(left), |ui| {
        ScrollArea::vertical().max_height(left.height()).show(ui, |ui| {
            for (idx, row) in state.rows.iter().enumerate() {
                let size = bytes(row.cache + row.exe + row.dependencias + row.dados + row.logs + row.build);
                let selected = idx == state.selected;
                let action = gta_action_row(ui, Id::new(("storage_version", idx)), &row.nome, &size, None,
                    selected, true, &app.motion).with_help("Armazenamento", selected);
                if selected && scroll { ui.scroll_to_cursor(Some(egui::Align::Center)); }
                if action.clicked { state.selected = idx; }
            }
        });
    });
    ui.allocate_new_ui(egui::UiBuilder::new().max_rect(right), |ui| {
        ScrollArea::vertical().max_height(right.height()).show(ui, |ui| {
            if let Some(row) = state.rows.get(state.selected) {
                gta_description_header(ui, &row.nome, None);
                ui.label(row.time());
                ui.colored_label(TEXT_MUTED, "Tamanhos dos arquivos. Caminhos compartilhados podem aparecer em mais de uma versão.");
                ui.add_space(8.0);
                gta_kv_line(ui, "Executável", &bytes(row.exe), TEXT_PRIMARY);
                if row.dependencias != 0 { gta_kv_line(ui, "Dependências", &bytes(row.dependencias), TEXT_PRIMARY); }
                gta_kv_line(ui, "Cache regenerável", &bytes(row.cache), TEXT_PRIMARY);
                if row.build > 0 { gta_kv_line(ui, "Build separado", &bytes(row.build), TEXT_PRIMARY); }
                gta_kv_line(ui, "Dados e saves protegidos", &bytes(row.dados), TEXT_PRIMARY);
                gta_kv_line(ui, "Logs", &bytes(row.logs), TEXT_PRIMARY);
                ui.add_space(6.0);
                let protected = row.id == active || row.id == "ciclo1";
                let enabled = !protected && !locked && state.in_flight.is_none();
                if protected { ui.colored_label(TEXT_MUTED, "Versão em uso ou principal protegida."); }
                for (label, category, value, allowed) in [
                    ("Limpar cache próprio", "cache", row.cache, row.cache_removivel),
                    ("Limpar arquivos de build", "build", row.build, true),
                    ("Limpar logs técnicos", "logs", row.logs_removiveis, true),
                ] {
                    let button = ui.add_enabled(enabled && allowed && value > 0, egui::Button::new(label));
                    if button.clicked() {
                        state.pending = Some(Action::Clear { id: row.id.clone(), category, bytes: value });
                    }
                    help::tooltip(button, label);
                }
                let id = row.id.clone();
                state.render_retire(ui, &app.paths.launcher_root, &id, retire_blocks.get(&id).copied().flatten(), false);
            }
            if let Some(message) = state.consultation.message() {
                let response = ui.colored_label(TEXT_SECONDARY, message);
                help::tooltip(response, "Consultar atualizações");
            }
            if let Some(notice) = &state.notice {
                ui.add_space(8.0);
                ui.label(notice);
            }
        });
    });

    let available = !locked && state.in_flight.is_none();
    let prompts = [
        FooterPrompt { label: "Consultar atualizações", glyph: PromptGlyph::Confirm, enabled: available, id: "check" },
        FooterPrompt { label: "Atualizar inventário", glyph: PromptGlyph::Triangle, enabled: available, id: "refresh" },
        FooterPrompt { label: "Voltar", glyph: PromptGlyph::Back, enabled: !locked, id: "back" },
    ];
    match gta_footer_prompts(ui, screen, &prompts, style) {
        Some("check") => check = true,
        Some("refresh") => refresh = true,
        Some("back") => back = true,
        _ => {}
    }
    if state.pending.is_some() { return; }
    if back {
        app.versions_tab = 0;
        app.go_screen(Screen::Versions);
    } else if check && available {
        state.launch(&app.paths.launcher_root, &active, Action::Check);
    } else if refresh && available {
        state.launch(&app.paths.launcher_root, &active, Action::Inventory);
    }
}

pub fn render_confirmation(app: &mut LauncherApp, ctx: &egui::Context, actions: &[NavAction]) {
    let active = app.active_version().entry.id.clone();
    let capturing = app.capture.is_some();
    let retire_blocked = match &app.management.pending {
        Some(Action::Retire { id, .. }) => retire_block(app, id),
        _ => None,
    };
    let state = &mut app.management;
    if state.capture_check && state.pending.is_none() && state.check_finished.is_some() {
        state.capture_check = false;
        if let Some(id) = state.first_available().map(|u| u.id.clone()) {
            state.prepare_update(&id);
        }
    }
    if let Some(action) = state.pending.clone() {
        egui::Modal::new(Id::new("management_confirmation")).show(&ctx, |ui| {
            ui.set_max_width(510.0);
            let message = match &action {
                Action::Update(update) => {
                    let installed = update.atual.as_deref().unwrap_or_default();
                    let name = update.nome.strip_suffix(installed).unwrap_or(&update.nome).trim();
                    let target = &update.nova;
                    if update.resumo.is_some() {
                        format!("Instalar {name} {target}?")
                    } else if update.bloqueada {
                        format!("Migração bloqueada · {name} {installed} para {target}")
                    } else {
                        format!("Atualizar {name} {installed} para {target}?")
                    }
                }
                Action::Clear { category, bytes: size, .. } => format!("Remover {category} e liberar até {}?", bytes(*size)),
                Action::Retire { name, .. } => format!("Remover {name}?"),
                _ => String::new(),
            };
            gta_description_header(ui, &message, None);
            let advice = match action {
                Action::Update(ref update) if update.bloqueada => "A versão anterior fica disponível. A migração precisa de revisão.",
                Action::Update(ref update) => update.advice(),
                Action::Retire { .. } => "A versão sai do catálogo e seus binários são apagados. Saves, configurações, dados, cache, manifestos e logs ficam no disco.",
                _ => "Os saves, o manifesto mestre e os logs de partidas ficam protegidos.",
            };
            if advice.starts_with("Esta versão precisa reaquecer.") {
                ui.label(egui::RichText::new(advice).strong().color(STATE_WARN));
            } else {
                ui.label(advice);
            }
            if let Action::Update(update) = &action {
                help::focus(&ctx, if update.resumo.is_some() { "Resumo da versão" } else { "Compatibilidade do cache" });
                if update.resumo.is_some() {
                    ui.label("A instalação usa outra pasta e mantém a versão anterior.");
                    if update.previa { ui.colored_label(STATE_WARN, "Pré-release ou build de teste."); }
                }
                if let Some(reason) = &update.motivo { ui.colored_label(TEXT_SECONDARY, reason); }
            }
            if let Action::Retire { plan, .. } = &action {
                ui.label(format!("Substituta instalada e verificada: {}", plan.substituta));
                ui.label(format!("Pasta dos binários: {}", plan.pasta));
                ui.label(format!("Tamanho dos arquivos a remover: {}", bytes(plan.bytes)));
            }
            let blocked = match &action {
                Action::Update(_) if app.system.queue_paused => Some("A fila está pausada."),
                Action::Update(update) if app.system.disk_free_gb.is_some_and(|free| free < if update.oficial { 2.0 } else { 6.0 }) =>
                    Some("Libere espaço antes de instalar."),
                Action::Retire { .. } => retire_blocked,
                _ => None,
            };
            if let Some(reason) = blocked {
                let label = ui.colored_label(STATE_WARN, reason);
                if reason.starts_with("Libere espaço") { help::tooltip(label, "Espaço livre"); }
            }
            let can_confirm = blocked.is_none() && state.in_flight.is_none() && !matches!(&action, Action::Update(update) if update.bloqueada);
            let confirm = ui.add_enabled(can_confirm, egui::Button::new(if matches!(action, Action::Retire { .. }) {
                "Confirmar remoção"
            } else {
                "Confirmar"
            }));
            let cancel = ui.button("Cancelar");
            if cancel.clicked() || actions.contains(&NavAction::Back) {
                state.clear_confirmation();
            } else if !capturing && can_confirm && (confirm.clicked() || actions.contains(&NavAction::Confirm)) {
                state.pending = None;
                state.launch(&app.paths.launcher_root, &active, action.clone());
            }
            let topic = match action {
                Action::Update(_) => "Compatibilidade do cache",
                Action::Retire { .. } => "Remover versão anterior",
                Action::Clear { category: "cache", .. } => "Limpar cache próprio",
                Action::Clear { category: "build", .. } => "Limpar arquivos de build",
                _ => "Limpar logs técnicos",
            };
            help::tooltip(confirm, topic);
            help::tooltip(cancel, "Voltar");
        });
    }
}
