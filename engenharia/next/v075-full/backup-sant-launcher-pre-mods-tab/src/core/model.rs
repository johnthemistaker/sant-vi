#![allow(dead_code)]

use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::BTreeMap;
use std::path::PathBuf;

pub type Res<T> = Result<T, String>;
pub type Values = BTreeMap<String, String>;

/// Identidade de uma versão/executável do catálogo (separada do Perfil).
#[derive(Clone, Debug, Deserialize)]
pub struct VersionEntry {
    pub id: String,
    pub nome: String,
    #[serde(default)]
    pub commit: String,
    #[serde(default)]
    pub base: String,
    #[serde(default)]
    pub descricao: String,
    pub estado: String,
    #[serde(rename = "estadoNota", default)]
    pub estado_nota: String,
    #[serde(default)]
    pub data: String,
    pub exe: String,
    pub sha256: String,
    pub ambiente: Values,
    pub console: String,
    #[serde(rename = "streamBudget")]
    pub budget: Value,
    #[serde(rename = "lerOptionsIni", default)]
    pub official: bool,
    #[serde(rename = "budgetDoOptions")]
    pub official_budget: Option<bool>,
    #[serde(rename = "taxaDoOptions")]
    pub official_fps: Option<bool>,
    #[serde(rename = "LARP_CACHE_DIR", default, deserialize_with = "empty_if_null")]
    pub cache: String,
    #[serde(rename = "manifestoIdentidade", default, deserialize_with = "empty_if_null")]
    pub manifesto_identidade: String,
    #[serde(rename = "partidaLiberada")]
    pub play: Option<bool>,
    #[serde(rename = "scriptOficial", default, deserialize_with = "empty_if_null")]
    pub script_oficial: String,
    #[serde(rename = "configOficial", default, deserialize_with = "empty_if_null")]
    pub config_oficial: String,
    #[serde(rename = "scriptCandidata", default, deserialize_with = "empty_if_null")]
    pub script_candidata: String,
    #[serde(rename = "configCandidata", default, deserialize_with = "empty_if_null")]
    pub config_candidata: String,
    #[serde(rename = "manifestoStore", default, deserialize_with = "empty_if_null")]
    pub manifesto_store: String,
    #[serde(rename = "logsAnteriores")]
    pub history: Option<String>,
    #[serde(default)]
    pub notas: String,
    #[serde(rename = "fgNativo", default)]
    pub fg_nativo: Option<NativeFg>,
    #[serde(rename = "fgAnrPath", default)]
    pub fg_anr_path: String,
    #[serde(default)]
    pub forks: Option<ForkSource>,
}

#[derive(Clone, Debug, Deserialize)]
pub struct ForkSource {
    #[serde(default)]
    pub repo: String,
    #[serde(default)]
    pub oficial: bool,
    #[serde(default)]
    pub previa: bool,
    #[serde(default)]
    pub tag: String,
    pub origem: String,
    pub instancia: PathBuf,
    pub preload: bool,
    #[serde(rename = "preloadOffline", default)]
    pub preload_offline: bool,
    #[serde(rename = "resolucaoPorEnv", default)]
    pub resolution_by_env: bool,
    #[serde(rename = "resolucaoPadrao", default)]
    pub default_resolution: String,
    #[serde(rename = "resolucoes", default)]
    pub resolutions: Vec<String>,
    #[serde(rename = "fgPorVersao", default)]
    pub fg_per_version: bool,
    #[serde(default)]
    pub prefixo: String,
    #[serde(default)]
    pub binario: String,
    #[serde(rename = "anrLocal", default)]
    pub anr_local: Option<LocalAnr>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct LocalAnr {
    pub base_commit: String,
    pub base_sha256: String,
    pub binario: String,
    pub sha256: String,
    pub dll_sha256: String,
}

impl ForkSource {
    pub fn boot_resolution<'a>(&'a self, saved: &'a str) -> Option<&'a str> {
        self.resolution_by_env.then(|| {
            if self.resolutions.iter().any(|value| value == saved) {
                saved
            } else {
                self.default_resolution.as_str()
            }
        })
    }
}

fn empty_if_null<'de, D: serde::Deserializer<'de>>(d: D) -> Result<String, D::Error> {
    Option::<String>::deserialize(d).map(Option::unwrap_or_default)
}

fn string_or_number<'de, D: serde::Deserializer<'de>>(d: D) -> Result<String, D::Error> {
    Value::deserialize(d).map(|v| word(&v))
}

pub fn word(v: &Value) -> String {
    v.as_str()
        .map(str::to_owned)
        .unwrap_or_else(|| v.to_string())
}

/// Configuração de runtime/perfil ligada à execução (Console, Pool, Variáveis).
#[derive(Clone, Debug, Deserialize, Serialize, PartialEq)]
pub struct RuntimeConfig {
    pub console: String,
    #[serde(rename = "streamBudget", deserialize_with = "string_or_number")]
    pub budget: String,
    #[serde(rename = "budgetDoOptions", default)]
    pub official_budget: bool,
    #[serde(rename = "taxaDoOptions", default)]
    pub official_fps: bool,
    #[serde(rename = "LARP_CACHE_DIR", default, deserialize_with = "empty_if_null")]
    pub cache: String,
    #[serde(rename = "ambiente")]
    pub vars: Values,
    #[serde(rename = "fgNativo", default, skip_serializing_if = "Option::is_none")]
    pub fg_nativo: Option<NativeFg>,
}

pub const NATIVE_FG_ID: &str = "fg-nativo";

#[derive(Clone, Copy, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(rename_all = "lowercase")]
pub enum NativeFg {
    Anr,
    Uniforme,
}

impl NativeFg {
    pub fn parse(value: &str) -> Option<Self> {
        match value {
            "anr" => Some(Self::Anr),
            "uniforme" => Some(Self::Uniforme),
            _ => None,
        }
    }

    pub fn key(self) -> &'static str {
        match self {
            Self::Anr => "anr",
            Self::Uniforme => "uniforme",
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Anr => "ANR (Apex)",
            Self::Uniforme => "DLSS-G · cadência uniforme",
        }
    }

    pub fn apply(self, env: &mut Values, anr_path: &str) {
        env.insert("LARP_FG_PRESENT_STATS".into(), "1".into());
        match self {
            Self::Anr => {
                env.insert("LARP_FG_BACKEND".into(), "anr".into());
                env.insert("LARP_ANR_PATH".into(), anr_path.into());
            }
            Self::Uniforme => {
                env.insert("LARP_FG_BACKEND".into(), "ngx".into());
                env.insert("LARP_FG_PACE_UNIFORM".into(), "1".into());
            }
        }
    }
}

pub const NATIVE_FG_MODE_VARS: [&str; 5] = [
    "LARP_FG_BACKEND",
    "LARP_FG_PACE_UNIFORM",
    "LARP_FG_PACE_MADE",
    "LARP_FG_PRESENT_STATS",
    "LARP_ANR_PATH",
];

impl VersionEntry {
    pub fn runtime_config(&self) -> RuntimeConfig {
        RuntimeConfig {
            console: self.console.clone(),
            budget: word(&self.budget),
            official_budget: self.official_budget.unwrap_or(self.official),
            official_fps: self.official_fps.unwrap_or(self.official),
            cache: self.cache.clone(),
            vars: self.ambiente.clone(),
            fg_nativo: self.fg_nativo,
        }
    }

    pub fn is_candidate(&self) -> bool {
        self.forks.is_none() && !self.script_candidata.is_empty()
    }

    pub fn is_sant_vi_next(&self) -> bool {
        self.id == "sant-vi-next"
    }

    pub fn supports_preload(&self) -> bool {
        !self.is_sant_vi_next() && self.forks.as_ref().is_none_or(|fork| fork.preload)
    }

    pub fn is_ciclo1_official(&self) -> bool {
        !self.script_oficial.is_empty() && !self.config_oficial.is_empty()
    }

    pub fn status_badge(&self) -> &'static str {
        match self.estado.as_str() {
            "em-uso" => "EM USO (LIBERADA PELO JOÃO)",
            "oficial" => "OFICIAL",
            "referencia" => "REFERÊNCIA",
            "candidata" => "CANDIDATA",
            "retida" => "RETIDA",
            "experimental" => "EXPERIMENTAL",
            _ => "CATÁLOGO",
        }
    }

    pub fn short_commit(&self) -> &str {
        if self.commit.len() > 8 {
            &self.commit[..8]
        } else if self.commit.is_empty() {
            "—"
        } else {
            &self.commit
        }
    }
}

/// Configuração de início da última partida concluída pelo lançador.
#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct LastPlay {
    pub version_name: String,
    pub exe_sha: String,
    pub console: String,
    pub ini_sha: String,
    pub summary: Values,
}

/// Perfil nomeado salvo pelo usuário (perfis.json).
#[derive(Clone, Debug, Deserialize, Serialize)]
pub struct SavedProfile {
    pub nome: String,
    pub versao: String,
    pub ini: Values,
    pub runtime: RuntimeConfig,
    #[serde(default, skip_serializing_if = "Values::is_empty")]
    pub fg: Values,
}

/// Como o lançamento será despachado (respeitando scripts existentes sem editá-los).
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum LaunchDispatch {
    /// Usa CNF-v1.2.4\ferramentas\jogar-ciclo1.ps1 + ciclo1.json (ambiente exato).
    Ciclo1Script {
        script: PathBuf,
        config: PathBuf,
    },
    /// Usa script e JSON próprios de candidata (ex.: B1\jogar-candidata.ps1).
    CandidateScript {
        script: PathBuf,
        config: PathBuf,
    },
    ForkScript,
    /// Usa Lancador\jogar-versao.ps1 (oficiais, referências ou ambiente customizado).
    CatalogScript {
        reason: String,
    },
}

impl LaunchDispatch {
    pub fn short_label(&self) -> &str {
        match self {
            Self::Ciclo1Script { .. } => "jogar-ciclo1.ps1 (ciclo1.json)",
            Self::CandidateScript { .. } => "jogar-candidata.ps1 (JSON próprio)",
            Self::ForkScript => "jogar-fork.ps1 (instância própria)",
            Self::CatalogScript { .. } => "jogar-versao.ps1 (catálogo)",
        }
    }
}

/// Estado do manifesto quente calculado conforme manifest.rs.
#[derive(Clone, Debug, Default)]
pub struct WarmManifestInfo {
    pub warm: bool,
    pub archive_key: String,
    pub env_hash: String,
    pub active_path: Option<PathBuf>,
    pub archive_path: Option<PathBuf>,
    pub active_identity: Option<String>,
    pub active_entries: Option<usize>,
    pub archive_identity: Option<String>,
    pub archive_entries: Option<usize>,
    pub private_cache: bool,
    pub cache_dir: PathBuf,
    pub blobs_dir: Option<PathBuf>,
    pub manifest_vars: Vec<(String, String)>,
    pub runtime_only_vars: Vec<(String, String)>,
    pub problem: Option<String>,
}

/// Informações de um executável bin-* encontrado na instância (para auditoria).
#[derive(Clone, Debug)]
pub struct DiscoveredBinary {
    pub folder: String,
    pub path: PathBuf,
    pub sha256: Option<String>,
    pub in_catalog: bool,
}

/// Informações de um backup de save em evidencias\saves-backup.
#[derive(Clone, Debug)]
pub struct SaveBackupInfo {
    pub name: String,
    pub path: PathBuf,
    pub modified_display: String,
    pub file_count: usize,
    pub total_bytes: u64,
}

/// Estado avaliado de uma versão do catálogo.
#[derive(Clone, Debug)]
pub struct VersionStatus {
    pub entry: VersionEntry,
    pub exe_exists: bool,
    pub actual_sha: Option<String>,
    pub sha_ok: bool,
    pub local_anr: Option<Result<(), &'static str>>,
    pub local_anr_manifest: Option<WarmManifestInfo>,
    pub effective_budget: String,
    pub effective_env: Values,
    pub manifest: WarmManifestInfo,
    pub dispatch: LaunchDispatch,
    pub matches_ciclo1_json: bool,
    pub ciclo1_diff_reason: Option<String>,
}

#[derive(Clone, Debug, Default)]
pub struct SystemState {
    pub disk_free_gb: Option<f64>,
    pub runtime_running: bool,
    pub games: Vec<(u32, String)>,
    pub rtss: bool,
    pub heavy_processes: Vec<String>,
    pub queue_paused: bool,
    pub queue_pause_text: Option<String>,
    pub heavy_locked: bool,
    pub heavy_lock_text: Option<String>,
    pub archive_locked: bool,
    pub master_manifest_sha: Option<String>,
    pub master_manifest_identity: Option<String>,
    pub master_manifest_entries: Option<usize>,
    pub active_matches_master: Option<bool>,
    pub game_dir_alert: bool,
    pub env_approved: bool,
    pub save_file_count: usize,
    pub settings_ini_sha: String,
    pub settings_ini_mtime: String,
}

#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub enum NextSave {
    #[default]
    Personal,
    Test70,
}

impl NextSave {
    pub fn key(self) -> &'static str {
        match self {
            Self::Personal => "meu",
            Self::Test70 => "70pct",
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Personal => "Meu save",
            Self::Test70 => "Save 70% · isolado",
        }
    }
}

#[derive(Clone, Copy, Default, PartialEq, Eq, Debug)]
pub enum NextMods {
    #[default]
    Disabled,
    Kerosene,
}

impl NextMods {
    pub const DIR: &'static str = r"C:\Sant-VI-dev\Sant-VI-Next\mods-trainer";

    pub fn key(self) -> &'static str {
        match self {
            Self::Disabled => "desativado",
            Self::Kerosene => "ativado",
        }
    }

    pub fn label(self) -> &'static str {
        match self {
            Self::Disabled => "Desativado",
            Self::Kerosene => "Ativado (Kerosene)",
        }
    }
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum SaveChoice {
    Next(NextSave, NextMods),
    ForkCurrent,
    Fork70,
}

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub enum LaunchMode {
    Play,
    Preload,
    DryRun,
    Backup,
    Restore70,
}

impl LaunchMode {
    pub fn raw(self) -> &'static str {
        match self {
            Self::Play => "partida",
            Self::Preload => "preload",
            Self::DryRun => "seco",
            Self::Backup => "backup",
            Self::Restore70 => "restaurar-70pct",
        }
    }

    pub fn title(self) -> &'static str {
        match self {
            Self::Play => "INICIAR PARTIDA",
            Self::Preload => "AQUECER CACHE (PRELOAD)",
            Self::DryRun => "CONFERÊNCIA EM MODO SECO",
            Self::Backup => "BACKUP VERIFICADO DOS SAVES",
            Self::Restore70 => "RESTAURAR SAVE 70% LIMPO",
        }
    }
}

pub enum JobEvent {
    Line(String, super::output::LogLevel),
    Done(Res<i32>),
}

/// Fase de medição dentro de um boot (separa gameplay estável de resets/carregamentos).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SamplePhase {
    StableGameplay,
    ResetOrConfig,
    LoadingOrMenu,
}

#[derive(Clone, Debug)]
pub struct PerfWindowSample {
    pub timestamp: String,
    pub frames: u32,
    pub fps: Option<f64>,
    pub median_ms: f64,
    pub p95_ms: f64,
    pub p99_ms: f64,
    pub longest_ms: f64,
    pub draws_per_frame: Option<u32>,
    pub gpu_busy_pct: Option<f64>,
    pub cpu_prep_ms: Option<f64>,
    pub pipelines_making: u32,
    pub vram_used_mb: Option<u32>,
    pub vram_budget_mb: Option<u32>,
    pub phase: SamplePhase,
    pub event_note: Option<String>,
}

#[derive(Clone, Debug, Default)]
pub struct PhaseMetrics {
    pub block_count: usize,
    pub total_frames: u64,
    pub start_time: String,
    pub end_time: String,
    pub weighted_fps: Option<f64>,
    pub median_block_fps: Option<f64>,
    pub median_ms: Option<f64>,
    pub p95_ms_max: Option<f64>,
    pub p99_ms_max: Option<f64>,
    pub worst_ms: Option<f64>,
    pub worst_event_note: Option<String>,
    pub avg_gpu_busy_pct: Option<f64>,
    pub avg_cpu_prep_ms: Option<f64>,
    pub peak_vram_mb: Option<u32>,
    pub vram_budget_mb: Option<u32>,
    pub window_label: String,
    pub method_label: String,
}

/// Um boot individual extraído de play.log + play.log.err (uma pasta pode ter vários boots).
#[derive(Clone, Debug, Default)]
pub struct BootReport {
    pub boot_index: usize,
    pub start_time: String,
    pub end_time: String,
    pub console: String,
    pub output_resolution: String,
    pub ui_pool_mib: Option<u32>,
    pub upscaler: String,
    pub upscaler_mode_start: String,
    pub upscaler_mode_end: String,
    pub dlss_renders_observed: Vec<String>,
    pub fg_start: String,
    pub fg_end: String,
    pub fg_transitions: Vec<String>,
    pub reflex: String,
    pub motion_blur: String,
    pub texture_detail: String,
    pub stream_pool: String,
    pub larp_keys: BTreeMap<String, String>,
    pub ini_overrides: BTreeMap<String, String>,
    pub menu_changes: Vec<String>,
    pub warm_manifest_loaded: Option<bool>,
    pub warm_manifest_entries: Option<u64>,
    pub manifest_skipped: Option<u64>,
    pub shader_cache_misses: Option<u64>,
    pub dstorage_errors: usize,
    pub gpu_owned_errors: usize,
    pub crash: Option<String>,
    pub clean_exit: bool,
    pub is_preload: bool,
    pub stable: PhaseMetrics,
    pub resets: PhaseMetrics,
    pub loading: PhaseMetrics,
    pub samples: Vec<PerfWindowSample>,
}

/// Uma pasta de sessão (ex.: CNF-v1.2.4\medicoes\ciclo1-20261208-054140-428-24624).
#[derive(Clone, Debug)]
pub struct SessionFolderReport {
    pub folder_name: String,
    pub path: PathBuf,
    pub source_group: String,
    pub modified_display: String,
    pub is_preload: bool,
    pub exit_code: Option<i64>,
    pub outcome: String,
    pub boots: Vec<BootReport>,
}
