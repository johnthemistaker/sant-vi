pub mod anim;
pub mod components;
mod cache_measure;
pub mod icons;
mod management;
mod maintenance;
mod portable;
pub mod help;
pub mod screens;
pub mod theme;

use crate::core::launcher::{
    LauncherSnapshot, UiPreferences, WorkspacePaths, format_vars, parse_vars,
    streamline_dir_for,
};
use crate::core::manifest::manifest_invalidation_causes;
use crate::core::model::{
    JobEvent, LastPlay, LaunchMode, Res, RuntimeConfig, SystemState, Values, VersionStatus,
    NativeFg, NextMods, NextSave, SaveChoice, NATIVE_FG_ID,
};
use crate::core::next;
use crate::core::output::{LogLevel, fps_status};
use crate::core::settings_schema::{
    SETTINGS, SettingDef, SettingSection, choice_label, find_setting,
};
use crate::input::{InputRouter, NavAction, PromptPreference, PromptStyle};
use crate::ui::anim::MotionState;
use crate::ui::components::*;
use crate::ui::theme::*;
use eframe::egui::{self, Color32, Context, UserData, ViewportCommand};
use std::collections::{BTreeMap, VecDeque};
use std::path::PathBuf;
use std::sync::mpsc::{self, Receiver};
use std::time::{Duration, Instant};

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum Screen {
    Pause,
    Settings,
    Versions,
    Profiles,
    Sessions,
    CacheSaves,
    Diagnostics,
    Storage,
    Guide,
    Progress,
}

impl Screen {
    #[allow(dead_code)]
    pub fn capture_filename(self) -> &'static str {
        match self {
            Self::Pause => "pause.png",
            Self::Settings => "configuracoes.png",
            Self::Versions => "versoes.png",
            Self::Profiles => "perfis.png",
            Self::Sessions => "sessoes.png",
            Self::CacheSaves => "cache_saves.png",
            Self::Diagnostics => "diagnostico.png",
            Self::Storage => "armazenamento.png",
            Self::Guide => "guia.png",
            Self::Progress => "progresso.png",
        }
    }
}

pub struct JobStep {
    pub tag: &'static str,
    pub name: &'static str,
    pub state: String,
    pub detail: String,
}

pub struct ActiveJob {
    pub mode: LaunchMode,
    pub next_save: Option<NextSave>,
    pub next_mods: Option<NextMods>,
    pub version_name: String,
    pub console: String,
    pub command_preview: String,
    pub steps: Vec<JobStep>,
    pub output: VecDeque<String>,
    pub error: Option<String>,
    pub warning_count: u32,
    pub fps_status: Option<String>,
    pub fork: bool,
    pub receiver: Receiver<JobEvent>,
    pub done: Option<i32>,
}

impl ActiveJob {
    pub fn new(
        mode: LaunchMode,
        fork: bool,
        version_name: String,
        console: String,
        command_preview: String,
        receiver: Receiver<JobEvent>,
    ) -> Self {
        let all = [
            ("exe", "Conferir executável e SHA-256"),
            ("backup", "Backup verificado dos saves"),
            ("manifesto", "Preparar cache e manifesto quente"),
            ("abrir", "Iniciar runtime"),
            ("jogar", "Sessão em execução"),
            ("restaurar", "Restaurar manifesto mestre"),
        ];
        let steps = all
            .into_iter()
            .filter(|(tag, _)| match mode {
                LaunchMode::Backup => *tag == "backup",
                LaunchMode::Restore70 => *tag == "restaurar",
                _ => true,
            })
            .map(|(tag, name)| {
                let skip = match (fork, mode, tag) {
                    (true, LaunchMode::Play | LaunchMode::Preload | LaunchMode::DryRun, "backup") =>
                        "O fork permite backup separado em Saves e Cache.",
                    (true, _, "manifesto") => "O fork gerencia seu próprio cache.",
                    (true, _, "restaurar") => "O fork preserva o manifesto mestre.",
                    _ => "",
                };
                JobStep {
                    tag,
                    name: if mode == LaunchMode::Restore70 {
                        "Restaurar save 70% limpo"
                    } else if fork && mode == LaunchMode::Backup {
                        "Backup dos dados do fork"
                    } else {
                        name
                    },
                    state: if skip.is_empty() { String::new() } else { "na".into() },
                    detail: skip.into(),
                }
            })
            .collect();
        Self {
            mode,
            next_save: None,
            next_mods: None,
            version_name,
            console,
            command_preview,
            steps,
            output: VecDeque::new(),
            error: None,
            warning_count: 0,
            fps_status: None,
            fork,
            receiver,
            done: None,
        }
    }

    pub fn poll(&mut self) -> bool {
        let mut finished = false;
        while let Ok(ev) = self.receiver.try_recv() {
            match ev {
                JobEvent::Line(line, level) => {
                    if let Some((meta, detail)) = line
                        .strip_prefix("[etapa:")
                        .and_then(|l| l.split_once("] "))
                    {
                        if let Some((tag, st)) = meta.split_once('|') {
                            if let Some(step) = self.steps.iter_mut().find(|s| s.tag == tag) {
                                step.state = st.to_owned();
                                step.detail = detail.to_owned();
                            }
                        }
                        continue;
                    }
                    match level {
                        LogLevel::Error => self.error = Some(line.clone()),
                        LogLevel::Warn => self.warning_count = self.warning_count.saturating_add(1),
                        LogLevel::Info => {
                            if let Some(status) = fps_status(&line) {
                                self.fps_status = Some(status);
                            }
                        }
                        LogLevel::Plain if !self.fork => self.infer_step_from_line(&line),
                        _ => {}
                    }
                    if !line.is_empty() {
                        if self.output.len() >= 220 {
                            self.output.pop_front();
                        }
                        self.output.push_back(line);
                    }
                }
                JobEvent::Done(res) => {
                    match res {
                        Ok(code) => {
                            self.done = Some(code);
                            if code != 0 && self.error.is_none() {
                                self.error = Some(format!("O procedimento encerrou com código {code}."));
                            }
                        }
                        Err(e) => {
                            self.done = Some(1);
                            self.error = Some(e);
                        }
                    }
                    if self.done == Some(0) {
                        if self.mode == LaunchMode::DryRun {
                            for s in &mut self.steps {
                                if s.state.is_empty() {
                                    s.state = if s.tag == "exe" || s.tag == "manifesto" {
                                        "ok".into()
                                    } else {
                                        "plano".into()
                                    };
                                }
                            }
                        } else if self.mode == LaunchMode::Backup {
                            if let Some(s) = self.steps.first_mut().filter(|s| s.state.is_empty()) {
                                s.state = "ok".into();
                                s.detail = "Cópia concluída e conferida por SHA-256.".into();
                            }
                        } else {
                            for s in &mut self.steps {
                                if s.state.is_empty() || s.state == "ativo" {
                                    s.state = "ok".into();
                                }
                            }
                        }
                    } else if let Some(s) = self.steps.iter_mut().rev().find(|s| s.state == "ativo") {
                        s.state = "falha".into();
                    }
                    finished = true;
                }
            }
        }
        finished
    }

    fn infer_step_from_line(&mut self, line: &str) {
        let set_step = |steps: &mut [JobStep], tag: &str, st: &str, detail: &str| {
            if let Some(s) = steps.iter_mut().find(|x| x.tag == tag) {
                if s.state.is_empty() || s.state == "ativo" || st == "ok" || st == "aviso" {
                    s.state = st.to_owned();
                    s.detail = detail.to_owned();
                }
            }
        };
        if line.starts_with("SHA atual:") {
            set_step(&mut self.steps, "exe", "ok", line);
        } else if line.contains("Backup do save conferido") || line.contains("Backup conferido") {
            set_step(&mut self.steps, "backup", "ok", line);
        } else if line.starts_with("Manifesto ativo:") || line.starts_with("Aquecimento:") {
            let st = if line.contains("precisa aquecer") { "aviso" } else { "ok" };
            set_step(&mut self.steps, "manifesto", st, line);
        } else if line.starts_with("Log:") || line.starts_with("Runtime iniciado") {
            set_step(&mut self.steps, "abrir", "ok", line);
            set_step(&mut self.steps, "jogar", "ativo", "Runtime em execução.");
        } else if line.contains("restaurado e conferido") || line.contains("devolvido e conferido") {
            set_step(&mut self.steps, "restaurar", "ok", line);
        }
    }
}

pub struct CaptureAutomation {
    pub output_dir: PathBuf,
    pub step: usize,
    pub waiting_png: bool,
    pub settings_only: bool,
    pub since: Instant,
    pub done: bool,
}

pub struct LauncherApp {
    pub paths: WorkspacePaths,
    pub snap: LauncherSnapshot,
    pub system: SystemState,
    tools: maintenance::Maintenance,

    pub input: InputRouter,
    pub motion: MotionState,

    // Navegação principal
    pub screen: Screen,
    pub private_save: bool,
    pub next_save: NextSave,
    pub next_mods: NextMods,
    pub private_save_70: bool,
    pub pause_nav_idx: usize,
    pub pause_right_focus: bool,

    // Versão & Perfil selecionados (separados!)
    pub selected_version: usize,
    pub active_console: String, // "series-x" | "series-s" (perfil ativo!)

    // Rascunhos de edição
    pub ini_drafts: Values,
    inactive_ini_drafts: BTreeMap<PathBuf, Values>,
    pub runtime_drafts: BTreeMap<String, RuntimeConfig>,
    pub vars_editor_text: String,
    pub vars_editor_error: Option<String>,

    // Estado da tela de Configurações
    pub settings_tab: usize,
    pub settings_row: usize,
    pub settings_search: String,
    pub resolution_restart_advisory: bool,

    // Estado das demais telas
    pub versions_tab: usize,
    pub versions_row: usize,
    pub profiles_tab: usize,
    pub profiles_row: usize,
    pub new_profile_name: String,
    pub sessions_tab: usize,
    pub sessions_row: usize,
    pub cache_tab: usize,
    pub cache_row: usize,
    pub guide_from: Screen,
    pub guide_row: usize,
    pub guide_scroll: bool,
    pub diagnostic_row: usize,

    // Modal de confirmação / aviso
    pub modal_resolution_prompt: bool,
    modal_warm_prompt: bool,

    // Operação ativa e feedback
    pub job: Option<ActiveJob>,
    portable: portable::PortableProfile,
    management: management::Management,
    last_play: Option<LastPlay>,
    pending_play: Option<LastPlay>,
    pub notice: Option<(bool, String)>, // (is_error, message)

    // Captura automatizada (--capturas PASTA)
    pub capture: Option<CaptureAutomation>,
    pub allow_close: bool,
}

impl LauncherApp {
    pub fn new(
        cc: &eframe::CreationContext<'_>,
        capture_dir: Option<PathBuf>,
        reduced_motion: bool,
    ) -> Res<Self> {
        install_theme(&cc.egui_ctx);
        Self::from_paths(WorkspacePaths::discover()?, capture_dir, reduced_motion)
    }

    fn from_paths(paths: WorkspacePaths, capture_dir: Option<PathBuf>, reduced_motion: bool) -> Res<Self> {
        let snap = paths.snapshot()?;
        let system = SystemState::default();
        let mut tools = maintenance::Maintenance::default();
        tools.invalidate();

        let selected_version = snap.versions.iter()
            .position(|v| v.entry.estado == "em-uso").unwrap_or(0);
        let active_console = snap.versions[selected_version].entry.console.clone();
        let vars_editor_text = format_vars(&snap.versions[selected_version].entry.runtime_config().vars);
        let last_play = paths.load_last_play();
        let loaded_profile = paths.load_joao_profile();
        let portable_notice = loaded_profile.as_ref().err().map(|error| (true, error.clone()));
        let portable_values = loaded_profile.ok().flatten().unwrap_or_else(|| {
            snap.versions.iter().find(|version| version.entry.id == "ciclo1")
                .and_then(|version| snap.settings.get(&paths.ini_path).and_then(|ini| ini.as_ref().ok())
                    .map(|ini| {
                        let build = snap.capabilities.build(&version.entry.commit);
                        let mut values = crate::core::capabilities::values(build, ini);
                        if let Some(build) = build {
                            for key in build.fields.keys() { values.entry(key.clone()).or_insert_with(|| "default".into()); }
                        }
                        values
                    }))
                .unwrap_or_default()
        });
        let default_sessions_row = first_gameplay_boot_row(&snap.sessions);
        let ui_prefs = paths.load_ui_prefs();
        let mut input = InputRouter::new();
        input.preference = match ui_prefs.prompt_preference.as_str() {
            "playstation" => PromptPreference::PlayStation,
            "keyboard" => PromptPreference::Keyboard,
            _ => PromptPreference::Auto,
        };
        let eff_reduced = ui_prefs.reduced_motion.unwrap_or(reduced_motion);
        let now = Instant::now();

        Ok(Self {
            paths,
            snap,
            system,
            tools,
            input,
            motion: MotionState::new(eff_reduced),
            screen: Screen::Pause,
            private_save: false,
            next_save: NextSave::default(),
            next_mods: NextMods::default(),
            private_save_70: false,
            pause_nav_idx: 0,
            pause_right_focus: true,
            selected_version,
            active_console,
            ini_drafts: Values::new(),
            inactive_ini_drafts: BTreeMap::new(),
            runtime_drafts: BTreeMap::new(),
            vars_editor_text,
            vars_editor_error: None,
            settings_tab: 0,
            settings_row: 0,
            settings_search: String::new(),
            resolution_restart_advisory: false,
            versions_tab: 0,
            versions_row: 0,
            profiles_tab: 0,
            profiles_row: 0,
            new_profile_name: String::new(),
            sessions_tab: 0,
            sessions_row: default_sessions_row,
            cache_tab: 0,
            cache_row: 0,
            guide_from: Screen::Pause,
            guide_row: 0,
            guide_scroll: false,
            diagnostic_row: 0,
            modal_resolution_prompt: false,
            modal_warm_prompt: false,
            job: None,
            management: management::Management::default(),
            last_play,
            pending_play: None,
            portable: portable::PortableProfile { values: portable_values, ..Default::default() },
            notice: portable_notice,
            capture: capture_dir.map(|output_dir| CaptureAutomation {
                output_dir,
                step: 0,
                waiting_png: false,
                settings_only: false,
                since: now,
                done: false,
            }),
            allow_close: false,
        })
    }

    pub fn active_version(&self) -> &VersionStatus {
        &self.snap.versions[self.selected_version]
    }

    pub fn selected_save_dir(&self) -> PathBuf {
        if self.active_version().entry.is_sant_vi_next() && self.next_save == NextSave::Test70 {
            self.paths.sant_vi_root.join(r"forks\sant-vi-next\data-save-70pct")
        } else {
            self.paths.save_dir.clone()
        }
    }

    pub fn is_busy(&self) -> bool {
        self.tools.busy() || self.management.busy() || self.job.as_ref().is_some_and(|j| j.done.is_none())
    }

    pub fn current_runtime_draft(&self) -> RuntimeConfig {
        let mut cfg = self
            .runtime_drafts
            .get(&self.active_version().entry.id)
            .cloned()
            .unwrap_or_else(|| self.active_version().entry.runtime_config());
        cfg.console = self.active_console.clone();
        cfg
    }

    pub fn set_runtime_draft(&mut self, cfg: RuntimeConfig) {
        self.active_console = cfg.console.clone();
        self.runtime_drafts
            .insert(self.active_version().entry.id.clone(), cfg);
    }

    pub fn go_screen(&mut self, next: Screen) {
        if self.screen != next {
            self.screen = next;
            self.motion.on_screen_change();
        }
    }

    pub fn set_notice(&mut self, res: Res<String>) {
        self.notice = Some(match res {
            Ok(m) => (false, m),
            Err(e) => (true, e),
        });
    }

    pub fn select_version(&mut self, idx: usize) {
        if idx >= self.snap.versions.len() || idx == self.selected_version || self.is_busy() {
            return;
        }
        let old_path = self.paths.settings_path(self.active_version()).ok();
        let new_path = self.paths.settings_path(&self.snap.versions[idx]).ok();
        self.switch_ini_drafts(old_path, new_path);
        self.selected_version = idx;
        let entry = &self.snap.versions[idx].entry;
        self.active_console = self.runtime_drafts.get(&entry.id)
            .map_or_else(|| entry.console.clone(), |draft| draft.console.clone());
        self.vars_editor_text = format_vars(&self.current_runtime_draft().vars);
        self.vars_editor_error = None;
        self.motion.on_row_change();
    }

    pub fn save_ui_prefs(&mut self) {
        if self.capture.is_some() {
            return;
        }
        let pref_str = match self.input.preference {
            PromptPreference::Auto => "auto",
            PromptPreference::PlayStation => "playstation",
            PromptPreference::Keyboard => "keyboard",
        };
        let prefs = UiPreferences {
            prompt_preference: pref_str.to_owned(),
            reduced_motion: Some(self.motion.reduced),
        };
        if let Err(error) = self.paths.save_ui_prefs(&prefs) {
            self.set_notice(Err(error));
        }
    }

    pub fn current_fg_backend(&self) -> String {
        let version = self.active_version();
        // The fork script constructs its environment and discards inherited LARP/CLANCY variables.
        match version.effective_env.get("LARP_FG_BACKEND").filter(|_| version.entry.forks.is_none())
            .map(|s| s.trim().to_ascii_lowercase()) {
            Some(v) if v == "streamline" || v == "sl" => "streamline".into(),
            Some(v) if v == "ngx" => "ngx".into(),
            _ => "default".into(),
        }
    }

    pub fn frame_generator_choice(&self) -> &str {
        if self.active_version().entry.is_sant_vi_next() {
            return self.ini_draft_value("frame_generator");
        }
        let requested = if self.fg_uses_build_ini() {
            Some(self.ini_saved_value("frame_generator"))
        } else {
            self.portable.values.get("frame_generator").map(String::as_str)
        };
        match requested {
            Some("xefg") => match self.frame_multiplier() {
                "2x" => "xefg2",
                "3x" => "xefg3",
                "4x" => "xefg4",
                _ => "xefg",
            },
            Some(choice) => choice,
            None => match self.ini_draft_value("frame_generator") {
                "dlss" => match self.active_version().entry.id.as_str() {
                    NATIVE_FG_ID => self.current_runtime_draft().fg_nativo.map_or("dlss", NativeFg::key),
                    "fg-streamline" => "streamline",
                    _ => "dlss",
                },
                choice => choice,
            },
        }
    }

    pub fn frame_multiplier(&self) -> &str {
        if self.active_version().entry.is_sant_vi_next() {
            return self.ini_draft_value("frame_generation");
        }
        if self.fg_uses_build_ini() {
            return self.ini_saved_value("frame_generation");
        }
        self.portable.values.get("frame_generation").map(String::as_str)
            .unwrap_or_else(|| self.ini_draft_value("frame_generation"))
    }

    pub fn fg_uses_build_ini(&self) -> bool {
        let entry = &self.active_version().entry;
        entry.is_sant_vi_next() || entry.forks.as_ref().is_some_and(|fork| fork.fg_per_version)
    }

    pub fn multiplier_support(&self, value: &str) -> crate::core::capabilities::Support {
        use crate::core::capabilities::Support;
        let choice = self.frame_generator_choice();
        let entry = &self.active_version().entry;
        if entry.is_sant_vi_next() {
            return next::multiplier(self.snap.capabilities.build(&entry.commit), choice, value);
        }
        if matches!(value, "default" | "off") {
            return self.selected_field_support("frame_generation", value);
        }
        if choice.starts_with("xefg") {
            return match value {
                "2x" => self.generator_support("xefg2"),
                "3x" => self.generator_support("xefg3"),
                "4x" => self.generator_support("xefg4"),
                _ => Support::Unavailable("Intel XeFG aceita 2× neste adaptador"),
            };
        }
        let field = self.selected_field_support("frame_generation", value);
        if field != Support::Ready { return field; }
        let caps = self.snap.capabilities.build(&self.active_version().entry.commit).unwrap();
        let tech = match choice {
            "uniforme" | "streamline" => "dlss",
            other => other,
        };
        // The Apex provider falls back to NGX when the requested count exceeds its reported cap.
        let limit = if matches!(tech, "anr" | "default") { Some(2) } else { caps.fg_limits.get(tech).copied() };
        let factor = value.strip_suffix('x').and_then(|s| s.parse::<u8>().ok());
        match (factor, limit) {
            (Some(factor), Some(limit)) if factor <= limit => Support::Ready,
            (_, Some(2)) => Support::Unavailable("Este modo aceita apenas 2× no Sant Launcher"),
            (_, Some(_)) => Support::Unavailable("Multiplicador acima do limite desta rota"),
            _ => Support::Unknown("Limite deste gerador ainda sem verificação"),
        }
    }

    pub fn is_vodka(&self) -> bool {
        self.active_version().entry.forks.as_ref().is_some_and(|fork|
            fork.repo.eq_ignore_ascii_case("skuza-oss/vodka"))
    }

    fn selected_field_support(&self, key: &str, choice: &str) -> crate::core::capabilities::Support {
        let version = self.active_version();
        crate::core::capabilities::field_support(
            self.snap.capabilities.build(&version.entry.commit), key, choice,
        )
    }

    fn next_support(&self, key: &str, value: &str) -> crate::core::capabilities::Support {
        let version = self.active_version();
        if !version.sha_ok {
            return crate::core::capabilities::Support::Unavailable("Executável da Next ausente ou divergente");
        }
        next::support(self.snap.capabilities.build(&version.entry.commit), &version.entry.exe, key, value)
    }

    pub fn generator_support(&self, choice: &str) -> crate::core::capabilities::Support {
        use crate::core::capabilities::Support;
        if self.active_version().entry.is_sant_vi_next() {
            return self.next_support("frame_generator", choice);
        }
        if self.fg_uses_build_ini() && matches!(choice, "anr" | "uniforme" | "streamline") {
            return Support::Unavailable("Este gerador exige outra variante do runtime");
        }
        let version = self.active_version();
        let native = version.entry.id == NATIVE_FG_ID;
        if choice == "anr" && crate::core::launcher::has_separate_anr_recipe(&version.entry.id) {
            return match version.local_anr {
                Some(Ok(())) if !version.sha_ok => Support::Unavailable("Executável padrão ausente ou divergente"),
                Some(Ok(())) if self.active_console != "series-x" =>
                    Support::Unavailable("ANR local requer o console Series X"),
                Some(Ok(())) => self.selected_field_support("frame_generator", "dlss"),
                Some(Err(reason)) => Support::Unavailable(reason),
                None => Support::Unavailable("Sem receita ANR para esta revisão"),
            };
        }
        if choice == "anr" && version.entry.forks.is_some() {
            return match version.local_anr {
                Some(Ok(())) if version.sha_ok => self.generator_support("dlss"),
                Some(Ok(())) => Support::Unavailable("Executável padrão ausente ou divergente"),
                Some(Err(reason)) => Support::Unavailable(reason),
                None if self.snap.capabilities.build(&version.entry.commit).is_none() =>
                    Support::Unknown("ANR sem capacidades verificadas para esta build"),
                None => Support::Unavailable("Sem variante ANR verificada para esta build"),
            };
        }
        if choice.starts_with("xefg") {
            if !version.sha_ok { return Support::Unavailable("Executável ausente ou divergente"); }
            if !self.xefg_recipe_verified() { return Support::Unavailable("Sem variante XeFG verificada para esta revisão"); }
            if !self.xefg_sdk_present() { return Support::Unavailable("SDK Intel XeFG ausente ou divergente"); }
            return match choice.strip_prefix("xefg").and_then(|n| n.parse::<u8>().ok()) {
                Some(2..=crate::core::launcher::XEFG_MAX_FACTOR) => Support::Ready,
                Some(_) => Support::Unavailable("Intel XeFG aceita 2× neste adaptador"),
                None => Support::Unavailable("Escolha o multiplicador XeFG 2×"),
            };
        }
        let field = self.selected_field_support("frame_generator", match choice {
            "anr" | "uniforme" | "streamline" => "dlss",
            _ => choice,
        });
        if field != Support::Ready { return field; }
        if !version.sha_ok {
            return Support::Unavailable("Executável ausente ou divergente");
        }
        let caps = self.snap.capabilities.build(&version.entry.commit).expect("campo verificado na matriz");
        let runtime_choice = match choice {
            "streamline" | "uniforme" | "anr" => "dlss",
            other => other,
        };
        if runtime_choice != "default"
            && !caps.fg_limits.contains_key(runtime_choice)
        {
            return Support::Unknown("Rota de geração ainda sem verificação no código desta revisão");
        }
        let exe = std::path::Path::new(&version.entry.exe);
        let streamline = || if self.is_vodka() {
            // Vodka's Streamline loader only searches <exe>/streamline in the fork environment.
            exe.parent().is_some_and(|bin| streamline_dir_for(exe, &Values::from([
                ("LARP_STREAMLINE_DIR".into(), bin.join("streamline").to_string_lossy().into_owned())
            ])).is_some())
        } else {
            streamline_dir_for(exe, &version.effective_env).is_some()
        };
        let ngx = || Self::sdk_file(version, "LARP_DLSS_PATH", "dlss", "nvngx_dlssg.dll");
        let forced_streamline = self.current_fg_backend() == "streamline";
        let reason = match choice {
            "anr" if !native || !caps.backends.contains_key("anr") =>
                Some("ANR indisponível nesta build"),
            "anr" if self.active_console != "series-x" =>
                Some("ANR nesta build requer o console Series X"),
            "anr" if !std::path::Path::new(&version.entry.fg_anr_path).is_file() =>
                Some("DLL da Apex não instalada"),
            "uniforme" if !native || !caps.backends.contains_key("uniform") =>
                Some("Cadência uniforme indisponível nesta build"),
            "dlss" if native && !caps.backends.contains_key("uniform") =>
                return Support::Unknown("Rota NGX da build FG nativo ainda sem verificação"),
            "uniforme" | "dlss" if native && self.active_console != "series-x" =>
                Some("DLSS-G nesta build requer o console Series X"),
            "fsr" | "mvfg" | "ditto" if forced_streamline =>
                Some("Streamline forçado nesta variante toma a rota de apresentação"),
            "streamline" if !forced_streamline && !self.is_vodka() =>
                Some("Esta build não está configurada para forçar Streamline"),
            "streamline" if !caps.backends.contains_key("streamline") =>
                Some("Streamline indisponível nesta build"),
            "streamline" if !streamline() => Some("DLLs Streamline não instaladas"),
            "dlss" if self.is_vodka() || forced_streamline =>
                (!streamline()).then_some("DLLs Streamline não instaladas"),
            "dlss" | "uniforme" if !ngx() => Some("DLL do DLSS-G não instalada"),
            "fsr" if !["amd_fidelityfx_loader_dx12.dll", "amd_fidelityfx_framegeneration_dx12.dll"]
                .iter().all(|file| Self::sdk_file(version, "LARP_FSR_PATH", "fsr", file)) =>
                Some("FSR requer o carregador FidelityFX e a DLL de geração de quadros"),
            "ditto" if !self.ditto_dir().is_some_and(|dir| dir.join("amd_fidelityfx_dx12.dll").is_file()) =>
                Some("DLL do DittoSR ausente"),
            "ditto" if !self.ditto_dir().and_then(|dir| std::fs::read_to_string(dir.join("dittosr.ini")).ok())
                .is_some_and(|ini| ini.lines().filter_map(crate::core::settings_schema::parse_entry)
                    .filter(|(key, _)| key.eq_ignore_ascii_case("frame_gen")).last().is_some_and(|(_, value)| value == "1")) =>
                Some("DittoSR requer frame_gen=1 no dittosr.ini"),
            _ => None,
        };
        reason.map_or(Support::Ready, Support::Unavailable)
    }

    fn sdk_file(version: &VersionStatus, env: &str, folder: &str, filename: &str) -> bool {
        let from_env = || version.effective_env.get(env).filter(|value| !value.trim().is_empty())
            .map(PathBuf::from);
        let adjacent = || std::path::Path::new(&version.entry.exe).parent().map(|bin| bin.join(folder));
        // O procedimento de forks define os diretórios de SDK junto ao executável.
        let dir = if version.entry.forks.is_some() { adjacent() } else { from_env().or_else(adjacent) };
        dir.is_some_and(|path| path.join(filename).is_file())
    }

    pub fn upscaler_support(&self, choice: &str) -> crate::core::capabilities::Support {
        use crate::core::capabilities::Support;
        let version = self.active_version();
        if version.entry.is_sant_vi_next() {
            return self.next_support("upscaler", choice);
        }
        if choice == "xess" {
            return if !version.sha_ok || !self.snap.xess_sdk_valid {
                Support::Unavailable("Executável ou SDK Intel XeSS-SR ausente ou divergente")
            } else if self.snap.local_xess.contains(&version.entry.id)
                || self.selected_field_support("upscaler", "xess") == Support::Ready {
                Support::Ready
            } else {
                Support::Unavailable("Sem implementação XeSS-SR verificada para esta versão")
            };
        }
        let field = self.selected_field_support("upscaler", choice);
        if field != Support::Ready { return field; }
        if !version.sha_ok { return Support::Unavailable("Executável ausente ou divergente"); }
        let reason = match choice {
            "dlss" if !Self::sdk_file(version, "LARP_DLSS_PATH", "dlss", "nvngx_dlss.dll") => Some("DLL do DLSS-SR não instalada"),
            "fsr" if !Self::sdk_file(version, "LARP_FSR_PATH", "fsr", "amd_fidelityfx_upscaler_dx12.dll") => Some("DLL do FSR não instalada"),
            "dittosr" if !self.ditto_upscaler_available() => Some("Arquivos do DittoSR não instalados"),
            _ => None,
        };
        reason.map_or(Support::Ready, Support::Unavailable)
    }

    pub fn select_frame_generator(&mut self, choice: &str) {
        if self.is_busy() { return; }
        if let Some(reason) = self.generator_support(choice).reason() {
            self.set_notice(Err(reason.into()));
            return;
        }
        if let Some(factor) = choice.strip_prefix("xefg").and_then(|value| value.parse::<u8>().ok()) {
            self.set_profile_generator("xefg", Some(factor));
        } else {
            self.set_profile_generator(choice, (choice == "anr").then_some(2));
        }
    }

    pub fn ditto_upscaler_available(&self) -> bool {
        self.ditto_dir().is_some_and(|dir| dir.join("amd_fidelityfx_dx12.dll").is_file())
    }

    fn ditto_dir(&self) -> Option<PathBuf> {
        let version = self.active_version();
        version.effective_env.get("LARP_DITTOSR_PATH")
            .filter(|p| version.entry.forks.is_none() && !p.trim().is_empty())
            .map(PathBuf::from)
            .or_else(|| std::path::Path::new(&version.entry.exe).parent().map(|bin| bin.join("dittosr")))
    }

    pub fn sync_vars_from_editor(&mut self) {
        match parse_vars(&self.vars_editor_text) {
            Ok(parsed) => {
                let mut cfg = self.current_runtime_draft();
                cfg.vars = parsed;
                self.set_runtime_draft(cfg);
                self.vars_editor_error = None;
            }
            Err(e) => {
                self.vars_editor_error = Some(e);
            }
        }
    }

    pub fn active_streamline_dir(&self) -> Option<PathBuf> {
        let v = self.active_version();
        let cfg = self.current_runtime_draft();
        streamline_dir_for(std::path::Path::new(&v.entry.exe), &cfg.vars)
    }

    pub fn current_fg_summary(&self) -> String {
        if let Some(factor) = self.intel_xefg_factor() {
            return format!("Intel XeFG · {factor}×");
        }
        let mult = self.frame_multiplier();
        if matches!(mult, "default" | "off") { return "Desativado".into(); }
        let choice = self.frame_generator_choice();
        let label = match choice {
            "default" => "Automático",
            "fsr" => "AMD FSR",
            "mvfg" => "MVFG",
            "ditto" => "DittoSR",
            "xess" => "Intel XeFG",
            "anr" => "ANR da Apex",
            "uniforme" => NativeFg::Uniforme.label(),
            "streamline" => "DLSS-G via Streamline",
            "dlss" => screens::settings::generator_name(self, choice, "DLSS-G"),
            _ if choice.starts_with("xefg") => "Intel XeFG",
            _ => choice,
        };
        format!("{} ({label})", mult.replace('x', "×"))
    }

    pub fn reload_all(&mut self, keep_version_id: Option<&str>, drop_drafts: bool) -> Res<()> {
        let wanted = keep_version_id
            .unwrap_or(&self.active_version().entry.id)
            .to_owned();
        let old_path = self.paths.settings_path(self.active_version()).ok();
        let snap = self.paths.snapshot()?;
        // Rebase Next drafts against disk; an F10 edit to the same key wins.
        // Independent launcher edits remain pending and unrelated INI lines stay intact.
        if self.active_version().entry.is_sant_vi_next() {
            if let Some(path) = old_path.as_ref()
                && let (Some(Ok(before)), Some(Ok(after))) = (self.snap.settings.get(path), snap.settings.get(path))
                && before.sha256 != after.sha256
            {
                rebase_ini_drafts(&mut self.ini_drafts, before, after);
            }
        }
        let next_path = self.snap.versions.iter().find(|v| v.entry.is_sant_vi_next())
            .and_then(|v| self.paths.settings_path(v).ok());
        for (path, drafts) in &mut self.inactive_ini_drafts {
            if Some(path) != next_path.as_ref() { continue; }
            if let (Some(Ok(before)), Some(Ok(after))) = (self.snap.settings.get(path), snap.settings.get(path))
                && before.sha256 != after.sha256
            {
                rebase_ini_drafts(drafts, before, after);
            }
        }
        self.selected_version = snap
            .versions
            .iter()
            .position(|v| v.entry.id == wanted)
            .unwrap_or(0);
        let mut snap = snap;
        snap.sessions = std::mem::take(&mut self.snap.sessions);
        self.snap = snap;
        let new_path = self.paths.settings_path(self.active_version()).ok();
        self.switch_ini_drafts(old_path, new_path);
        if drop_drafts {
            self.ini_drafts.clear();
            self.runtime_drafts.remove(&wanted);
            self.active_console = self.active_version().entry.console.clone();
            self.vars_editor_text = format_vars(&self.current_runtime_draft().vars);
            self.vars_editor_error = None;
        }
        self.tools.invalidate();
        Ok(())
    }

    fn switch_ini_drafts(&mut self, old: Option<PathBuf>, new: Option<PathBuf>) {
        if old == new {
            return;
        }
        let previous = std::mem::take(&mut self.ini_drafts);
        if let Some(path) = old {
            self.inactive_ini_drafts.insert(path, previous);
        }
        if let Some(path) = new {
            self.ini_drafts = self.inactive_ini_drafts.remove(&path).unwrap_or_default();
        }
    }

    fn settings_for(&self, version: &VersionStatus) -> Res<&crate::core::settings_schema::IniFile> {
        let path = self.paths.settings_path(version)?;
        self.snap.settings.get(&path)
            .ok_or_else(|| format!("Settings ausente do catálogo: {}", path.display()))?
            .as_ref().map_err(Clone::clone)
    }

    pub fn ini_saved_value<'a>(&'a self, key: &str) -> &'a str {
        let version = self.active_version();
        let value = self.settings_for(version).map_or("default", |ini| ini.value_or_default(key));
        if version.entry.is_sant_vi_next() { next::effective(key, value) } else { value }
    }

    pub fn ini_draft_value<'a>(&'a self, key: &str) -> &'a str {
        self.ini_drafts
            .get(key)
            .map(String::as_str)
            .unwrap_or_else(|| self.ini_saved_value(key))
    }

    pub fn set_ini_draft(&mut self, key: &str, value: String) {
        let value = if self.active_version().entry.is_sant_vi_next() {
            let value = next::effective(key, &value);
            if matches!(key, "frame_warp" | "ray_reconstruction") && value == "on" {
                if let Some(reason) = self.next_support(key, value).reason() {
                    self.set_notice(Err(reason.into()));
                    return;
                }
                if key == "ray_reconstruction" && self.ini_draft_value("upscaler") != "dlss" {
                    self.set_notice(Err("Escolha DLSS antes de ativar Ray Reconstruction.".into()));
                    return;
                }
                if key == "frame_warp" {
                    if self.ini_draft_value("reflex") == "off" || self.ini_draft_value("upscaler") != "dlss" {
                        self.set_notice(Err("Escolha DLSS em Upscaling e ative Reflex ou Boost.".into()));
                        return;
                    }
                }
            }
            if key == "reflex" && value == "off" {
                self.set_ini_draft("frame_warp", "off".into());
            }
            if key == "frame_generator" && value == "xess" && matches!(self.frame_multiplier(), "3x" | "4x") {
                self.set_ini_draft("frame_generation", "2x".into());
            }
            if key == "upscaler" && value != "dlss" {
                self.set_ini_draft("frame_warp", "off".into());
                self.set_ini_draft("ray_reconstruction", "off".into());
                if value == "off" { self.set_ini_draft("frame_generation", "off".into()); }
            }
            value.to_owned()
        } else { value };
        if value == self.ini_saved_value(key) {
            self.ini_drafts.remove(key);
        } else {
            self.ini_drafts.insert(key.to_owned(), value);
        }
    }

    pub fn effective_ini_label(&self, key: &str) -> String {
        let Some(def) = find_setting(key) else {
            return "—".into();
        };
        if !self.active_version().entry.is_sant_vi_next() && let Some(env_name) = def.env {
            if let Some(env_val) = self.active_version().effective_env.get(env_name) {
                return choice_label(def, env_val);
            }
        }
        choice_label(def, self.ini_draft_value(key))
    }

    pub fn current_fps_cap(&self) -> String {
        let cfg = self.current_runtime_draft();
        if let Some(v) = cfg.vars.get("LARP_FRAME_RATE") {
            return v.clone();
        }
        let ini_val = self.ini_draft_value("frame_rate");
        if ini_val != "default" {
            return ini_val.to_owned();
        }
        self.active_version()
            .effective_env
            .get("LARP_FRAME_RATE")
            .cloned()
            .unwrap_or_else(|| "60".into())
    }

    pub fn set_fps_cap(&mut self, fps: &str) {
        let mut cfg = self.current_runtime_draft();
        if let Ok(parsed) = parse_vars(&self.vars_editor_text) {
            cfg.vars = parsed;
        }
        cfg.vars.insert("LARP_FRAME_RATE".into(), fps.to_owned());
        cfg.official_fps = false;
        self.vars_editor_text = format_vars(&cfg.vars);
        self.vars_editor_error = None;
        self.set_runtime_draft(cfg);
    }

    pub fn has_runtime_changes(&self) -> bool {
        let saved = self.active_version().entry.runtime_config();
        let draft = self.current_runtime_draft();
        draft != saved || self.vars_editor_text != format_vars(&saved.vars)
    }

    /// True quando há alterações pendentes no settings.ini ou no ambiente/pool que não seriam aplicadas
    /// sem salvar. Console e modo FG nativo são repassados na linha de comando.
    pub fn has_unsaved_launch_blocking_changes(&self) -> bool {
        if !self.ini_drafts.is_empty() {
            return true;
        }
        let saved = self.active_version().entry.runtime_config();
        let mut draft = self.current_runtime_draft();
        draft.console = saved.console.clone();
        draft.fg_nativo = saved.fg_nativo;
        draft != saved || self.vars_editor_text != format_vars(&saved.vars)
    }

    pub fn has_unsaved_changes(&self) -> bool {
        !self.ini_drafts.is_empty() || self.has_runtime_changes()
    }

    /// Lista de variáveis em edição que invalidariam o manifesto quente atual.
    pub fn draft_manifest_invalidation(&self) -> Vec<String> {
        let saved_env = &self.active_version().effective_env;
        let mut draft_cfg = self.current_runtime_draft();
        if let Ok(parsed) = parse_vars(&self.vars_editor_text) {
            draft_cfg.vars = parsed;
        }
        let mut draft_env = draft_cfg.vars.clone();
        if let Some(mode) = draft_cfg.fg_nativo {
            mode.apply(&mut draft_env, &self.active_version().entry.fg_anr_path);
        }
        let cache = if draft_cfg.cache.is_empty() {
            self.paths.instance_dir.join("cache")
        } else {
            PathBuf::from(&draft_cfg.cache)
        };
        draft_env.insert("LARP_CACHE_DIR".into(), cache.to_string_lossy().into_owned());
        manifest_invalidation_causes(
            &self.active_version().entry.sha256,
            &self.active_version().entry.sha256,
            saved_env,
            &draft_env,
            self.active_version().entry.id == NATIVE_FG_ID,
        )
    }

    pub fn save_block_reason(&self) -> Option<String> {
        if self.capture.is_some() {
            Some("A captura funciona em modo seco.".into())
        } else if self.is_busy() {
            Some("Há uma operação em andamento.".into())
        } else if self.system.runtime_running {
            Some("Feche o jogo antes de salvar configurações.".into())
        } else if !self.system.heavy_processes.is_empty() || self.system.heavy_locked {
            Some("A fila ou outro processo pesado está ativo.".into())
        } else {
            None
        }
    }

    pub fn selected_manifest(&self) -> &crate::core::model::WarmManifestInfo {
        let version = self.active_version();
        if self.launch_fg_mode(LaunchMode::Play) == Some(NativeFg::Anr)
            && let Some(manifest) = &version.local_anr_manifest
        {
            return manifest;
        }
        &version.manifest
    }

    pub fn launch_block_reason(&self, mode: LaunchMode) -> Option<String> {
        if self.is_busy() {
            return Some("Há uma operação em andamento.".into());
        }
        if mode == LaunchMode::Restore70 && (!self.active_version().entry.is_sant_vi_next()
            || self.next_save != NextSave::Test70 || self.capture.is_some() || self.system.queue_paused)
        {
            return Some("Selecione o Save 70% da Next e aguarde a liberação da fila.".into());
        }
        if mode == LaunchMode::DryRun {
            if self.active_version().entry.is_sant_vi_next() && self.has_unsaved_launch_blocking_changes() {
                return Some("Salve os ajustes da Next antes do modo seco.".into());
            }
            return None;
        }
        let v = self.active_version();
        if matches!(mode, LaunchMode::Play | LaunchMode::Preload) {
            if self.has_unsaved_launch_blocking_changes() {
                return Some("Salve as alterações em Configurações antes de executar.".into());
            }
            if !v.sha_ok {
                return Some("Executável ausente ou SHA-256 divergente.".into());
            }
            if self.system.game_dir_alert {
                return Some("Vigia da pasta do jogo bloqueou a execução (ALERTA-PASTA-DO-JOGO.txt).".into());
            }
            if !self.system.env_approved {
                return Some("Validação do ambiente pendente (validacao-liberada.json).".into());
            }
            if let Some(p) = &self.selected_manifest().problem {
                return Some(p.clone());
            }
            if matches!(v.entry.id.as_str(), NATIVE_FG_ID | "fg-streamline") && self.active_console != "series-x" {
                return Some("Esta variante exige o console Series X.".into());
            }
            if mode == LaunchMode::Preload && let Some(native) = self.launch_fg_mode(mode) {
                if let Some(reason) = self.generator_support(native.key()).reason() {
                    return Some(reason.into());
                }
            }
            let ini = match self.settings_for(v) {
                Ok(ini) => ini,
                Err(error) => return Some(error),
            };
            if v.effective_env.get("LARP_FG_BACKEND")
                .is_some_and(|backend| matches!(backend.to_ascii_lowercase().as_str(), "streamline" | "sl"))
                && self.active_streamline_dir().is_none()
            {
                return Some("Streamline solicitado, mas faltam DLLs na pasta selecionada pelo runtime.".into());
            }
            let bad_cache = ini
                .values
                .get("pipeline_cache_dir")
                .is_some_and(|x| !x.eq_ignore_ascii_case("default"))
                || v.effective_env.contains_key("LARP_PIPELINE_CACHE_DIR");
            let bad_hold = ini
                .values
                .get("keep_graphics_pipelines")
                .is_some_and(|x| x == "on")
                || v.effective_env
                    .get("LARP_KEEP_GRAPHICS_PIPELINES")
                    .is_some_and(|x| x.trim() == "1");
            if v.entry.forks.is_none() && (bad_cache || bad_hold) {
                return Some("Pasta externa de pipelines ou retenção integral incompatível com o procedimento.".into());
            }
        }
        if mode == LaunchMode::Play {
            if v.entry.play == Some(false) {
                return Some(format!(
                    "Partida bloqueada para esta versão: {}",
                    if v.entry.estado_nota.is_empty() {
                        "marcada como retida no catálogo."
                    } else {
                        &v.entry.estado_nota
                    }
                ));
            }
            if v.entry.supports_preload() && v.entry.forks.is_none()
                && self.intel_xefg_factor().is_none() && !self.intel_xess_enabled()
                && !self.selected_manifest().warm {
                return Some("Manifesto quente ausente ou invalidado — use Aquecer (preload) antes de jogar.".into());
            }
        }
        if mode == LaunchMode::Preload {
            if self.system.disk_free_gb.is_some_and(|free| free < 3.0) {
                return Some("Pouco espaço para aquecer. Libere ao menos 3 GiB na unidade do cache.".into());
            }
            if !v.entry.supports_preload() {
                return Some(if v.entry.is_sant_vi_next() {
                    "O pacote Sant-VI Next aquece os shaders ao abrir, quando necessário.".into()
                } else {
                    "Este fork não oferece preload.".into()
                });
            }
            let warm = if v.entry.forks.is_some() { v.manifest.warm } else { self.selected_manifest().warm };
            let optional_anr_manifest = v.entry.forks.as_ref().is_some_and(|fork| !fork.preload_offline)
                && self.launch_fg_mode(mode) == Some(NativeFg::Anr);
            if warm && !optional_anr_manifest {
                return Some("Esta identidade já possui manifesto quente no armazém.".into());
            }
            if self.system.queue_paused {
                return Some("Fila pausada (pausa-fila.txt) — libere antes de aquecer.".into());
            }
        }
        if v.entry.forks.is_some() && self.system.queue_paused {
            return Some("Fila pausada (pausa-fila.txt).".into());
        }
        if self.system.runtime_running {
            return Some("O jogo/runtime já está aberto.".into());
        }
        if mode != LaunchMode::Play
            && (!self.system.heavy_processes.is_empty() || self.system.heavy_locked)
        {
            return Some("Fila ou processo pesado em andamento.".into());
        }
        if mode == LaunchMode::Play
            && !self.system.heavy_processes.is_empty()
            && !self.system.heavy_locked
        {
            return Some(format!(
                "Processos pesados ativos: {}.",
                self.system.heavy_processes.join(", ")
            ));
        }
        None
    }

    pub fn commit_unsaved(&mut self, save_ini: bool, save_runtime: bool) {
        if let Some(reason) = self.save_block_reason() {
            self.set_notice(Err(reason));
            return;
        }
        let changed_resolution = save_ini && self.ini_drafts.contains_key("resolution");
        let res = (|| {
            let id = self.active_version().entry.id.clone();
            let was_warm = self.active_version().manifest.warm;
            let ini_arg = if save_ini && !self.ini_drafts.is_empty() {
                Some((&self.ini_drafts, self.settings_for(self.active_version())?.sha256.as_str()))
            } else {
                None
            };
            let mut rt_cfg = self.current_runtime_draft();
            if save_runtime {
                rt_cfg.vars = parse_vars(&self.vars_editor_text)?;
            }
            let rt_arg = save_runtime.then_some(&rt_cfg);
            let mut profile = self.portable.values.clone();
            if save_ini && !self.active_version().entry.is_sant_vi_next() {
                for (key, value) in &self.ini_drafts {
                    if crate::core::capabilities::PROFILE_FIELDS.contains(&key.as_str()) {
                        profile.insert(key.clone(), value.clone());
                    }
                }
            }
            let profile_edit = (profile != self.portable.values).then_some((&self.portable.values, &profile));
            let backup = self.paths.save_changes(
                self.active_version(), ini_arg, rt_arg, profile_edit, &self.snap.catalog_sha,
            )?;
            self.portable.values = profile;
            self.reload_all(Some(&id), false)?;
            if save_ini {
                self.ini_drafts.clear();
            }
            if save_runtime {
                self.runtime_drafts.remove(&id);
                self.vars_editor_text = format_vars(&self.current_runtime_draft().vars);
            }
            if changed_resolution {
                self.resolution_restart_advisory = true;
                self.modal_resolution_prompt = true;
            }
            let warm_note = if was_warm && !self.active_version().manifest.warm {
                " ATENÇÃO: a identidade do manifesto quente mudou — use Aquecer (preload) antes de jogar."
            } else {
                ""
            };
            Ok(format!(
                "Alterações gravadas com backup em {}.{}",
                backup.file_name().unwrap_or_default().to_string_lossy(),
                warm_note
            ))
        })();
        self.set_notice(res);
    }

    pub fn request_play(&mut self) {
        let version = self.active_version();
        let local_anr = self.launch_fg_mode(LaunchMode::Play) == Some(NativeFg::Anr);
        if version.entry.forks.is_some() && version.entry.supports_preload() && !version.manifest.warm
            && !local_anr && self.intel_xefg_factor().is_none() && !self.intel_xess_enabled() {
            if let Some(reason) = self.launch_block_reason(LaunchMode::Play) {
                self.set_notice(Err(reason));
            } else {
                self.modal_warm_prompt = true;
            }
        } else {
            self.start_job(LaunchMode::Play);
        }
    }

    pub fn fork_boot_resolution(&self, value: &str) -> Option<String> {
        let fork = self.active_version().entry.forks.as_ref()?;
        let resolution = fork.boot_resolution(value)?;
        Some(format!("{} · {}_RESOLUTION no boot", resolution.replace('x', "×"), fork.prefixo))
    }

    pub fn start_job(&mut self, mode: LaunchMode) {
        if mode == LaunchMode::Play {
            if let Some(reason) = self.launch_block_reason(mode) {
                self.set_notice(Err(reason));
            } else if self.capture.is_none() {
                self.portable.dialog = Some(portable::ProfileDialog::Play);
            }
            return;
        }
        self.run_job(mode);
    }

    fn run_job(&mut self, mode: LaunchMode) {
        if let Some(reason) = self.launch_block_reason(mode) {
            self.set_notice(Err(reason));
            return;
        }
        self.tools.check_launch(self.paths.clone(), mode);
    }

    fn dispatch_job(&mut self, mode: LaunchMode) {
        if let Some(reason) = self.launch_block_reason(mode) {
            self.set_notice(Err(reason));
            return;
        }
        let anr_dry_run = mode == LaunchMode::DryRun
            && self.frame_generator_choice() == "anr" && !matches!(self.frame_multiplier(), "off" | "default")
            && crate::core::launcher::has_separate_anr_recipe(&self.active_version().entry.id);
        let xess = matches!(mode, LaunchMode::Play | LaunchMode::DryRun) && self.intel_xess_enabled();
        let xefg_dry_run = mode == LaunchMode::DryRun && self.frame_generator_choice().starts_with("xefg");
        if mode == LaunchMode::Play || anr_dry_run || xefg_dry_run || xess
            || (mode == LaunchMode::DryRun && self.active_version().entry.is_sant_vi_next()) {
            let check = self.profile_plan().and_then(|plan| self.fg_launch_issue(&plan).map_or(Ok(()), Err));
            if let Err(reason) = check {
                self.set_notice(Err(reason));
                return;
            }
        }
        if self.capture.is_some() && mode != LaunchMode::DryRun {
            return;
        }
        let mut v = self.active_version().clone();
        let console = self.active_console.clone();
        let (tx, rx) = mpsc::channel();
        let xefg = if matches!(mode, LaunchMode::Play | LaunchMode::DryRun) { self.intel_xefg_factor() } else { None };
        v.entry.fg_nativo = if xess || xefg.is_some() { None } else { self.launch_fg_mode(mode) };
        let next_save = v.entry.is_sant_vi_next().then_some(self.next_save);
        let save_choice = if let Some(profile) = next_save {
            Some(SaveChoice::Next(profile, self.next_mods))
        } else if self.private_save && matches!(mode, LaunchMode::Play | LaunchMode::DryRun) {
            Some(if self.private_save_70 { SaveChoice::Fork70 } else { SaveChoice::ForkCurrent })
        } else {
            None
        };
        match self.paths.launch_job(&v, &console, mode, xefg, xess, save_choice, tx) {
            Ok(mut cmd_preview) => {
                if mode == LaunchMode::DryRun && let Ok(plan) = self.profile_plan() {
                    let current = self.ini_saved_value("frame_generator");
                    let factor = self.ini_saved_value("frame_generation");
                    cmd_preview.push_str(&format!("\nINI atual · {current} · {factor}\nPreferência · {}", self.current_fg_summary()));
                    if let Some(reason) = self.fg_launch_issue(&plan) {
                        cmd_preview.push_str(&format!("\n{reason}"));
                    }
                }
                if mode == LaunchMode::Play { self.record_session_profile(); }
                self.pending_play = (mode == LaunchMode::Play).then(|| self.play_snapshot());
                let mut job = ActiveJob::new(
                    mode,
                    v.entry.forks.is_some(),
                    v.entry.nome.clone(),
                    console,
                    cmd_preview,
                    rx,
                );
                job.next_save = next_save;
                if next_save.is_some() && matches!(mode, LaunchMode::Play | LaunchMode::DryRun) {
                    job.next_mods = Some(self.next_mods);
                    job.steps.retain(|step| matches!(step.tag, "exe" | "abrir" | "jogar"));
                }
                self.job = Some(job);
                self.notice = None;
                self.go_screen(Screen::Progress);
            }
            Err(e) => self.set_notice(Err(e)),
        }
    }

    pub fn display_resolution(&self) -> String {
        let draft = self.ini_draft_value("resolution");
        let resolution = self.active_version().entry.forks.as_ref()
            .and_then(|fork| fork.boot_resolution(draft)).unwrap_or(draft);
        match resolution {
            "default" => "Resolução automática".into(),
            "1920x1080" => "1080p".into(),
            "2560x1440" => "1440p".into(),
            "3840x2160" => "4K".into(),
            value => value.replace('x', "×"),
        }
    }

    pub fn image_summary(&self) -> String {
        let upscaler = match self.ini_draft_value("upscaler") {
            "default" => return "Ampliação automática".into(),
            "dlss" => "DLSS",
            "fsr" => "FSR",
            "dittosr" => "DittoSR",
            "xess" => "XeSS",
            _ => return "Imagem nativa".into(),
        };
        let mode = find_setting("upscaler_mode")
            .map(|def| choice_label(def, self.ini_draft_value("upscaler_mode")))
            .unwrap_or_default();
        format!("{upscaler} {}", mode.split(" (").next().unwrap_or(&mode))
    }

    fn play_snapshot(&self) -> LastPlay {
        let entry = &self.active_version().entry;
        LastPlay {
            version_name: entry.nome.clone(),
            exe_sha: entry.sha256.clone(),
            console: self.active_console.clone(),
            ini_sha: self.settings_for(self.active_version()).map(|ini| ini.sha256.clone()).unwrap_or_default(),
            summary: Values::from([
                ("Resolução".into(), self.display_resolution()),
                ("Imagem".into(), self.image_summary()),
                ("Geração de quadros".into(), self.current_fg_summary()),
            ]),
        }
    }

    pub fn changes_since_play(&self) -> String {
        let current = self.play_snapshot();
        let Some(last) = &self.last_play else {
            let previous = self.snap.sessions.iter().find_map(|s| {
                let version = self.snap.versions.iter().find(|v| {
                    s.folder_name.starts_with(&format!("{}-", v.entry.id))
                        || s.source_group == format!("Lançador ({})", v.entry.id)
                })?;
                let boot = s.boots.iter().rev().find(|b| !b.is_preload && b.stable.weighted_fps.is_some())?;
                Some((version, boot))
            });
            return match previous {
                Some((version, boot)) => {
                    let resolution = if boot.output_resolution.is_empty() {
                        String::new()
                    } else { format!(" · {}", boot.output_resolution.replace('x', "×")) };
                    let changed = if version.entry.sha256 != current.exe_sha { "Versão alterada. " } else { "" };
                    format!("{changed}Última sessão nos logs: {}{resolution}. O INI completo será comparável após uma partida concluída pelo lançador.",
                        version.entry.nome)
                }
                None => "A comparação será registrada após a primeira partida concluída pelo lançador.".into(),
            };
        };
        let mut changes = Vec::new();
        if last.version_name != current.version_name || last.exe_sha != current.exe_sha {
            changes.push(format!("Versão: {} > {}", last.version_name, current.version_name));
        }
        if last.console != current.console {
            changes.push(format!("Perfil: {} > {}", console_label(&last.console), console_label(&current.console)));
        }
        for (label, value) in &current.summary {
            if let Some(old) = last.summary.get(label).filter(|old| *old != value) {
                changes.push(format!("{label}: {old} > {value}"));
            }
        }
        if !last.ini_sha.is_empty() && last.ini_sha != current.ini_sha {
            changes.push("Arquivo de configurações alterado".into());
        } else if self.has_unsaved_launch_blocking_changes() {
            changes.push("Alterações a salvar".into());
        }
        if changes.is_empty() { "Mesma versão e configuração".into() } else { changes.join(" · ") }
    }

    pub fn prompt_style(&self) -> PromptStyle {
        self.input.prompt_style()
    }

    fn drive_capture_automation(&mut self, ctx: &Context) {
        let is_busy = self.is_busy();
        let Some(cap) = &mut self.capture else {
            return;
        };
        if cap.done {
            return;
        }
        let events = ctx.input(|i| i.events.clone());
        for ev in events {
            if let egui::Event::Screenshot { user_data, image, .. } = ev {
                if let Some(name) = user_data
                    .data
                    .as_ref()
                    .and_then(|v| v.downcast_ref::<String>())
                {
                    let path = cap.output_dir.join(name);
                    let bytes: Vec<u8> = image.pixels.iter().flat_map(|c| c.to_array()).collect();
                    if let Err(err) = image::save_buffer(
                        &path,
                        &bytes,
                        image.width() as u32,
                        image.height() as u32,
                        image::ColorType::Rgba8,
                    ) {
                        let _ = std::fs::write(cap.output_dir.join("erro.txt"), err.to_string());
                        cap.done = true;
                        self.allow_close = true;
                        ctx.send_viewport_cmd(ViewportCommand::Close);
                        return;
                    }
                    cap.waiting_png = false;
                    cap.step += 1;
                    cap.since = Instant::now();
                }
            }
        }

        if cap.since.elapsed() > Duration::from_secs(40) && (!is_busy || cap.waiting_png) {
            let _ = std::fs::write(cap.output_dir.join("erro.txt"), "Tempo limite da captura.");
            cap.done = true;
            self.allow_close = true;
            ctx.send_viewport_cmd(ViewportCommand::Close);
            return;
        }

        // Capturar todas as telas principais + aba Controle DS4!
        let plan: &[(Screen, usize, &str)] = if cap.settings_only {
            &screens::settings::CAPTURE_PLAN
        } else { &[
            (Screen::Pause, 0, "01_pause.png"),
            (Screen::Settings, screens::settings::DISPLAY, "02_config_essenciais.png"),
            (Screen::Settings, screens::settings::CONTROLS, "03_config_controle_ds4.png"),
            (Screen::Versions, 0, "04_versoes.png"),
            (Screen::Profiles, 0, "05_perfis.png"),
            (Screen::Sessions, 0, "06_sessoes.png"),
            (Screen::CacheSaves, 0, "07_cache_saves.png"),
            (Screen::Progress, 0, "08_progresso_seco.png"),
            (Screen::Settings, screens::settings::FRAMES, "09_config_geracao_quadros.png"),
            (Screen::Diagnostics, 0, "10_diagnostico.png"),
            (Screen::Guide, 0, "11_guia.png"),
            (Screen::Guide, help::topic_row("Aquecer cache"), "12_ajuda_aquecer.png"),
            (Screen::Settings, screens::settings::UPSCALING, "13_upscaler_disponibilidade.png"),
            (Screen::Storage, 0, "14_armazenamento.png"),
            (Screen::Progress, 1, "15_vodka_stderr_simulado.png"),
            (Screen::Storage, 1, "16_compatibilidade_fork.png"),
            (Screen::Pause, 0, "17_inicio_atualizacao.png"),
            (Screen::Versions, 1, "18_vodka_atualizacao.png"),
            (Screen::Versions, 2, "19_clancy_bloqueado.png"),
            (Screen::Versions, 3, "20_outras_versoes_vodka.png"),
            (Screen::Versions, 4, "21_larpcity_oficial.png"),
            (Screen::Guide, help::topic_row("Resumo da versão"), "22_f1_resumo_larpcity.png"),
            (Screen::Settings, screens::settings::DISPLAY, "23_perfil_do_joao.png"),
            (Screen::Guide, help::topic_row("Intel XeSS"), "24_f1_intel_xess.png"),
            (Screen::Settings, screens::settings::FRAMES, "25_clancy_intel_xess_fg.png"),
        ] };

        let idx = cap.step;
        if idx >= plan.len() {
            cap.done = true;
            self.allow_close = true;
            ctx.send_viewport_cmd(ViewportCommand::Close);
            return;
        }

        let (target_screen, target_tab, filename) = plan[idx];
        let waiting = cap.waiting_png;
        let since = cap.since;

        let release_capture = match (target_screen, target_tab) {
            (Screen::Versions, 3) => Some(("fork-vodka-v0-4-7", "v0.4.8")),
            (Screen::Versions, 4) => Some((management::OFFICIAL_ID, "v1.3.0")),
            _ => None,
        };
        let captured_update = if target_screen == Screen::Versions {
            match target_tab {
                1 => self.management.first_available(),
                2 => self.management.first_blocked(),
                _ => None,
            }.map(|update| update.id.clone()).or_else(|| release_capture.map(|(id, _)| id.to_owned()))
        } else { None };
        let version_row = captured_update.as_deref().and_then(|id| {
            if id == management::OFFICIAL_ID { Some(self.snap.versions.len()) }
            else { screens::versions::catalog_position(self, id) }
        });

        if self.screen != target_screen
            || version_row.is_some_and(|row| self.versions_row != row)
            || (target_screen == Screen::Settings && self.settings_tab != target_tab)
            || (target_screen == Screen::Guide && self.guide_row != target_tab)
        {
            if target_screen == Screen::Progress && target_tab == 1 {
                self.job = Some(simulated_fork_job());
                self.go_screen(Screen::Progress);
            } else if target_screen == Screen::Progress {
                if let Some(index) = self.snap.versions.iter().position(|v| v.entry.id == NATIVE_FG_ID) {
                    self.select_version(index);
                    let mut cfg = self.current_runtime_draft();
                    cfg.fg_nativo = Some(NativeFg::Anr);
                    self.set_runtime_draft(cfg);
                }
                self.start_job(LaunchMode::DryRun);
                if self.job.is_none() {
                    self.go_screen(Screen::Progress);
                }
            } else {
                self.management.clear_confirmation();
                self.portable.dialog = None;
                self.go_screen(target_screen);
                if filename == "23_perfil_do_joao.png" { self.show_profile(); }
                if filename == "25_clancy_intel_xess_fg.png"
                    && let Some(index) = self.snap.versions.iter().position(|version| version.entry.id == "fork-clancy-v1-6-2")
                {
                    self.select_version(index);
                }
                if let Some(id) = captured_update {
                    if id == management::OFFICIAL_ID {
                        self.versions_tab = 0;
                        self.versions_row = self.snap.versions.len();
                    } else {
                        screens::versions::open_entry(self, &id);
                    }
                }
                if target_screen == Screen::Storage && target_tab == 1 {
                    self.job = None;
                    self.management.capture_update_check(&self.paths.launcher_root);
                }
                if target_screen == Screen::Guide {
                    self.guide_from = Screen::Diagnostics;
                    self.guide_row = target_tab;
                    self.guide_scroll = true;
                }
                if target_screen == Screen::Settings {
                    self.settings_tab = target_tab;
                    self.settings_row = 0;
                    self.motion.on_tab_change();
                }
            }
            return;
        }

        if let Some((id, tag)) = release_capture {
            let repo = if id == management::OFFICIAL_ID { management::OFFICIAL_REPO } else { "skuza-oss/vodka" };
            let tags = self.management.tags(repo);
            if let Some(row) = tags.iter().position(|item| item.tag == tag) {
                self.management.show_releases(id);
                self.management.release_row = row;
                if !self.management.release_detail.as_ref().is_some_and(|detail| detail.nova == tag) {
                    self.management.load_detail(&self.paths.launcher_root, id, tag);
                    ctx.request_repaint_after(Duration::from_millis(80));
                    return;
                }
            } else {
                if !self.management.capture_update_ready() {
                    self.management.ensure_update_check(&self.paths.launcher_root);
                }
                ctx.request_repaint_after(Duration::from_millis(80));
                return;
            }
        }
        let ready = (target_screen != Screen::Storage || (!self.management.rows.is_empty()
            && (target_tab != 1 || self.management.capture_update_ready())))
            && (target_screen != Screen::Progress || target_tab == 1
                || self.job.as_ref().is_some_and(|j| j.done.is_some()));
        if !waiting && ready && since.elapsed() > Duration::from_millis(550) {
            if let Some(c) = self.capture.as_mut() {
                c.waiting_png = true;
            }
            ctx.send_viewport_cmd(ViewportCommand::Screenshot(UserData::new(
                filename.to_owned(),
            )));
        }
        ctx.request_repaint_after(Duration::from_millis(80));
    }
}

fn simulated_fork_job() -> ActiveJob {
    use crate::core::output::decode_line;

    let (tx, rx) = mpsc::channel();
    for (line, stderr) in [
        ("[etapa:exe|ok] SHA-256 do executável do fork conferido.", false),
        ("[etapa:abrir|ok] Runtime do fork iniciado.", false),
        ("[etapa:jogar|ativo] Partida em andamento.", false),
        ("\x1b[2m2026-12-09T14:25:59Z\x1b[0m \x1b[32mINFO\x1b[0m larp_gpu::host: 60.8 fps, 16.4 ms/frame", true),
        ("\x1b[33mWARN\x1b[0m larp_gpu::host: aviso simulado", true),
    ] {
        let (text, level) = decode_line(line.as_bytes(), stderr);
        let _ = tx.send(JobEvent::Line(text, level));
    }
    let mut job = ActiveJob::new(
        LaunchMode::Play,
        true,
        "Fork · Vodka v0.4.7 (simulação)".into(),
        "series-x".into(),
        "Captura com saída simulada do runtime".into(),
        rx,
    );
    job.poll();
    job
}


#[cfg(test)]
mod job_tests {
    use super::*;

    #[test]
    fn next_reloads_f10_edits_without_losing_independent_drafts() {
        use std::fs;
        let root = crate::core::test_dir().join(format!("sant-next-reload-{}", std::process::id()));
        fs::create_dir_all(&root).unwrap();
        let path = root.join("settings.ini");
        fs::write(&path, "[picture]\nupscaler = dlss\nperformance_hud = off\nforeign = keep\n").unwrap();
        let before = crate::core::settings_schema::IniFile::load(&path).unwrap();
        let mut drafts = Values::from([("upscaler".into(), "off".into()), ("performance_hud".into(), "compact".into())]);
        fs::write(&path, "[picture]\nupscaler = xess\nperformance_hud = off\nforeign = f10\n").unwrap();
        let after = crate::core::settings_schema::IniFile::load(&path).unwrap();
        rebase_ini_drafts(&mut drafts, &before, &after);
        assert!(!drafts.contains_key("upscaler"));
        assert_eq!(drafts.get("performance_hud").unwrap(), "compact");
        fs::write(&path, after.apply_changes(&drafts).unwrap()).unwrap();
        let saved = fs::read_to_string(&path).unwrap();
        assert!(saved.contains("upscaler = xess") && saved.contains("performance_hud = compact") && saved.contains("foreign = f10"));
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn vodka_stderr_updates_status_without_reported_error() {
        let job = simulated_fork_job();
        assert_eq!(job.fps_status.as_deref(), Some("60,8 FPS"));
        assert!(job.error.is_none());
        assert_eq!(job.warning_count, 1);
        assert!(job.steps.iter().any(|s| s.tag == "exe" && s.detail.contains("executável")));
        for tag in ["backup", "manifesto", "restaurar"] {
            assert!(job.steps.iter().any(|s| s.tag == tag && s.state == "na" && !s.detail.is_empty()));
        }
        assert!(job.output.iter().all(|line| !line.contains('\x1b')));
    }

    #[test]
    fn script_failures_show_underlying_message_or_exit_code() {
        for (line, expected) in [
            (None, "O procedimento encerrou com código 17."),
            (Some("Erro: exceção"), "Erro: exceção"),
        ] {
            let (tx, rx) = mpsc::channel();
            let mut job = ActiveJob::new(
                LaunchMode::Play, true, "Vodka".into(), "series-x".into(), String::new(), rx,
            );
            if let Some(line) = line {
                tx.send(JobEvent::Line(line.into(), LogLevel::Error)).unwrap();
            }
            tx.send(JobEvent::Done(Ok(17))).unwrap();
            assert!(job.poll());
            assert_eq!(job.error.as_deref(), Some(expected));
            assert!(job.steps.iter().filter(|s| s.state == "na").count() == 3);
        }
    }
}

fn rebase_ini_drafts(drafts: &mut Values, before: &crate::core::settings_schema::IniFile, after: &crate::core::settings_schema::IniFile) {
    drafts.retain(|key, _| before.value_or_default(key) == after.value_or_default(key));
}

impl eframe::App for LauncherApp {
    fn update(&mut self, ctx: &Context, _frame: &mut eframe::Frame) {
        let anim_time = if self.motion.reduced { 0.0 } else { 0.14 };
        if (ctx.style().animation_time - anim_time).abs() > 0.001 {
            ctx.style_mut(|s| s.animation_time = anim_time);
        }

        // Impedir fechamento durante operação ativa para garantir restauração do manifesto
        if ctx.input(|i| i.viewport().close_requested()) && self.is_busy() && !self.allow_close {
            ctx.send_viewport_cmd(ViewportCommand::CancelClose);
            self.set_notice(Err(
                "Aguarde o término do procedimento e a restauração do manifesto mestre.".into(),
            ));
        }

        self.poll_tools();

        if self.capture.is_none() {
            self.management.ensure_update_check(&self.paths.launcher_root);
        }
        if let Some(result) = self.management.poll() {
            let refreshed = self.reload_all(result.id.as_deref(), false);
            self.set_notice(refreshed.map(|_| result.mensagem));
        }

        if std::mem::take(&mut self.management.matrix_updated) {
            self.snap.capabilities = crate::core::capabilities::Matrix::load(&self.paths.launcher_root);
        }

        // Poll do job em andamento
        let finished = self.job.as_mut().is_some_and(ActiveJob::poll);
        if finished && self.capture.is_none() {
            self.management.invalidate();
            if let Some(last) = self.pending_play.take()
                && self.job.as_ref().is_some_and(|job| job.done == Some(0))
            {
                if let Err(e) = self.paths.save_last_play(&last) {
                    self.set_notice(Err(e));
                }
                self.last_play = Some(last);
            }
            match self.reload_all(None, false) {
                Ok(()) => self.check_session_profile(),
                Err(error) => { self.portable.session_start = None; self.set_notice(Err(error)); }
            }
        }

        // Automação de capturas de janela (--capturas)
        self.drive_capture_automation(ctx);

        // Coletar ações unificadas (DualShock 4 + XInput + Teclado)
        let text_editing = ctx.wants_keyboard_input();
        let mut actions = self.input.poll(ctx, text_editing);
        let stop_actions = if self.tools.confirm.is_some() {
            std::mem::take(&mut actions)
        } else { Vec::new() };
        let topic = help::take_focus(ctx);
        let open_help = help::take_open(ctx) || actions.contains(&NavAction::Options);
        if self.capture.is_none() && !self.modal_resolution_prompt && self.tools.confirm.is_none() && open_help {
            if self.screen == Screen::Guide {
                self.go_screen(self.guide_from);
            } else {
                let fallback = match self.screen {
                    Screen::Pause => "Jogar",
                    Screen::Settings => "Configurações",
                    Screen::Versions => "Versões",
                    Screen::Profiles => "Perfis",
                    Screen::Sessions => "Sessões e logs",
                    Screen::CacheSaves => "Saves e Cache",
                    Screen::Diagnostics => "Avançado / Diagnóstico",
                    Screen::Storage if self.management.cache_comparison_reason().is_some() => "Compatibilidade do cache",
                    Screen::Storage if !self.management.diagnostic_notes().is_empty() => "Consultar atualizações",
                    Screen::Storage => "Armazenamento",
                    Screen::Progress if self.job.as_ref().is_some_and(|job| job.fork) => "Etapas dos forks",
                    Screen::Progress => "Progresso",
                    Screen::Guide => "Ajuda",
                };
                let topic = if self.modal_warm_prompt {
                    self.modal_warm_prompt = false;
                    topic.unwrap_or("Aquecer cache")
                } else {
                    topic.unwrap_or(fallback)
                };
                help::open_at(self, topic);
            }
            actions.clear();
        }

        // Modal de aviso pós-troca de resolução (DirectStorage cache)
        let mut actions_for_screen = actions;
        if self.modal_resolution_prompt {
            let mut close_modal = false;
            let mut launch_now = false;
            for act in &actions_for_screen {
                match act {
                    NavAction::Back => close_modal = true,
                    NavAction::Confirm => {
                        launch_now = true;
                        close_modal = true;
                    }
                    _ => {}
                }
            }
            if close_modal {
                self.modal_resolution_prompt = false;
                if launch_now && self.launch_block_reason(LaunchMode::Play).is_none() {
                    self.request_play();
                }
            }
            actions_for_screen.clear();
        }

        if self.modal_warm_prompt {
            if actions_for_screen.contains(&NavAction::Back) {
                self.modal_warm_prompt = false;
            } else if actions_for_screen.contains(&NavAction::Confirm)
                && self.launch_block_reason(LaunchMode::Preload).is_none()
            {
                self.modal_warm_prompt = false;
                self.start_job(LaunchMode::Preload);
            } else if actions_for_screen.contains(&NavAction::SquareAction) {
                self.modal_warm_prompt = false;
                self.start_job(LaunchMode::Play);
            }
            actions_for_screen.clear();
        }

        let profile_actions = if self.screen != Screen::Guide && self.portable.dialog.is_some() {
            std::mem::take(&mut actions_for_screen)
        } else { Vec::new() };
        let management_actions = if self.screen != Screen::Guide && self.management.has_confirmation() {
            std::mem::take(&mut actions_for_screen)
        } else {
            Vec::new()
        };

        // Renderizar fundo 1:1 da tela ativa
        let screen_rect = ctx.screen_rect();
        let daytime = self.screen == Screen::Settings && self.settings_tab != screens::settings::TECHNICAL;
        paint_screen_backdrop(ctx, daytime);
        if self.screen == Screen::Pause {
            let rail_w = (screen_rect.width() * 0.285).clamp(285.0, 385.0);
            paint_pause_rail(ctx, rail_w);
        }

        egui::CentralPanel::default()
            .frame(egui::Frame::NONE)
            .show(ctx, |ui| {
                match self.screen {
                Screen::Pause => screens::pause_home::render(self, ui, &actions_for_screen),
                Screen::Settings => screens::settings::render(self, ui, &actions_for_screen),
                Screen::Versions => screens::versions::render(self, ui, &actions_for_screen),
                Screen::Profiles => screens::profiles::render(self, ui, &actions_for_screen),
                Screen::Sessions => screens::sessions::render(self, ui, &actions_for_screen),
                Screen::CacheSaves => screens::cache_saves::render(self, ui, &actions_for_screen),
                Screen::Progress => screens::progress::render(self, ui, &actions_for_screen),
                Screen::Storage => management::render(self, ui, &actions_for_screen),
                Screen::Guide | Screen::Diagnostics => help::render(self, ui, &actions_for_screen),
                }
                if self.screen != Screen::Guide && !self.modal_resolution_prompt {
                    help::shortcut(ui, screen_rect);
                }
            });

        // Overlay modal após alteração de resolução
        if self.modal_resolution_prompt {
            render_resolution_modal(self, ctx);
        }

        if self.modal_warm_prompt {
            render_warm_modal(self, ctx);
        }

        if self.screen != Screen::Guide {
            management::render_confirmation(self, ctx, &management_actions);
            portable::render(self, ctx, &profile_actions);
        }

        self.stop_modal(ctx, &stop_actions);

        // Taxa de repaint leve (rápida com controle conectado ou job ativo)
        let pad_connected = self.input.pad_snapshot().connected;
        ctx.request_repaint_after(if self.is_busy() || pad_connected {
            Duration::from_millis(33)
        } else {
            Duration::from_millis(250)
        });
    }
}

fn render_warm_modal(app: &mut LauncherApp, ctx: &Context) {
    let offline = app.active_version().entry.forks.as_ref().is_some_and(|fork| fork.preload_offline);
    let can_warm = app.launch_block_reason(LaunchMode::Preload).is_none();
    let can_play = app.launch_block_reason(LaunchMode::Play).is_none();
    egui::Modal::new(egui::Id::new("first_launch_cache")).show(ctx, |ui| {
        ui.set_max_width(460.0);
        gta_description_header(ui, "Aquecer antes da primeira partida?", None);
        ui.label(if offline {
            "Sem aquecer, a primeira entrada pode levar cerca de 30 min enquanto o fork prepara shaders e pipelines. O tempo varia."
        } else {
            "A primeira entrada pode demorar enquanto o fork prepara shaders e pipelines. O tempo varia."
        });
        ui.add_space(8.0);
        ui.horizontal(|ui| {
            let warm = ui.add_enabled(can_warm, egui::Button::new("Aquecer"));
            if warm.clicked() {
                app.modal_warm_prompt = false;
                app.start_job(LaunchMode::Preload);
            }
            help::tooltip(warm, "Aquecer cache");
            let play = ui.add_enabled(can_play, egui::Button::new("Jogar mesmo assim"));
            if play.clicked() {
                app.modal_warm_prompt = false;
                app.start_job(LaunchMode::Play);
            }
            help::tooltip(play, "Jogar mesmo assim");
            let cancel = ui.button("Voltar");
            if cancel.clicked() {
                app.modal_warm_prompt = false;
            }
            help::tooltip(cancel, "Voltar");
        });
        ui.colored_label(TEXT_MUTED, "Confirmar aquece · ação secundária joga agora · Voltar cancela.");
    });
}

fn render_resolution_modal(app: &mut LauncherApp, ctx: &Context) {
    let screen = ctx.screen_rect();
    let painter = ctx.layer_painter(egui::LayerId::new(egui::Order::Foreground, egui::Id::new("res_modal_bg")));
    painter.rect_filled(screen, 0.0, Color32::from_rgba_unmultiplied(16, 10, 22, 195));

    egui::Area::new(egui::Id::new("res_modal_card"))
        .order(egui::Order::Foreground)
        .anchor(egui::Align2::CENTER_CENTER, egui::vec2(0.0, 0.0))
        .show(ctx, |ui| {
            let w = 540.0_f32.min(screen.width() - 48.0);
            egui::Frame::NONE
                .fill(Color32::from_rgb(0x39, 0x20, 0x45))
                .stroke(egui::Stroke::new(1.5_f32, VICE_PINK))
                .inner_margin(egui::Margin::same(24))
                .show(ui, |ui| {
                    ui.set_width(w);
                    ui.label(
                        egui::RichText::new("RESOLUÇÃO ALTERADA — RECOMENDAÇÃO DE REINÍCIO")
                            .font(font_cond_bold(22.0))
                            .color(TEXT_PRIMARY),
                    );
                    ui.add_space(10.0);
                    ui.label(
                        egui::RichText::new(
                            "A nova resolução foi gravada em settings.ini com backup.\n\n\
                             Se o jogo estiver aberto ou se você trocar a resolução futuramente, prefira FECHAR o jogo e REABRIR PELO LANÇADOR em vez de usar o reinício interno do menu F10.\n\n\
                             Motivo técnico: em 3 boots reais registrados, o reinício interno causou falha no store do DirectStorage (erro 32)."
                        )
                        .font(font_body(14.5))
                        .color(TEXT_PRIMARY),
                    );
                    ui.add_space(16.0);
                    let can_launch = app.launch_block_reason(LaunchMode::Play).is_none();
                    ui.horizontal(|ui| {
                        let launch = ui
                            .add_enabled(
                                can_launch,
                                egui::Button::new(
                                    egui::RichText::new("ABRIR PELO LANÇADOR AGORA")
                                        .font(font_cond_bold(15.0))
                                        .color(if can_launch { TEXT_DARK } else { TEXT_MUTED }),
                                )
                                .fill(if can_launch { TAB_ACTIVE_BG } else { TAB_INACTIVE_BG })
                                .corner_radius(0.5),
                            );
                        if launch.clicked() {
                            app.modal_resolution_prompt = false;
                            app.request_play();
                        }
                        help::tooltip(launch, "Jogar");
                        ui.add_space(10.0);
                        let dismiss = ui
                            .add(
                                egui::Button::new(
                                    egui::RichText::new("ENTENDI · CONTINUAR")
                                        .font(font_cond_bold(15.0))
                                        .color(TEXT_PRIMARY),
                                )
                                .fill(TAB_INACTIVE_BG)
                                .corner_radius(0.5),
                            );
                        if dismiss.clicked() {
                            app.modal_resolution_prompt = false;
                        }
                        help::tooltip(dismiss, "Fechar aviso de resolução");
                    });
                });
        });
}

pub fn console_label(c: &str) -> &'static str {
    if c == "series-x" {
        "Xbox Series X"
    } else {
        "Xbox Series S"
    }
}

pub fn pool_label(b: &str) -> String {
    if b == "default" {
        "Automático (console)".into()
    } else {
        format!("{b} MiB")
    }
}

pub fn first_gameplay_boot_row(sessions: &[crate::core::model::SessionFolderReport]) -> usize {
    sessions
        .iter()
        .flat_map(|s| s.boots.iter().rev())
        .position(|b| !b.is_preload && b.stable.weighted_fps.is_some())
        .unwrap_or(0)
}

#[allow(dead_code)]
pub fn settings_for_section(section: SettingSection) -> Vec<&'static SettingDef> {
    SETTINGS.iter().filter(|s| s.section == section).collect()
}
