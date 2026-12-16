//! Camada funcional do lançador: descoberta de caminhos (Sant-VI / uso / CNF-v1.2.4 / orq),
//! verificação de fila e travas, gravação atômica com backup e despacho exato de scripts
//! (`jogar-ciclo1.ps1`, `jogar-candidata.ps1`, `jogar-versao.ps1` ou `jogar-fork.ps1`).

use crate::core::manifest::{
    MANIFEST_FILE, check_no_reparse, inspect_warm_status, read_manifest_header,
};
use crate::core::model::{
    DiscoveredBinary, JobEvent, LastPlay, LaunchDispatch, LaunchMode, Res, RuntimeConfig, SaveBackupInfo,
    SavedProfile, SessionFolderReport, SystemState, Values, VersionEntry, VersionStatus, WarmManifestInfo, word,
    NativeFg, NextMods, NextSave, SaveChoice, NATIVE_FG_ID, NATIVE_FG_MODE_VARS,
};
use crate::core::settings_schema::{IniFile, parse_entry};
use chrono::{DateTime, Local};
use serde_json::Value;
use sha2::{Digest, Sha256};
use std::collections::{BTreeMap, HashSet};
use std::ffi::OsStr;
use std::fs::{self, File, OpenOptions};
use std::io::{BufRead, BufReader, Read, Write};
use std::os::windows::{ffi::OsStrExt, process::CommandExt};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::sync::mpsc::Sender;

use super::output::decode_line;
use std::time::UNIX_EPOCH;
use windows_sys::Win32::{
    Foundation::{CloseHandle, INVALID_HANDLE_VALUE},
    Storage::FileSystem::{GetDiskFreeSpaceExW, MOVEFILE_WRITE_THROUGH, MoveFileExW, ReplaceFileW},
    System::Diagnostics::ToolHelp::{
        CreateToolhelp32Snapshot, PROCESSENTRY32W, Process32FirstW, Process32NextW,
        TH32CS_SNAPPROCESS,
    },
};

const CREATE_NO_WINDOW: u32 = 0x08000000;

// The bundled 3.0.2 SDK reports one interpolated frame on this installation.
pub const XEFG_MAX_FACTOR: u8 = 2;

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct XefgRecipe {
    base_commit: String,
    base_sha256: String,
    commit: String,
    sha256: String,
    sdk: String,
    #[serde(default)]
    sr: bool,
    binario: Option<String>,
}

fn verified_xefg_recipe(root: &Path, entry: &VersionEntry) -> Option<XefgRecipe> {
    if !valid_id(&entry.id) { return None; }
    let root = root.join("fg/xefg-local");
    let config = root.join(format!("{}.json", entry.id));
    let recipe: Option<XefgRecipe> = check_no_reparse(&config).ok()
        .and_then(|_| fs::read(&config).ok())
        .and_then(|bytes| json_bytes(&bytes).ok());
    recipe.filter(|recipe| {
        let legacy = format!("{}-xefg.exe", entry.id);
        let exe = recipe.binario.as_deref().unwrap_or(&legacy);
        let base_name = Path::new(&entry.exe).file_name().and_then(OsStr::to_str);
        recipe.base_commit == entry.commit
            && recipe.base_sha256.eq_ignore_ascii_case(&entry.sha256)
            && recipe.commit.len() == 40 && recipe.commit.bytes().all(|b| b.is_ascii_hexdigit())
            && recipe.sdk == "3.0.2" && uppercase_sha(&recipe.sha256)
            && (exe == legacy || Some(exe) == base_name)
            && verified_anr_file(
                &root.join(&entry.id).join(&recipe.sha256).join("bin").join(exe),
                &recipe.sha256,
            )
    })
}

pub fn has_separate_anr_recipe(id: &str) -> bool {
    matches!(id, "ciclo1" | "fork-vodka-v0-4-8" | "larpcity-v1-3-0")
}

#[derive(serde::Deserialize)]
#[serde(rename_all = "camelCase")]
struct AnrRecipe {
    base_commit: String,
    base_sha256: String,
    commit: String,
    sha256: String,
    dll_sha256: String,
    arquivos: BTreeMap<String, String>,
}

fn uppercase_sha(value: &str) -> bool {
    value.len() == 64 && value.bytes().all(|b| b.is_ascii_digit() || (b'A'..=b'F').contains(&b))
}

fn verified_anr_file(path: &Path, sha: &str) -> bool {
    uppercase_sha(sha) && check_no_reparse(path).is_ok()
        && hash_file(path).is_ok_and(|hash| hash == sha)
}


#[allow(dead_code)]
#[derive(Clone)]
pub struct WorkspacePaths {
    pub launcher_root: PathBuf,
    pub sant_vi_root: PathBuf,
    pub cnf_root: PathBuf,
    pub instance_dir: PathBuf,
    pub save_dir: PathBuf,
    pub ini_path: PathBuf,
    pub catalog_path: PathBuf,
    pub profiles_path: PathBuf,
    pub queue_dir: PathBuf,
    process_probe: fn() -> SystemState,
    pub evidence_dir: PathBuf,
    pub medicoes_dir: PathBuf,
    pub launcher_sessions_dir: PathBuf,
    pub warehouse_dir: PathBuf,
    pub ciclo1_script: PathBuf,
    pub ciclo1_json: PathBuf,
}

pub struct LauncherSnapshot {
    pub xefg_sdk_valid: bool,
    pub xess_sdk_valid: bool,
    pub local_xefg: HashSet<String>,
    pub local_xess: HashSet<String>,
    pub capabilities: super::capabilities::Matrix,
    pub versions: Vec<VersionStatus>,
    pub settings: BTreeMap<PathBuf, Res<IniFile>>,
    pub catalog_sha: String,
    pub profiles: Vec<SavedProfile>,
    pub sessions: Vec<SessionFolderReport>,
    pub backups: Vec<SaveBackupInfo>,
    pub binaries: Vec<DiscoveredBinary>,
    pub ciclo1_json_data: Option<Ciclo1JsonData>,
}

#[allow(dead_code)]
#[derive(Clone, Debug)]
pub struct Ciclo1JsonData {
    pub exe: String,
    pub sha256: String,
    pub budget: String,
    pub env: Values,
    pub validacao_aprovada: bool,
    pub validacao_motivo: String,
}

impl WorkspacePaths {
    pub fn discover() -> Res<Self> {
        let exe = std::env::current_exe().map_err(msg)?;
        let cwd = std::env::current_dir().ok();
        let launcher_root = exe
            .ancestors()
            .skip(1)
            .chain(cwd.iter().flat_map(|dir| dir.ancestors()))
            .find(|p| p.join("versoes.json").is_file() && p.join("jogar-versao.ps1").is_file())
            .ok_or("Pasta do lançador (versoes.json / jogar-versao.ps1) não encontrada.")?
            .to_owned();
        let projetos = launcher_root
            .parent()
            .ok_or("Pasta Projetos não encontrada.")?;

        let sant_vi_root = projetos.join("Sant-VI");
        // Sant-VI\uso é uma junção para CNF-v1.2.4; os scripts existentes usam CNF-v1.2.4 diretamente.
        let cnf_root = if projetos.join("CNF-v1.2.4").is_dir() {
            projetos.join("CNF-v1.2.4")
        } else {
            fs::canonicalize(sant_vi_root.join("uso")).map_err(msg)?
        };
        let instance_dir = cnf_root.join("Larp-teste");
        let save_dir = instance_dir.join("data");
        let queue_dir = fs::canonicalize(r"C:\ReC-relatorios\_work\orq")
            .unwrap_or_else(|_| PathBuf::from(r"C:\ReC-relatorios\_work\orq"));

        Ok(Self {
            catalog_path: launcher_root.join("versoes.json"),
            profiles_path: launcher_root.join("perfis.json"),
            launcher_sessions_dir: launcher_root.join("sessoes"),
            evidence_dir: cnf_root.join("evidencias"),
            medicoes_dir: cnf_root.join("medicoes"),
            warehouse_dir: if sant_vi_root.join(r"laboratorio\manifestos").is_dir() {
                sant_vi_root.join(r"laboratorio\manifestos")
            } else {
                projetos.join(r"CNF-v1.2.3-agua\manifestos")
            },
            ini_path: save_dir.join(r"7952987A\settings.ini"),
            ciclo1_script: cnf_root.join(r"ferramentas\jogar-ciclo1.ps1"),
            ciclo1_json: cnf_root.join(r"ferramentas\ciclo1.json"),
            launcher_root,
            sant_vi_root,
            cnf_root,
            instance_dir,
            save_dir,
            queue_dir,
            process_probe: inspect_processes,
        })
    }

    pub fn read_ciclo1_json(&self) -> Option<Ciclo1JsonData> {
        let bytes = fs::read(&self.ciclo1_json).ok()?;
        let v: Value = json_bytes(&bytes).ok()?;
        let mut env = Values::new();
        if let Some(obj) = v["ambiente"].as_object() {
            for (k, val) in obj {
                if let Some(s) = val.as_str() {
                    env.insert(k.clone(), s.to_owned());
                }
            }
        }
        Some(Ciclo1JsonData {
            exe: v["exe"].as_str().unwrap_or_default().to_owned(),
            sha256: v["sha256"].as_str().unwrap_or_default().to_ascii_uppercase(),
            budget: word(&v["streamBudget"]),
            env,
            validacao_aprovada: v["validacaoAprovada"].as_bool().unwrap_or(false),
            validacao_motivo: v["validacaoMotivo"].as_str().unwrap_or_default().to_owned(),
        })
    }

    pub fn read_options_ini(&self) -> (String, String) {
        let mut budget = "default".to_owned();
        let mut fps = "60".to_owned();
        if let Ok(text) = fs::read_to_string(self.instance_dir.join("options.ini")) {
            for line in text.lines() {
                match parse_entry(line) {
                    Some(("stream_budget", v)) => budget = v.to_owned(),
                    Some(("frame_rate", v)) => fps = v.to_owned(),
                    _ => {}
                }
            }
        }
        (budget, fps)
    }

    pub fn snapshot(&self) -> Res<LauncherSnapshot> {
        let raw_catalog = fs::read(&self.catalog_path).map_err(msg)?;
        let entries: Vec<VersionEntry> = json_bytes(&raw_catalog)?;
        let mut ids = HashSet::new();
        if entries.is_empty()
            || entries
                .iter()
                .any(|v| !valid_id(&v.id) || !ids.insert(v.id.clone()))
        {
            return Err("Catálogo versoes.json vazio ou com IDs inválidos.".into());
        }

        let official = self.read_options_ini();
        let ciclo1_json = self.read_ciclo1_json();

        let versions: Vec<VersionStatus> = entries
            .into_iter()
            .map(|entry| self.evaluate_version(entry, &official, ciclo1_json.as_ref()))
            .collect();

        let catalog_exes: HashSet<String> = versions
            .iter()
            .map(|v| v.entry.exe.to_ascii_lowercase())
            .collect();

        let mut settings = BTreeMap::new();
        for version in &versions {
            if let Ok(path) = self.settings_path(version) {
                settings.entry(path.clone()).or_insert_with(|| IniFile::load(&path));
            }
        }
        let profiles = self.read_profiles()?;
        let sessions = Vec::new(); // O histórico completo é lido fora da thread da interface.
        let backups = self.list_save_backups();
        let binaries = self.discover_binaries(&catalog_exes);

        let intel = self.launcher_root.join("sdk/intel/xefg-3.0.2");
        let xefg_sdk_valid = [
            ("libxess_fg.dll", "EC5E0C65E075570C6EDE72618BB666D0BE0C2E10B2EA9762C0FE8CB8E375AB27"),
            ("libxell.dll", "D2030DCD694FDA8F2EC7E044B13E6DB8F0B56D4BA9113A5EFAD334E3F3DED8C7"),
        ].iter().all(|(dll, sha)| hash_file(&intel.join(dll)).is_ok_and(|hash| hash == *sha));
        let xess_sdk_valid = verified_anr_file(&intel.join("libxess.dll"),
            "251659DD84A3E84DE67C886A4186E01F3ECA49B00641906FE38BB6B807E5D5B7");
        let mut local_xefg = HashSet::new();
        let mut local_xess = HashSet::new();
        for v in versions.iter().filter(|v| v.sha_ok) {
            if let Some(recipe) = verified_xefg_recipe(&self.launcher_root, &v.entry) {
                local_xefg.insert(v.entry.id.clone());
                if recipe.sr { local_xess.insert(v.entry.id.clone()); }
            }
        }
        Ok(LauncherSnapshot {
            xefg_sdk_valid,
            xess_sdk_valid,
            local_xefg,
            local_xess,
            capabilities: super::capabilities::Matrix::load(&self.launcher_root),
            versions,
            settings,
            catalog_sha: digest(&raw_catalog),
            profiles,
            sessions,
            backups,
            binaries,
            ciclo1_json_data: ciclo1_json,
        })
    }

    fn evaluate_version(
        &self,
        entry: VersionEntry,
        official: &(String, String),
        ciclo1_json: Option<&Ciclo1JsonData>,
    ) -> VersionStatus {
        let cfg = entry.runtime_config();
        let effective_budget = if cfg.official_budget {
            official.0.clone()
        } else {
            cfg.budget.clone()
        };

        let mut effective_env = cfg.vars.clone();
        let default_cache = self.instance_dir.join("cache");
        let cache_dir = if cfg.cache.is_empty() {
            default_cache.clone()
        } else {
            PathBuf::from(&cfg.cache)
        };
        effective_env.insert(
            "LARP_CACHE_DIR".into(),
            cache_dir.to_string_lossy().into_owned(),
        );
        if cfg.official_fps {
            effective_env.insert("LARP_FRAME_RATE".into(), official.1.clone());
        }
        if let Some(mode) = cfg.fg_nativo {
            mode.apply(&mut effective_env, &entry.fg_anr_path);
        }

        let exe_path = Path::new(&entry.exe);
        let exe_exists = exe_path.is_file();
        let actual_sha = if exe_exists {
            hash_file(exe_path).ok()
        } else {
            None
        };
        let sha_ok = actual_sha
            .as_deref()
            .is_some_and(|s| s.eq_ignore_ascii_case(&entry.sha256));

        // Armazém próprio para candidatas (manifestoStore no JSON, manifesto-b1 legado ou armazém principal)
        let warehouse = if !entry.manifesto_store.is_empty() {
            PathBuf::from(&entry.manifesto_store)
        } else if entry.is_candidate() && entry.id.contains("b1") {
            self.evidence_dir.join("manifesto-b1")
        } else {
            self.warehouse_dir.clone()
        };

        let manifest = if let Some(fork) = &entry.forks {
            let cache_dir = fork.instancia.join("cache");
            let warm = fork.preload && fork_cache_warmed(&entry, &cache_dir, &self.launcher_root.join("atividade"));
            WarmManifestInfo {
                private_cache: true,
                cache_dir,
                warm,
                ..Default::default()
            }
        } else {
            inspect_warm_status(
                &entry.sha256,
                sha_ok,
                &effective_env,
                &cache_dir,
                &default_cache,
                &warehouse,
                &entry.manifesto_identidade,
                (entry.id == NATIVE_FG_ID).then_some(entry.fg_anr_path.as_str()),
            )
        };

        // Verificar paridade exata com ciclo1.json para decidir o script de despacho
        let (matches_ciclo1_json, ciclo1_diff_reason) = if entry.is_ciclo1_official() {
            if let Some(c1) = ciclo1_json {
                let mut diffs = Vec::new();
                if !entry.exe.eq_ignore_ascii_case(&c1.exe) {
                    diffs.push("exe diferente");
                }
                if effective_budget != c1.budget {
                    diffs.push("streamBudget alterado");
                }
                if !cfg.cache.is_empty() {
                    diffs.push("cache próprio definido");
                }
                if cfg.vars != c1.env {
                    diffs.push("variáveis LARP_* alteradas");
                }
                if diffs.is_empty() {
                    (true, None)
                } else {
                    (false, Some(diffs.join(", ")))
                }
            } else {
                (false, Some("ciclo1.json indisponível".into()))
            }
        } else {
            (false, None)
        };

        let dispatch = if entry.forks.is_some() {
            LaunchDispatch::ForkScript
        } else if entry.is_candidate()
            && Path::new(&entry.script_candidata).is_file()
            && Path::new(&entry.config_candidata).is_file()
        {
            LaunchDispatch::CandidateScript {
                script: PathBuf::from(&entry.script_candidata),
                config: PathBuf::from(&entry.config_candidata),
            }
        } else if entry.is_ciclo1_official()
            && matches_ciclo1_json
            && Path::new(&entry.script_oficial).is_file()
        {
            LaunchDispatch::Ciclo1Script {
                script: PathBuf::from(&entry.script_oficial),
                config: PathBuf::from(&entry.config_oficial),
            }
        } else {
            let reason = if let Some(diff) = &ciclo1_diff_reason {
                format!("Ambiente diverge de ciclo1.json ({diff}); usando jogar-versao.ps1")
            } else {
                "Versão do catálogo via jogar-versao.ps1".into()
            };
            LaunchDispatch::CatalogScript { reason }
        };

        let separate_anr = has_separate_anr_recipe(&entry.id).then(|| self.check_anr_recipe(&entry));
        let local_anr_manifest = if entry.is_ciclo1_official() {
            separate_anr.as_ref().and_then(|recipe| recipe.as_ref().ok()).map(|(recipe, root)| {
                let bin = root.join("bin");
                let cache = cache_dir.clone();
                let apex = self.apex_path();
                let mut env = effective_env.clone();
                for (key, path) in [
                    ("LARP_CACHE_DIR", cache.clone()),
                    ("LARP_DLSS_PATH", bin.join("dlss")),
                    ("LARP_FSR_PATH", bin.join("fsr")),
                    ("LARP_ANR_PATH", apex),
                ] {
                    env.insert(key.into(), path.to_string_lossy().into_owned());
                }
                env.entry("LARP_SHADER_REPLACE".into()).or_insert_with(|| {
                    Path::new(&entry.exe).with_file_name("shader-replace").display().to_string()
                });
                for (key, value) in [
                    ("LARP_FG_BACKEND", "anr"),
                    ("LARP_FRAME_GENERATOR", "dlss"),
                    ("LARP_FRAME_GENERATION", "2x"),
                ] {
                    env.insert(key.into(), value.into());
                }
                inspect_warm_status(&recipe.sha256, sha_ok, &env, &cache, &cache,
                    &root.join("manifestos"), "", None)
            })
        } else {
            None
        };
        let local_anr = separate_anr.map(|recipe| recipe.map(|_| ()))
            .or_else(|| self.check_local_anr(&entry));
        VersionStatus {
            entry,
            exe_exists,
            actual_sha,
            sha_ok,
            local_anr,
            local_anr_manifest,
            effective_budget,
            effective_env,
            manifest,
            dispatch,
            matches_ciclo1_json,
            ciclo1_diff_reason,
        }
    }

    fn apex_path(&self) -> PathBuf {
        self.launcher_root.join("sdk").join("apex").join("FG-V.B20").join("dlssg").join("nvngx_dlssg.dll")
    }

    fn check_anr_recipe(&self, entry: &VersionEntry) -> Result<(AnrRecipe, PathBuf), &'static str> {
        let root = self.launcher_root.join("fg").join("anr-local");
        let config = root.join(format!("{}.json", entry.id));
        let recipe: AnrRecipe = check_no_reparse(&config).ok()
            .and_then(|_| fs::read(&config).ok())
            .and_then(|bytes| json_bytes(&bytes).ok())
            .ok_or("Receita ANR local ausente ou inválida")?;
        if recipe.base_commit != entry.commit || !recipe.base_sha256.eq_ignore_ascii_case(&entry.sha256)
            || recipe.commit.len() != 40 || !recipe.commit.bytes().all(|b| b.is_ascii_hexdigit())
            || !uppercase_sha(&recipe.sha256)
        {
            return Err("Receita ANR vinculada a outra revisão ou inválida");
        }
        let root = root.join(&entry.id).join(&recipe.sha256);
        let bin = root.join("bin");
        if !verified_anr_file(&bin.join(format!("{}-anr.exe", entry.id)), &recipe.sha256)
            || !verified_anr_file(&self.apex_path(), &recipe.dll_sha256)
        {
            return Err("Executável da variante ou DLL da Apex ausente ou divergente");
        }
        if ["D3D12/D3D12Core.dll", "dlss/nvngx_dlss.dll", "dlss/nvngx_dlssg.dll"]
            .iter().any(|file| !recipe.arquivos.contains_key(*file))
            || recipe.arquivos.iter().any(|(file, sha)| {
                !file.split('/').all(|part| !matches!(part, "" | "." | "..") && part.bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b'-')))
                    || !verified_anr_file(&bin.join(file), sha)
            })
        {
            return Err("Dependência da variante ANR ausente ou divergente");
        }
        Ok((recipe, root))
    }

    fn check_local_anr(&self, entry: &VersionEntry) -> Option<Result<(), &'static str>> {
        let fork = entry.forks.as_ref()?;
        let local = fork.anr_local.as_ref()?;
        let bin = fork.instancia.join("bin");
        let name = &local.binario;
        if !fork.repo.eq_ignore_ascii_case("ka1qux/clancy-larp")
            || local.base_commit != entry.commit
            || !local.base_sha256.eq_ignore_ascii_case(&entry.sha256)
            || name.eq_ignore_ascii_case(&fork.binario)
            || name != "clancy-anr.exe"
            || Path::new(&entry.exe) != bin.join(&fork.binario)
        {
            return Some(Err("Variante ANR vinculada a outra build ou com metadados inválidos"));
        }

        let verify = |path: &Path, expected: &str| {
            expected.len() == 64 && expected.bytes().all(|byte| byte.is_ascii_hexdigit())
                && check_no_reparse(path).is_ok()
                && hash_file(path).is_ok_and(|hash| hash.eq_ignore_ascii_case(expected))
        };
        if !verify(&bin.join(name), &local.sha256) {
            return Some(Err("Executável da variante ANR ausente ou divergente"));
        }
        let apex = self.launcher_root.join("sdk/apex/FG-V.B20/dlssg/nvngx_dlssg.dll");
        if !verify(&apex, &local.dll_sha256) {
            return Some(Err("DLL da Apex ausente ou divergente"));
        }
        Some(Ok(()))
    }

    pub fn system_state(&self) -> SystemState {
        let processes = (self.process_probe)();

        let master_path = self
            .evidence_dir
            .join("manifesto-do-joao")
            .join(MANIFEST_FILE);
        let master_hdr = read_manifest_header(&master_path);
        let active_hdr = crate::core::manifest::find_blobs_dir(&self.instance_dir.join("cache"))
            .ok()
            .flatten()
            .and_then(|d| read_manifest_header(&d.join(MANIFEST_FILE)));

        let active_matches_master = master_hdr.as_ref().map(|m| {
            active_hdr
                .as_ref()
                .is_some_and(|a| a.sha256.eq_ignore_ascii_case(&m.sha256))
        });

        let drive = wide(OsStr::new(r"C:\"));
        let mut free: u64 = 0;
        let ok = unsafe {
            GetDiskFreeSpaceExW(
                drive.as_ptr(),
                &mut free,
                std::ptr::null_mut(),
                std::ptr::null_mut(),
            )
        };

        let pause_path = self.queue_dir.join("pausa-fila.txt");
        let lock_path = self.queue_dir.join("lock-pesado.txt");
        let queue_pause_text = fs::read_to_string(&pause_path)
            .ok()
            .map(|s| s.trim().to_owned());
        let heavy_lock_text = fs::read_to_string(&lock_path)
            .ok()
            .map(|s| s.trim().to_owned());

        let save_file_count = count_files_recursive(&self.save_dir);
        let settings_ini_sha = hash_file(&self.ini_path).unwrap_or_default();
        let settings_ini_mtime = fs::metadata(&self.ini_path)
            .and_then(|m| m.modified())
            .ok()
            .map(|t| DateTime::<Local>::from(t).format("%d/%m/%Y · %H:%M").to_string())
            .unwrap_or_default();

        SystemState {
            disk_free_gb: (ok != 0).then_some(free as f64 / 1_073_741_824.0),
            queue_paused: pause_path.exists(),
            queue_pause_text,
            heavy_locked: lock_path.exists(),
            heavy_lock_text,
            archive_locked: self.queue_dir.join("lock-arquivamento.txt").exists(),
            master_manifest_sha: master_hdr.as_ref().map(|h| h.sha256.clone()),
            master_manifest_identity: master_hdr.as_ref().map(|h| h.identity.clone()),
            master_manifest_entries: master_hdr.as_ref().map(|h| h.entries),
            active_matches_master,
            game_dir_alert: self.evidence_dir.join("ALERTA-PASTA-DO-JOGO.txt").exists(),
            env_approved: self.evidence_dir.join("validacao-liberada.json").is_file(),
            save_file_count,
            settings_ini_sha,
            settings_ini_mtime,
            ..processes
        }
    }

    pub fn read_profiles(&self) -> Res<Vec<SavedProfile>> {
        if !self.profiles_path.exists() {
            return Ok(Vec::new());
        }
        let v: Value = json_read(&self.profiles_path)?;
        let list = match v {
            Value::Array(arr) => arr,
            other => vec![other],
        };
        list.into_iter()
            .map(|v| {
                let mut profile = serde_json::from_value(v).map_err(msg)?;
                migrate_fg_profile(&mut profile, &self.launcher_root, &self.instance_dir);
                Ok(profile)
            })
            .collect()
    }

    pub fn list_save_backups(&self) -> Vec<SaveBackupInfo> {
        let dir = self.evidence_dir.join("saves-backup");
        let Ok(rd) = fs::read_dir(&dir) else {
            return Vec::new();
        };
        let mut out: Vec<(std::time::SystemTime, SaveBackupInfo)> = Vec::new();
        for entry in rd.flatten() {
            if entry.file_type().ok().is_some_and(|t| t.is_dir()) {
                let path = entry.path();
                let mtime = fs::metadata(&path)
                    .and_then(|m| m.modified())
                    .unwrap_or(UNIX_EPOCH);
                let (file_count, total_bytes) = dir_stats(&path);
                out.push((
                    mtime,
                    SaveBackupInfo {
                        name: entry.file_name().to_string_lossy().into_owned(),
                        path,
                        modified_display: DateTime::<Local>::from(mtime)
                            .format("%d/%m/%Y · %H:%M:%S")
                            .to_string(),
                        file_count,
                        total_bytes,
                    },
                ));
            }
        }
        out.sort_by_key(|(t, _)| std::cmp::Reverse(*t));
        out.into_iter().map(|(_, b)| b).collect()
    }

    fn discover_binaries(&self, catalog_exes: &HashSet<String>) -> Vec<DiscoveredBinary> {
        let Ok(rd) = fs::read_dir(&self.instance_dir) else {
            return Vec::new();
        };
        let mut list = Vec::new();
        for entry in rd.flatten() {
            if entry.file_type().ok().is_some_and(|t| t.is_dir()) {
                let name = entry.file_name().to_string_lossy().into_owned();
                if name == "bin" || name.starts_with("bin-") {
                    let exe = entry.path().join("larp.exe");
                    if exe.is_file() {
                        let in_catalog = catalog_exes
                            .contains(&exe.to_string_lossy().to_ascii_lowercase());
                        list.push(DiscoveredBinary {
                            folder: name,
                            sha256: None, // Calculado sob demanda para manter startup instantâneo
                            path: exe,
                            in_catalog,
                        });
                    }
                }
            }
        }
        list.sort_by(|a, b| a.folder.cmp(&b.folder));
        list
    }

    pub fn settings_path(&self, version: &VersionStatus) -> Res<PathBuf> {
        if version.entry.is_sant_vi_next() {
            let data = self.sant_vi_root.join(r"forks\sant-vi-next\data");
            if !matches!(version.dispatch, LaunchDispatch::CandidateScript { .. })
                || !version.effective_env.get("LARP_DATA_DIR").is_some_and(|path|
                    Path::new(path).as_os_str().eq_ignore_ascii_case(data.as_os_str()))
            {
                return Err("Script ou diretório de dados da Next divergente.".into());
            }
            let path = data.join(r"7952987A\settings.ini");
            check_no_reparse(&path)?;
            return Ok(path);
        }
        if let Some(fork) = &version.entry.forks {
            let root = self.sant_vi_root.join("forks");
            if !fork.instancia.parent().is_some_and(|parent| {
                parent.as_os_str().eq_ignore_ascii_case(root.as_os_str())
            }) {
                return Err("Instância fora da pasta de forks.".into());
            }
            let path = fork.instancia.join(r"data\7952987A\settings.ini");
            check_no_reparse(&path)?;
            return Ok(path);
        }
        if !version.entry.is_candidate() {
            return Ok(self.ini_path.clone());
        }
        if !matches!(&version.dispatch, LaunchDispatch::CandidateScript { .. }) {
            return Err("Script ou JSON da candidata indisponível.".into());
        }
        let data = version.effective_env.get("LARP_DATA_DIR").map(Path::new)
            .ok_or("Candidata sem LARP_DATA_DIR.")?;
        if !data.is_absolute() || data.to_string_lossy().eq_ignore_ascii_case(&self.save_dir.to_string_lossy()) {
            return Err("A candidata precisa de um diretório de dados isolado.".into());
        }
        let path = data.join(r"7952987A\settings.ini");
        check_no_reparse(&path)?;
        Ok(path)
    }

    pub fn save_changes(
        &self,
        version: &VersionStatus,
        ini_edit: Option<(&Values, &str)>,
        runtime_edit: Option<&RuntimeConfig>,
        profile_edit: Option<(&Values, &Values)>,
        expected_catalog_sha: &str,
    ) -> Res<PathBuf> {
        let _lock = QueueLock::acquire(&self.queue_dir)?;
        let processes = (self.process_probe)();
        if !processes.heavy_processes.is_empty() || processes.runtime_running {
            return Err("Há runtime ou outro processo pesado em execução.".into());
        }

        let raw = fs::read(&self.catalog_path).map_err(msg)?;
        if digest(&raw) != expected_catalog_sha {
            return Err("versoes.json mudou no disco. Recarregue antes de salvar.".into());
        }
        let mut edits = Vec::new();
        if let LaunchDispatch::CandidateScript { config, .. } = &version.dispatch
            && !version.entry.is_sant_vi_next()
        {
            let actual: Value = json_bytes(&fs::read(config).map_err(msg)?)?;
            if actual["ambiente"]["LARP_DATA_DIR"].as_str()
                != version.effective_env.get("LARP_DATA_DIR").map(String::as_str)
            {
                return Err("O diretório de dados diverge do JSON da candidata.".into());
            }
        }
        if let Some((changes, expected_sha)) = ini_edit {
            let path = self.settings_path(version)?;
            let current = IniFile::load(&path)?;
            if current.sha256 != expected_sha {
                return Err("settings.ini mudou no disco. Recarregue antes de salvar.".into());
            }
            let matrix = super::capabilities::Matrix::load(&self.launcher_root);
            let build = matrix.build(&version.entry.commit);
            let next = if version.entry.is_sant_vi_next() {
                let mut values = current.values.clone();
                values.extend(changes.clone());
                super::next::validate(build, &version.entry.exe, &values)?;
                // Explicitar também os padrões faltantes em INIs anteriores à Next.
                let mut explicit = changes.clone();
                for &(key, fallback) in super::next::CONTROLS {
                    if values.get(key).is_none_or(|value| value == "default") {
                        explicit.insert(key.into(), fallback.into());
                    }
                }
                current.apply_build_changes(&explicit, build)?
            } else {
                current.apply_build_changes(changes, build)?
            };
            edits.push(PendingEdit {
                path,
                expected_sha: Some(current.sha256),
                next_bytes: next,
            });
        }

        if let Some((before, next)) = profile_edit {
            let path = self.launcher_root.join("perfil-do-joao.json");
            let expected_sha = match fs::read(&path) {
                Ok(bytes) if json_bytes::<Values>(&bytes)? == *before => Some(digest(&bytes)),
                Ok(_) => return Err("O perfil geral mudou no disco. Reabra antes de salvar.".into()),
                Err(e) if e.kind() == std::io::ErrorKind::NotFound => None,
                Err(e) => return Err(msg(e)),
            };
            edits.push(PendingEdit { path, expected_sha, next_bytes: serde_json::to_vec_pretty(next).map_err(msg)? });
        }
        if let Some(config) = runtime_edit {
            self.validate_runtime_config(config, version.entry.is_sant_vi_next())?;
            let entry = &version.entry;
            if entry.id == NATIVE_FG_ID
                && (config.fg_nativo.is_none() || config.cache != entry.cache
                    || config.budget == "default" || config.console != "series-x")
            {
                return Err("FG nativo usa Series X, orçamento explícito e cache compartilhado.".into());
            }
            if entry.id != NATIVE_FG_ID && config.fg_nativo.is_some() {
                return Err("O modo FG nativo requer a build FG nativo.".into());
            }
            if entry.forks.is_some()
                && (config.cache != entry.cache
                    || config.vars != entry.ambiente
                    || config.official_budget
                    || config.official_fps
                    || config.budget.parse::<u32>().is_ok_and(|budget| budget > 1_048_576))
            {
                return Err("O fork aceita console e orçamento próprios. Os diretórios são definidos pela instância.".into());
            }
            if config.vars.get("LARP_DATA_DIR") != entry.ambiente.get("LARP_DATA_DIR") {
                return Err("LARP_DATA_DIR é definido pelo procedimento da versão.".into());
            }
            let mut rows: Vec<Value> = json_bytes(&raw)?;
            let row = rows
                .iter_mut()
                .find(|v| v["id"] == entry.id.as_str())
                .ok_or("Versão ausente do catálogo.")?;
            let old: VersionEntry = serde_json::from_value(row.clone()).map_err(msg)?;
            let saved = old.runtime_config();
            if entry.is_sant_vi_next() {
                super::next::validate_runtime(&saved, config)?;
            }

            let mut next = serde_json::to_value(config).map_err(msg)?;
            if let Ok(budget_num) = config.budget.parse::<u32>() {
                next["streamBudget"] = Value::from(budget_num);
            }
            for (k, v) in next.as_object().unwrap() {
                row[k] = v.clone();
            }
            let obj = row.as_object_mut().ok_or("Entrada inválida no catálogo.")?;
            if config.cache.is_empty() {
                obj.remove("LARP_CACHE_DIR");
            }
            if saved.vars != config.vars
                || saved.cache != config.cache
                || saved.official_fps != config.official_fps
            {
                obj.remove("manifestoIdentidade");
            }
            // Next's build.json is an immutable inventory, not a launcher recipe.
            if entry.is_candidate() && !entry.is_sant_vi_next() {
                self.settings_path(version)?;
                let LaunchDispatch::CandidateScript { config: path, .. } = &version.dispatch else {
                    return Err("Script ou JSON da candidata indisponível.".into());
                };
                let raw_config = fs::read(path).map_err(msg)?;
                let mut candidate: Value = json_bytes(&raw_config)?;
                if candidate["exe"].as_str() != Some(entry.exe.as_str())
                    || !candidate["sha256"].as_str().is_some_and(|sha| sha.eq_ignore_ascii_case(&entry.sha256))
                {
                    return Err("Executável ou SHA diverge do JSON da candidata.".into());
                }
                if config.vars.keys().any(|key| !key.starts_with("LARP_")) {
                    return Err("O procedimento da candidata aceita apenas variáveis LARP_*.".into());
                }
                if config.official_budget || config.official_fps {
                    return Err("O script da candidata usa pool e FPS próprios. Selecione valores explícitos.".into());
                }
                if entry.id == "b1-candidata"
                    && !config.cache.is_empty()
                    && !config.cache.eq_ignore_ascii_case(&self.cnf_root.join("cache-tr").to_string_lossy())
                {
                    return Err("O procedimento da B1 admite apenas cache-tr como cache privado.".into());
                }
                if config.budget.parse::<u32>().is_ok_and(|budget| budget > 1_048_576) {
                    return Err("Pool acima do máximo aceito pela candidata.".into());
                }
                if candidate["ambiente"] != row["ambiente"] || candidate["LARP_CACHE_DIR"].as_str().unwrap_or("") != config.cache {
                    candidate["manifestoIdentidade"] = Value::Null;
                }
                candidate["ambiente"] = row["ambiente"].clone();
                candidate["LARP_CACHE_DIR"] = Value::from(config.cache.as_str());
                candidate["streamBudget"] = row["streamBudget"].clone();
                if entry.id == NATIVE_FG_ID {
                    candidate["fgNativo"] = row["fgNativo"].clone();
                }
                edits.push(PendingEdit {
                    path: path.clone(),
                    expected_sha: Some(digest(&raw_config)),
                    next_bytes: serde_json::to_vec_pretty(&candidate).map_err(msg)?,
                });
            }
            edits.push(PendingEdit {
                path: self.catalog_path.clone(),
                expected_sha: Some(expected_catalog_sha.to_owned()),
                next_bytes: serde_json::to_vec_pretty(&rows).map_err(msg)?,
            });
        }

        commit_atomic_with_backup(&self.launcher_root, edits)
    }

    pub fn save_profile(&self, mut profile: SavedProfile) -> Res<PathBuf> {
        migrate_fg_profile(&mut profile, &self.launcher_root, &self.instance_dir);
        profile.nome = profile.nome.trim().to_owned();
        if profile.nome.is_empty()
            || profile.nome.chars().count() > 80
            || profile.nome.chars().any(char::is_control)
        {
            return Err("Informe um nome de perfil entre 1 e 80 caracteres.".into());
        }
        self.validate_runtime_config(&profile.runtime, profile.versao == "sant-vi-next")?;
        let _lock = QueueLock::acquire(&self.queue_dir)?;
        let expected = if self.profiles_path.exists() {
            Some(hash_file(&self.profiles_path)?)
        } else {
            None
        };
        let mut all = self.read_profiles()?;
        all.retain(|p| p.nome.to_lowercase() != profile.nome.to_lowercase());
        all.push(profile);
        all.sort_by_key(|p| p.nome.to_lowercase());
        commit_atomic_with_backup(
            &self.launcher_root,
            vec![PendingEdit {
                path: self.profiles_path.clone(),
                expected_sha: expected,
                next_bytes: serde_json::to_vec_pretty(&all).map_err(msg)?,
            }],
        )
    }

    pub fn delete_profile(&self, name: &str) -> Res<PathBuf> {
        let _lock = QueueLock::acquire(&self.queue_dir)?;
        let expected = hash_file(&self.profiles_path)?;
        let mut all = self.read_profiles()?;
        let before = all.len();
        all.retain(|p| p.nome.to_lowercase() != name.to_lowercase());
        if all.len() == before {
            return Err("Perfil não encontrado.".into());
        }
        commit_atomic_with_backup(
            &self.launcher_root,
            vec![PendingEdit {
                path: self.profiles_path.clone(),
                expected_sha: Some(expected),
                next_bytes: serde_json::to_vec_pretty(&all).map_err(msg)?,
            }],
        )
    }

    fn validate_runtime_config(&self, c: &RuntimeConfig, next: bool) -> Res<()> {
        if !matches!(c.console.as_str(), "series-s" | "series-x") {
            return Err("Console inválido (use series-s ou series-x).".into());
        }
        if c.budget != "default"
            && !(c.budget.len() <= 7
                && !c.budget.starts_with('0')
                && !c.budget.is_empty()
                && c.budget.bytes().all(|b| b.is_ascii_digit()))
        {
            return Err("Pool deve ser um inteiro positivo em MiB ou «default».".into());
        }
        if !c.cache.is_empty() {
            let path = Path::new(&c.cache);
            let key = path.to_string_lossy().trim_end_matches('\\').to_lowercase();
            let save = self.save_dir.to_string_lossy().to_lowercase();
            if !path.is_absolute()
                || path.parent().is_none()
                || key == save
                || key.starts_with(&format!("{save}\\"))
                || save.starts_with(&format!("{key}\\"))
            {
                return Err("LARP_CACHE_DIR deve ser absoluto e separado da pasta de saves.".into());
            }
            check_no_reparse(path)?;
        }
        for (key, val) in &c.vars {
            let reserved = matches!(
                key.as_str(),
                "LARP_CACHE_DIR"
                    | "LARP_PRELOAD"
                    | "LARP_RESOLUTION"
                    | "LARP_NATIVE_OUTPUT"
                    | "LARP_NATIVE_SIZE"
                    | "LARP_UPSCALER"
                    | "LARP_UPSCALER_SCALE"
                    | "LARP_UPSCALER_MODE"
                    | "LARP_FRAME_GENERATION"
                    | "LARP_FRAME_GENERATOR"
            ) || (key.starts_with("LARP_PRELOAD_") && !(next && key == "LARP_PRELOAD_NO_DEPTH"));
            if reserved
                || (c.fg_nativo.is_some() && NATIVE_FG_MODE_VARS.contains(&key.as_str()))
                || !valid_env_var(key)
                || val.trim().is_empty()
                || val.contains(['\r', '\n', '\0'])
            {
                return Err(format!("Variável inválida ou reservada: {key}."));
            }
        }
        Ok(())
    }

    pub fn open_folder(&self, path: &Path) -> Res<()> {
        if !path.exists() {
            return Err(format!("Pasta não encontrada: {}", path.display()));
        }
        Command::new("explorer.exe")
            .arg(path)
            .spawn()
            .map(|_| ())
            .map_err(msg)
    }

    pub fn load_last_play(&self) -> Option<LastPlay> {
        let p = self.launcher_root.join("ultima-partida.json");
        check_no_reparse(&p).ok()?;
        json_bytes(&fs::read(p).ok()?).ok()
    }

    pub fn save_last_play(&self, last: &LastPlay) -> Res<()> {
        let path = self.launcher_root.join("ultima-partida.json");
        atomic_replace(&path, &serde_json::to_vec_pretty(last).map_err(msg)?)
    }

    pub fn load_joao_profile(&self) -> Res<Option<Values>> {
        let path = self.launcher_root.join("perfil-do-joao.json");
        check_no_reparse(&path)?;
        match fs::read(path) {
            Ok(raw) => json_bytes(&raw).map(Some),
            Err(error) if error.kind() == std::io::ErrorKind::NotFound => Ok(None),
            Err(error) => Err(msg(error)),
        }
    }

    pub fn save_joao_profile(&self, values: &Values) -> Res<()> {
        let path = self.launcher_root.join("perfil-do-joao.json");
        atomic_replace(&path, &serde_json::to_vec_pretty(values).map_err(msg)?)
    }

    pub fn load_ui_prefs(&self) -> UiPreferences {
        let p = self.launcher_root.join("preferencias.json");
        fs::read(&p)
            .ok()
            .and_then(|b| json_bytes::<UiPreferences>(&b).ok())
            .unwrap_or_default()
    }

    pub fn save_ui_prefs(&self, prefs: &UiPreferences) -> Res<()> {
        let p = self.launcher_root.join("preferencias.json");
        let bytes = serde_json::to_vec_pretty(prefs).map_err(msg)?;
        atomic_replace(&p, &bytes)
    }

    /// Executa o procedimento exato via PowerShell 7:
    /// - Para `Ciclo1Script`: usa `CNF-v1.2.4\ferramentas\jogar-ciclo1.ps1` SEM editá-lo!
    /// - Para `CandidateScript`: usa o script e JSON próprios da candidata!
    /// - Para `CatalogScript` ou `Backup`: usa `Lancador\jogar-versao.ps1`!
    pub(crate) fn job_command(
        &self,
        version: &VersionStatus,
        console: &str,
        mode: LaunchMode,
        intel_xefg: Option<u8>,
        intel_xess: bool,
        save_choice: Option<SaveChoice>,
    ) -> Res<(Command, String)> {
        let next = version.entry.is_sant_vi_next();
        let (next_save, next_mods) = match (next, save_choice) {
            (true, Some(SaveChoice::Next(profile, mods))) => (profile, mods),
            (true, Some(_)) | (false, Some(SaveChoice::Next(..))) =>
                return Err("Perfil de save incompatível com a versão.".into()),
            _ => (NextSave::default(), NextMods::default()),
        };
        if mode == LaunchMode::Restore70 && (!next || next_save != NextSave::Test70) {
            return Err("A restauração exige o Save 70% da Next.".into());
        }
        if next {
            if intel_xess || intel_xefg.is_some() || version.entry.fg_nativo.is_some()
                || mode == LaunchMode::Preload || !matches!(console, "series-s" | "series-x")
                || !matches!(&version.dispatch, LaunchDispatch::CandidateScript { script, .. }
                    if script.as_os_str().eq_ignore_ascii_case(self.launcher_root.join("jogar-sant-vi-next.ps1").as_os_str()))
            {
                return Err("Escolha Series S ou X e use as opções da própria Next.".into());
            }
            if matches!(mode, LaunchMode::Play | LaunchMode::DryRun) {
                let ini = IniFile::load(&self.settings_path(version)?)?;
                let matrix = super::capabilities::Matrix::load(&self.launcher_root);
                super::next::validate(matrix.build(&version.entry.commit), &version.entry.exe, &ini.values)?;
            }
        }
        let isolated_save = match save_choice {
            Some(SaveChoice::ForkCurrent) => Some("atual"),
            Some(SaveChoice::Fork70) => Some("70"),
            _ => None,
        };
        if isolated_save.is_some()
            && (!matches!(mode, LaunchMode::Play | LaunchMode::DryRun)
                || !matches!(version.dispatch, LaunchDispatch::ForkScript)
                || version.entry.fg_nativo.is_some())
        {
            return Err("O save isolado exige um fork com o gerador padrão. A partida foi cancelada.".into());
        }
        if let Some(factor) = intel_xefg
            && (!(2..=XEFG_MAX_FACTOR).contains(&factor) || !matches!(mode, LaunchMode::Play | LaunchMode::DryRun))
        {
            return Err("Intel XeFG aceita 2× neste adaptador, em partida ou modo seco".into());
        }
        if intel_xess && !matches!(mode, LaunchMode::Play | LaunchMode::DryRun) {
            return Err("Intel XeSS-SR exige partida ou modo seco.".into());
        }
        let plays_or_preloads = matches!(mode, LaunchMode::Play | LaunchMode::DryRun | LaunchMode::Preload);
        let separate_anr = has_separate_anr_recipe(&version.entry.id)
            && version.entry.fg_nativo == Some(NativeFg::Anr)
            && plays_or_preloads;
        if separate_anr {
            if console != "series-x" {
                return Err("ANR local exige o console Series X".into());
            }
            self.check_anr_recipe(&version.entry)?;
        }
        let fork_anr = matches!(version.dispatch, LaunchDispatch::ForkScript)
            && plays_or_preloads
            && version.entry.fg_nativo == Some(NativeFg::Anr);
        if fork_anr && !separate_anr {
            self.check_local_anr(&version.entry)
                .ok_or("Variante ANR local ausente")??;
        }
        let pwsh = resolve_pwsh();
        let mut cmd = Command::new(&pwsh);
        cmd.creation_flags(CREATE_NO_WINDOW)
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::piped())
            .args(["-NoProfile", "-ExecutionPolicy", "Bypass", "-File"])
            .arg(self.launcher_root.join("executar-procedimento.ps1"))
            .arg("-Script");

        let mut command_preview: String;

        if next {
            let LaunchDispatch::CandidateScript { script, config } = &version.dispatch else { unreachable!() };
            cmd.current_dir(&self.launcher_root)
                .arg(script).arg("-Config").arg(config)
                .args(["-Console", console, "-PerfilSave", next_save.key()]);
            command_preview = format!(
                "pwsh -NoProfile -File \"{}\" -Config \"{}\" -Console {console} -PerfilSave {}",
                script.display(), config.display(), next_save.key()
            );
            if matches!(mode, LaunchMode::Play | LaunchMode::DryRun) {
                cmd.args(["-ModoMods", next_mods.key()]);
                command_preview.push_str(&format!(" -ModoMods {}", next_mods.key()));
            }
            if mode == LaunchMode::DryRun {
                cmd.arg("-Seco");
                command_preview.push_str(" -Seco");
            } else {
                cmd.args(["-Modo", mode.raw()]);
                command_preview.push_str(&format!(" -Modo {}", mode.raw()));
            }
        } else if matches!(version.dispatch, LaunchDispatch::ForkScript) {
            let script = self.launcher_root.join("jogar-fork.ps1");
            cmd.current_dir(&self.launcher_root)

                .arg(&script)
                .args(["-Versao", &version.entry.id, "-Modo", mode.raw(), "-Console", console]);
            command_preview = format!(
                "pwsh -NoProfile -File \"{}\" -Versao {} -Modo {} -Console {console}",
                script.display(), version.entry.id, mode.raw()
            );
            if let Some(seed) = isolated_save {
                cmd.args(["-SaveIsolado", seed]);
                command_preview.push_str(&format!(" -SaveIsolado {seed}"));
            }
            if fork_anr {
                cmd.args(["-FgNativo", "anr"]);
                command_preview.push_str(" -FgNativo anr");
            }
        } else if intel_xefg.is_some() || intel_xess {
            let script = self.launcher_root.join("jogar-versao.ps1");
            cmd.current_dir(&self.launcher_root).arg(&script)
                .args(["-Versao", &version.entry.id, "-Modo", mode.raw(), "-Console", console]);
            command_preview = format!(
                "pwsh -NoProfile -File \"{}\" -Versao {} -Modo {} -Console {console}",
                script.display(), version.entry.id, mode.raw()
            );
        } else if separate_anr {
            let script = self.launcher_root.join("jogar-versao.ps1");
            cmd.current_dir(&self.launcher_root).arg(&script)
                .args(["-Versao", &version.entry.id, "-Modo", mode.raw(), "-Console", console, "-FgNativo", "anr"]);
            command_preview = format!(
                "pwsh -NoProfile -File \"{}\" -Versao {} -Modo {} -Console {console} -FgNativo anr",
                script.display(), version.entry.id, mode.raw()
            );
        } else if mode == LaunchMode::Backup {
            cmd.current_dir(&self.launcher_root)

                .arg(self.launcher_root.join("jogar-versao.ps1"))
                .args(["-Versao", &version.entry.id, "-Modo", "backup"]);
            command_preview = format!(
                "pwsh -NoProfile -File jogar-versao.ps1 -Versao {} -Modo backup",
                version.entry.id
            );
        } else {
            match &version.dispatch {
                LaunchDispatch::Ciclo1Script { script, .. } => {
                    cmd.current_dir(script.parent().unwrap_or(&self.cnf_root))

                        .arg(script)
                        .args(["-Console", console]);
                    match mode {
                        LaunchMode::DryRun => {
                            cmd.arg("-Seco");
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Console {console} -Seco",
                                script.display()
                            );
                        }
                        LaunchMode::Preload => {
                            cmd.args(["-Modo", "preload"]);
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Console {console} -Modo preload",
                                script.display()
                            );
                        }
                        LaunchMode::Play => {
                            cmd.args(["-Modo", "partida"]);
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Console {console} -Modo partida",
                                script.display()
                            );
                        }
                        LaunchMode::Backup | LaunchMode::Restore70 => unreachable!(),
                    }
                }
                LaunchDispatch::CandidateScript { script, config } => {
                    cmd.current_dir(script.parent().unwrap_or(&self.cnf_root))

                        .arg(script)
                        .arg("-Config")
                        .arg(config)
                        .args(["-Console", console]);
                    match mode {
                        LaunchMode::DryRun => {
                            cmd.arg("-Seco");
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Config \"{}\" -Console {console} -Seco",
                                script.display(),
                                config.display()
                            );
                        }
                        LaunchMode::Preload => {
                            cmd.args(["-Modo", "preload"]);
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Config \"{}\" -Console {console} -Modo preload",
                                script.display(),
                                config.display()
                            );
                        }
                        LaunchMode::Play => {
                            cmd.args(["-Modo", "partida"]);
                            command_preview = format!(
                                "pwsh -NoProfile -File \"{}\" -Config \"{}\" -Console {console} -Modo partida",
                                script.display(),
                                config.display()
                            );
                        }
                        LaunchMode::Backup | LaunchMode::Restore70 => unreachable!(),
                    }
                    if let Some(native) = version.entry.fg_nativo {
                        cmd.args(["-FgNativo", native.key()]);
                        command_preview.push_str(&format!(" -FgNativo {}", native.key()));
                    }
                }
                LaunchDispatch::ForkScript => unreachable!(),
                LaunchDispatch::CatalogScript { .. } => {
                    cmd.current_dir(&self.launcher_root)

                        .arg(self.launcher_root.join("jogar-versao.ps1"))
                        .args([
                            "-Versao",
                            &version.entry.id,
                            "-Modo",
                            mode.raw(),
                            "-Console",
                            console,
                        ]);
                    command_preview = format!(
                        "pwsh -NoProfile -File jogar-versao.ps1 -Versao {} -Modo {} -Console {console}",
                        version.entry.id,
                        mode.raw()
                    );
                }
            }
        }

        if intel_xess {
            cmd.arg("-IntelXeSS");
            command_preview.push_str(" -IntelXeSS");
        }
        if let Some(factor) = intel_xefg {
            cmd.arg("-IntelXeFG").arg(factor.to_string());
            command_preview.push_str(&format!(" -IntelXeFG {factor}"));
        }
        Ok((cmd, command_preview))
    }

    pub fn launch_job(
        &self,
        version: &VersionStatus,
        console: &str,
        mode: LaunchMode,
        intel_xefg: Option<u8>,
        intel_xess: bool,
        save_choice: Option<SaveChoice>,
        tx: Sender<JobEvent>,
    ) -> Res<String> {
        let (mut cmd, command_preview) = self.job_command(version, console, mode, intel_xefg, intel_xess, save_choice)?;
        let logs = self.launcher_root.join("atividade");
        check_no_reparse(&logs)?;
        fs::create_dir_all(&logs).map_err(msg)?;

        let prefix = format!("nativo-{}-{}-{}", unique_stamp(), version.entry.id, mode.raw());
        let out_file = open_new(&logs.join(format!("{prefix}.log")))?;
        let err_file = open_new(&logs.join(format!("{prefix}.err")))?;

        let mut child = cmd.spawn().map_err(msg)?;
        let stdout = child.stdout.take().ok_or("stdout indisponível.")?;
        let stderr = child.stderr.take().ok_or("stderr indisponível.")?;

        std::thread::spawn(move || {
            let tx_a = tx.clone();
            let tx_b = tx.clone();
            let a = std::thread::spawn(move || forward_stream(stdout, out_file, tx_a, false));
            let b = std::thread::spawn(move || forward_stream(stderr, err_file, tx_b, true));
            let exit = child.wait().map(|s| s.code().unwrap_or(1)).map_err(msg);
            let _ = a.join();
            let _ = b.join();
            let _ = tx.send(JobEvent::Done(exit));
        });

        Ok(command_preview)
    }
}

fn migrate_fg_profile(profile: &mut SavedProfile, launcher_root: &Path, instance_dir: &Path) {
    let (old_dir, legacy_mode) = match profile.versao.as_str() {
        "fg-anr" => ("fg-anr", Some(NativeFg::Anr)),
        "fg-uniforme" => ("fg-uniforme", Some(NativeFg::Uniforme)),
        NATIVE_FG_ID => ("fg-anr", None),
        "fg-streamline" => ("fg-streamline", None),
        _ => return,
    };
    let old = launcher_root.join("fg").join(old_dir);
    let cfg = &mut profile.runtime;
    if Path::new(&cfg.cache).as_os_str().eq_ignore_ascii_case(old.join("cache").as_os_str()) {
        cfg.cache = instance_dir.join("cache").to_string_lossy().into_owned();
    }
    let Some(mode) = legacy_mode else { return };
    let shared = launcher_root.join("fg").join("fg-anr");
    if let Some(data) = cfg.vars.get_mut("LARP_DATA_DIR")
        && Path::new(data.as_str()).as_os_str().eq_ignore_ascii_case(old.join("data").as_os_str())
    {
        *data = shared.join("data").to_string_lossy().into_owned();
    }
    for key in NATIVE_FG_MODE_VARS {
        cfg.vars.remove(key);
    }
    cfg.fg_nativo = Some(mode);
    profile.versao = NATIVE_FG_ID.into();
}

fn fork_cache_warmed(entry: &VersionEntry, cache: &Path, log_dir: &Path) -> bool {
    let receipt = cache.join("preload-concluido.sha256");
    let shaders = cache.join("shaders");
    let has_shaders = check_no_reparse(&shaders).is_ok()
        && fs::read_dir(&shaders).is_ok_and(|mut entries| entries.any(|item| item.is_ok()));
    if !has_shaders && entry.forks.as_ref().is_some_and(|fork| fork.preload_offline) {
        return false;
    }
    if check_no_reparse(&receipt).is_ok()
        && fs::read_to_string(&receipt).is_ok_and(|sha| sha.trim().eq_ignore_ascii_case(&entry.sha256))
    {
        return true;
    }
    if !has_shaders || cache.join("preload-limpo").exists()
        || !entry.forks.as_ref().is_some_and(|fork| fork.preload_offline)
    {
        return false;
    }

    // Os aquecimentos offline anteriores ao registro em disco já deixaram confirmação no log.
    let suffix = format!("-{}-preload.log", entry.id);
    fs::read_dir(log_dir).into_iter().flatten().filter_map(Result::ok).any(|file| {
        let name = file.file_name();
        let name = name.to_string_lossy();
        if !name.starts_with("nativo-") || !name.ends_with(&suffix) {
            return false;
        }
        let path = file.path();
        check_no_reparse(&path).is_ok() && fs::read_to_string(path).is_ok_and(|log| {
            log.lines().any(|line| {
                line.strip_prefix("cache_dir").is_some_and(|dir| Path::new(dir.trim()) == shaders)
            }) && log.lines().any(|line| line.starts_with("prepared "))
                && log.lines().any(|line| line.starts_with("[etapa:jogar|ok]"))
        })
    })
}

fn forward_stream(stream: impl Read, mut log: File, tx: Sender<JobEvent>, stderr: bool) {
    let mut reader = BufReader::new(stream);
    let mut buf = Vec::new();
    loop {
        buf.clear();
        match reader.read_until(b'\n', &mut buf) {
            Ok(n) if n > 0 => {
                let _ = log.write_all(&buf);
                let (line, level) = decode_line(&buf, stderr);
                let _ = tx.send(JobEvent::Line(line, level));
            }
            _ => break,
        }
    }
}

pub fn inspect_processes() -> SystemState {
    let mut state = SystemState::default();
    unsafe {
        let snapshot = CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0);
        if snapshot == INVALID_HANDLE_VALUE {
            state.heavy_processes.push("erro-snapshot".into());
            return state;
        }
        let mut p: PROCESSENTRY32W = std::mem::zeroed();
        p.dwSize = std::mem::size_of::<PROCESSENTRY32W>() as u32;
        let mut next = Process32FirstW(snapshot, &mut p);
        while next != 0 {
            let len = p
                .szExeFile
                .iter()
                .position(|c| *c == 0)
                .unwrap_or(p.szExeFile.len());
            let name = String::from_utf16_lossy(&p.szExeFile[..len]).to_ascii_lowercase();
            let is_rt = matches!(
                name.as_str(),
                "larp.exe" | "clancy.exe" | "clancy-anr.exe" | "vodka.exe" | "santvi.exe" | "leonida.exe" | "game_scarlett_master.exe"
                | "ciclo1-anr.exe" | "fork-vodka-v0-4-8-anr.exe" | "larpcity-v1-3-0-anr.exe"
                | "ciclo1-xefg.exe" | "fork-vodka-v0-4-8-xefg.exe" | "larpcity-v1-3-0-xefg.exe"
            ) || name.starts_with("sant-vi-ng");
            let is_heavy = is_rt
                || matches!(
                    name.as_str(),
                    "cargo.exe" | "rustc.exe" | "link.exe" | "cl.exe"
                );
            if is_rt {
                state.runtime_running = true;
            }
            if name == "rtss.exe" { state.rtss = true; }
            if super::tools::is_game(&name) {
                state.games.push((p.th32ProcessID, name.clone()));
            }
            if is_heavy && !state.heavy_processes.contains(&name) {
                state.heavy_processes.push(name);
            }
            next = Process32NextW(snapshot, &mut p);
        }
        CloseHandle(snapshot);
    }
    state
}

struct QueueLock {
    path: PathBuf,
    owner: String,
}

impl QueueLock {
    fn acquire(dir: &Path) -> Res<Self> {
        let path = dir.join("lock-pesado.txt");
        let owner = format!(
            "owner=lancador-configuracao pid={} desde {}\n",
            std::process::id(),
            Local::now().to_rfc3339()
        );
        let mut file =
            open_new(&path).map_err(|e| format!("Trava pesada em uso ou indisponível: {e}"))?;
        if let Err(e) = file.write_all(owner.as_bytes()) {
            drop(file);
            let _ = fs::remove_file(&path);
            return Err(msg(e));
        }
        Ok(Self { path, owner })
    }
}

impl Drop for QueueLock {
    fn drop(&mut self) {
        if fs::read_to_string(&self.path).is_ok_and(|v| v == self.owner) {
            let _ = fs::remove_file(&self.path);
        }
    }
}

struct PendingEdit {
    path: PathBuf,
    expected_sha: Option<String>,
    next_bytes: Vec<u8>,
}

fn commit_atomic_with_backup(launcher_root: &Path, edits: Vec<PendingEdit>) -> Res<PathBuf> {
    if edits.is_empty() {
        return Err("Nenhuma alteração pendente.".into());
    }
    let parent = launcher_root.join("backup-configuracoes");
    check_no_reparse(&parent)?;
    fs::create_dir_all(&parent).map_err(msg)?;
    let backup = parent.join(unique_stamp());
    fs::create_dir(&backup).map_err(msg)?;

    for edit in &edits {
        check_no_reparse(&edit.path)?;
        let before = if edit.path.exists() {
            Some(fs::read(&edit.path).map_err(msg)?)
        } else {
            None
        };
        if before.as_ref().map(|b| digest(b)) != edit.expected_sha {
            return Err(format!("{} mudou antes do backup.", edit.path.display()));
        }
        if let Some(bytes) = before {
            let dst = backup.join(edit.path.file_name().ok_or("Nome inválido.")?);
            fs::write(&dst, bytes).map_err(msg)?;
            if Some(hash_file(&dst)?) != edit.expected_sha {
                return Err("Cópia de segurança divergiu no SHA-256.".into());
            }
        }
    }

    let mut applied: Vec<&PendingEdit> = Vec::new();
    for edit in &edits {
        let res = (|| {
            let cur_sha = if edit.path.exists() {
                Some(hash_file(&edit.path)?)
            } else {
                None
            };
            if cur_sha != edit.expected_sha {
                return Err(format!("{} mudou antes de gravar.", edit.path.display()));
            }
            if cur_sha
                .as_ref()
                .is_some_and(|s| s == &digest(&edit.next_bytes))
            {
                return Ok(false);
            }
            atomic_replace(&edit.path, &edit.next_bytes).map_err(|err| {
                format!(
                    "Não foi possível salvar {}: {err}. Verifique permissões, somente leitura e bloqueios de antivírus ou sincronização.",
                    edit.path.display()
                )
            })?;
            Ok(true)
        })();
        match res {
            Ok(true) => applied.push(edit),
            Ok(false) => {}
            Err(err) => {
                for prev in applied.into_iter().rev() {
                    let restore = if prev.expected_sha.is_some() {
                        let old = backup.join(prev.path.file_name().ok_or("Nome inválido.")?);
                        fs::read(old)
                            .map_err(msg)
                            .and_then(|b| atomic_replace(&prev.path, &b))
                    } else {
                        fs::remove_file(&prev.path).map_err(msg)
                    };
                    if let Err(re) = restore {
                        return Err(format!(
                            "{err}. Falha na restauração: {re}. Backup em {}",
                            backup.display()
                        ));
                    }
                }
                return Err(err);
            }
        }
    }
    Ok(backup)
}

fn atomic_replace(path: &Path, bytes: &[u8]) -> Res<()> {
    check_no_reparse(path)?;
    let temp = path.with_extension(format!("{}.tmp", unique_stamp()));
    let res = (|| {
        let mut f = open_new(&temp)?;
        f.write_all(bytes).map_err(msg)?;
        f.sync_all().map_err(msg)?;
        drop(f);
        let dst = wide(path.as_os_str());
        let src = wide(temp.as_os_str());
        let ok = unsafe {
            if path.exists() {
                ReplaceFileW(
                    dst.as_ptr(),
                    src.as_ptr(),
                    std::ptr::null(),
                    0,
                    std::ptr::null_mut(),
                    std::ptr::null_mut(),
                )
            } else {
                MoveFileExW(src.as_ptr(), dst.as_ptr(), MOVEFILE_WRITE_THROUGH)
            }
        };
        if ok == 0 {
            return Err(msg(std::io::Error::last_os_error()));
        }
        Ok(())
    })();
    if res.is_err() {
        let _ = fs::remove_file(&temp);
    }
    res
}

fn count_files_recursive(dir: &Path) -> usize {
    let Ok(rd) = fs::read_dir(dir) else {
        return 0;
    };
    let mut n = 0;
    for e in rd.flatten() {
        if let Ok(ft) = e.file_type() {
            if ft.is_file() {
                n += 1;
            } else if ft.is_dir() {
                n += count_files_recursive(&e.path());
            }
        }
    }
    n
}

fn dir_stats(dir: &Path) -> (usize, u64) {
    let Ok(rd) = fs::read_dir(dir) else {
        return (0, 0);
    };
    let mut count = 0usize;
    let mut bytes = 0u64;
    for e in rd.flatten() {
        if let Ok(ft) = e.file_type() {
            if ft.is_file() {
                count += 1;
                bytes += e.metadata().map(|m| m.len()).unwrap_or(0);
            } else if ft.is_dir() {
                let (c, b) = dir_stats(&e.path());
                count += c;
                bytes += b;
            }
        }
    }
    (count, bytes)
}

pub fn hash_file(path: &Path) -> Res<String> {
    let mut f = File::open(path).map_err(msg)?;
    let mut h = Sha256::new();
    std::io::copy(&mut f, &mut h).map_err(msg)?;
    Ok(format!("{:X}", h.finalize()))
}

pub fn digest(bytes: &[u8]) -> String {
    format!("{:X}", Sha256::digest(bytes))
}

fn open_new(path: &Path) -> Res<File> {
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(path)
        .map_err(msg)
}

pub(crate) fn wide(s: &OsStr) -> Vec<u16> {
    s.encode_wide().chain([0]).collect()
}

fn json_read<T: serde::de::DeserializeOwned>(p: &Path) -> Res<T> {
    json_bytes(&fs::read(p).map_err(msg)?)
}

fn json_bytes<T: serde::de::DeserializeOwned>(b: &[u8]) -> Res<T> {
    serde_json::from_slice(b.strip_prefix(&[239, 187, 191]).unwrap_or(b)).map_err(msg)
}

pub fn valid_id(s: &str) -> bool {
    !s.is_empty()
        && !s.starts_with('-')
        && !s.ends_with('-')
        && !s.contains("--")
        && s.bytes()
            .all(|b| b == b'-' || b.is_ascii_lowercase() || b.is_ascii_digit())
}

pub fn valid_env_var(s: &str) -> bool {
    (s.starts_with("LARP_") && s.len() > 5 || s.starts_with("VKD3D_") && s.len() > 6)
        && s.bytes()
            .all(|b| b == b'_' || b.is_ascii_uppercase() || b.is_ascii_digit())
}

fn unique_stamp() -> String {
    format!(
        "{}-{}",
        Local::now().format("%Y%m%d-%H%M%S-%9f"),
        std::process::id()
    )
}

fn msg(e: impl std::fmt::Display) -> String {
    e.to_string()
}

#[derive(Clone, Debug, Default, serde::Deserialize, serde::Serialize)]
pub struct UiPreferences {
    #[serde(default)]
    pub prompt_preference: String,
    #[serde(default)]
    pub reduced_motion: Option<bool>,
}

/// Resolve o executável `pwsh.exe` mesmo quando o WindowsApps não está no PATH herdado.
pub fn resolve_pwsh() -> PathBuf {
    let mut candidates = Vec::new();
    if let Ok(local) = std::env::var("LOCALAPPDATA") {
        let apps = PathBuf::from(&local).join(r"Microsoft\WindowsApps");
        candidates.push(apps.join(r"Microsoft.PowerShell_8wekyb3d8bbwe\pwsh.exe"));
        candidates.push(apps.join("pwsh.exe"));
    }
    candidates.push(PathBuf::from(r"C:\Program Files\PowerShell\7\pwsh.exe"));
    for c in candidates {
        if c.is_file() {
            return c;
        }
    }
    PathBuf::from("pwsh.exe")
}

/// Verifica se o runtime Streamline completo (`sl.interposer.dll` + 4 plugins) existe
/// nos mesmos caminhos que `slfg::find_runtime()` consulta.
pub fn streamline_dir_for(exe_path: &Path, env: &Values) -> Option<PathBuf> {
    const REQUIRED: [&str; 6] = [
        "sl.interposer.dll",
        "sl.common.dll",
        "sl.dlss_g.dll",
        "sl.reflex.dll",
        "sl.pcl.dll",
        "nvngx_dlssg.dll",
    ];
    let has_all = |d: &Path| REQUIRED.iter().all(|f| d.join(f).is_file());
    if let Some(dir) = env.get("LARP_STREAMLINE_DIR").filter(|v| !v.trim().is_empty()) {
        let p = PathBuf::from(dir);
        return has_all(&p).then_some(p);
    }
    let mut dirs = Vec::new();
    if let Some(exe_dir) = exe_path.parent() {
        dirs.push(exe_dir.join("streamline"));
        dirs.push(exe_dir.join("dlss"));
    }
    if let Some(dlss) = env.get("LARP_DLSS_PATH").filter(|v| !v.trim().is_empty()) {
        dirs.push(PathBuf::from(dlss));
    }
    dirs.into_iter()
        .find(|d| d.join("sl.interposer.dll").is_file())
        .filter(|d| has_all(d))
}

pub fn format_vars(vars: &Values) -> String {
    vars.iter()
        .map(|(k, v)| format!("{k}={v}"))
        .collect::<Vec<_>>()
        .join("\n")
}

pub fn parse_vars(text: &str) -> Res<Values> {
    let mut map = Values::new();
    for line in text.lines().filter(|l| !l.trim().is_empty()) {
        let (key, value) = line
            .split_once('=')
            .ok_or("Use LARP_NOME=valor ou VKD3D_NOME=valor em cada linha.")?;
        let key = key.trim();
        let value = value.trim();
        if !valid_env_var(key)
            || value.is_empty()
            || map.insert(key.to_owned(), value.to_owned()).is_some()
        {
            return Err(format!("Variável inválida ou repetida: {key}."));
        }
    }
    Ok(map)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parse_vars_accepts_larp_and_vkd3d() {
        let parsed = parse_vars("LARP_FRAME_RATE=60\nVKD3D_CONFIG=dxr\n").unwrap();
        assert_eq!(parsed.get("LARP_FRAME_RATE").map(String::as_str), Some("60"));
        assert_eq!(parsed.get("VKD3D_CONFIG").map(String::as_str), Some("dxr"));
        assert!(parse_vars("OTHER_VAR=1").is_err());
    }

    #[test]
    fn legacy_profiles_keep_the_mode_and_render_settings() {
        let root = Path::new(r"C:\SantLauncher");
        for (id, mode) in [("fg-anr", NativeFg::Anr), ("fg-uniforme", NativeFg::Uniforme)] {
            let mut profile: SavedProfile = serde_json::from_value(serde_json::json!({
                "nome": "FG", "versao": id, "ini": {"frame_generation": "3x"},
                "runtime": {
                    "console": "series-x", "streamBudget": 2800,
                    "LARP_CACHE_DIR": format!(r"C:\SantLauncher\fg\{id}\cache"),
                    "ambiente": {
                        "LARP_DATA_DIR": format!(r"C:\SantLauncher\fg\{id}\data"),
                        "LARP_FG_BACKEND": "legacy",
                        "LARP_FRAME_RATE": "60"
                    }
                }
            })).unwrap();
            let instance = Path::new(r"C:\CNF-v1.2.4\Larp-teste");
            migrate_fg_profile(&mut profile, root, instance);
            assert_eq!(profile.versao, NATIVE_FG_ID);
            assert_eq!(profile.runtime.fg_nativo, Some(mode));
            assert_eq!(Path::new(&profile.runtime.cache), instance.join("cache"));
            assert_eq!(profile.runtime.vars["LARP_DATA_DIR"], r"C:\SantLauncher\fg\fg-anr\data");
            assert_eq!(profile.runtime.vars["LARP_FRAME_RATE"], "60");
            assert!(!profile.runtime.vars.contains_key("LARP_FG_BACKEND"));
            assert_eq!(profile.ini["frame_generation"], "3x");
            let saved = serde_json::to_vec(&profile).unwrap();
            assert_eq!(serde_json::from_slice::<SavedProfile>(&saved).unwrap().runtime, profile.runtime);
        }
    }

    #[test]
    fn next_preparation_refreshes_only_isolated_ini_and_keeps_progress() {
        let fixture = super::fixture::Workspace::new();
        let instance = fixture.paths.sant_vi_root.join(r"forks\sant-vi-next");
        let personal = instance.join(r"data\7952987A");
        let test = instance.join(r"data-save-70pct\7952987A");
        for path in [&personal, &test] {
            fs::create_dir_all(path.join("saves")).unwrap();
            fs::create_dir_all(path.join("storage")).unwrap();
        }
        fs::write(personal.join("saves/slot"), "personal").unwrap();
        fs::write(test.join("saves/slot"), "progress").unwrap();
        fs::write(test.join("settings.ini"), "stale").unwrap();
        let ini = fs::read(personal.join("settings.ini")).unwrap();
        let root = Path::new(env!("CARGO_MANIFEST_DIR")).parent().unwrap();
        let out = Command::new(resolve_pwsh())
            .current_dir(root)
            .env("TEST_SANT_ROOT", &fixture.paths.sant_vi_root)
            .args(["-NoProfile", "-NonInteractive", "-Command",
                "$ErrorActionPreference='Stop'; . ./procedimento.ps1; . ./save-next.ps1; Preparar-Save70 $env:TEST_SANT_ROOT"])
            .output().unwrap();
        assert!(out.status.success(), "{}", String::from_utf8_lossy(&out.stderr));
        assert_eq!(fs::read(test.join("settings.ini")).unwrap(), ini);
        assert_eq!(fs::read(personal.join("settings.ini")).unwrap(), ini);
        assert_eq!(fs::read(test.join("saves/slot")).unwrap(), b"progress");
        assert_eq!(fs::read(personal.join("saves/slot")).unwrap(), b"personal");
    }

    #[test]
    fn next_mods_cli_is_independent_of_save_and_never_required_for_maintenance() {
        let fixture = super::fixture::Workspace::new();
        let paths = &fixture.paths;
        let snap = paths.snapshot().unwrap();
        let next = snap.versions.iter().find(|v| v.entry.is_sant_vi_next()).unwrap();
        for save in [NextSave::Personal, NextSave::Test70] {
            for (mods, key) in [(NextMods::Disabled, "desativado"), (NextMods::Kerosene, "ativado")] {
                let choice = Some(SaveChoice::Next(save, mods));
                for mode in [LaunchMode::DryRun, LaunchMode::Play, LaunchMode::Backup] {
                    let (cmd, preview) = paths.job_command(next, "series-x", mode, None, false, choice).unwrap();
                    let args: Vec<_> = cmd.get_args().map(|s| s.to_str().unwrap()).collect();
                    assert!(args.windows(2).any(|a| a == ["-PerfilSave", save.key()]));
                    if mode == LaunchMode::Backup {
                        assert!(!args.contains(&"-ModoMods"));
                    } else {
                        assert!(args.windows(2).any(|a| a == ["-ModoMods", key]));
                        assert!(preview.contains(&format!("-ModoMods {key}")));
                    }
                }
            }
        }
        let (_, preview) = paths.job_command(next, "series-x", LaunchMode::Play, None, false, None).unwrap();
        assert!(preview.contains("-ModoMods desativado"));
    }

    #[test]
    fn next_save_commands_keep_fork_seeds_and_personal_restore_out() {
        let fixture = super::fixture::Workspace::new();
        let paths = &fixture.paths;
        let snap = paths.snapshot().unwrap();
        let next = snap.versions.iter().find(|v| v.entry.is_sant_vi_next()).unwrap();
        let other = snap.versions.iter().find(|v| v.entry.forks.is_some()).unwrap();
        let test = Some(SaveChoice::Next(NextSave::Test70, NextMods::Disabled));
        for mode in [LaunchMode::Play, LaunchMode::DryRun, LaunchMode::Backup, LaunchMode::Restore70] {
            let (cmd, preview) = paths.job_command(next, "series-s", mode, None, false, test).unwrap();
            let args: Vec<_> = cmd.get_args().map(|s| s.to_str().unwrap()).collect();
            assert!(args.windows(2).any(|a| a == ["-PerfilSave", "70pct"]));
            assert!(!args.contains(&"-SaveIsolado"));
            assert!(preview.contains("-PerfilSave 70pct"));
            if mode == LaunchMode::DryRun {
                assert!(args.contains(&"-Seco"));
            } else {
                assert!(args.windows(2).any(|a| a == ["-Modo", mode.raw()]));
            }
            assert!(paths.job_command(other, "series-s", mode, None, false, test).is_err());
        }
        for choice in [None, Some(SaveChoice::Next(NextSave::Personal, NextMods::Disabled))] {
            let (_, preview) = paths.job_command(next, "series-x", LaunchMode::Play, None, false, choice).unwrap();
            assert!(preview.contains("-PerfilSave meu"));
            assert!(paths.job_command(next, "series-x", LaunchMode::Restore70, None, false, choice).is_err());
        }
        assert!(paths.job_command(next, "series-s", LaunchMode::Play, None, false, Some(SaveChoice::Fork70)).is_err());
    }

    #[test]
    fn isolated_workspace_dispatch_and_manifest() {
        let fixture = super::fixture::Workspace::new();
        let paths = &fixture.paths;
        let snap = paths.snapshot().unwrap();
        let version = |id: &str| snap.versions.iter().find(|v| v.entry.id == id).unwrap();
        let next = version("sant-vi-next");
        assert!(next.sha_ok && next.manifest.private_cache && !next.entry.supports_preload());
        assert_eq!(paths.settings_path(next).unwrap(), paths.sant_vi_root.join(r"forks\sant-vi-next\data\7952987A\settings.ini"));
        let (cmd, preview) = paths.job_command(next, "series-x", LaunchMode::DryRun, None, false, None).unwrap();
        assert!(preview.contains("jogar-sant-vi-next.ps1") && preview.ends_with("-Seco"));
        assert!(!cmd.get_args().any(|arg| ["-IntelXeSS", "-IntelXeFG", "-FgNativo", "--execute"].iter().any(|v| arg == *v)));
        for mode in [LaunchMode::Preload, LaunchMode::Play] {
            assert!(paths.job_command(next, "series-x", mode, Some(2), false, None).is_err());
        }
        let mut cfg = next.entry.runtime_config();
        cfg.budget = "default".into();
        paths.validate_runtime_config(&cfg, true).unwrap();
        super::super::next::validate_runtime(&next.entry.runtime_config(), &cfg).unwrap();
        assert!(paths.validate_runtime_config(&cfg, false).is_err());
        cfg.vars.insert("LARP_PRELOAD_FAKE".into(), "1".into());
        assert!(paths.validate_runtime_config(&cfg, true).is_err());

        let ciclo = version("ciclo1");
        assert!(matches!(ciclo.dispatch, LaunchDispatch::Ciclo1Script { .. }));
        assert!(ciclo.matches_ciclo1_json && !ciclo.manifest.warm);
        assert_eq!(paths.settings_path(ciclo).unwrap(), paths.ini_path);
        for v in &snap.versions {
            assert!(v.sha_ok && !v.entry.id.contains("series-") && v.entry.estado != "validada");
            let path = paths.settings_path(v).unwrap();
            assert!(path.starts_with(&fixture.root) && snap.settings[&path].is_ok());
            if v.entry.forks.is_some() {
                assert!(matches!(v.dispatch, LaunchDispatch::ForkScript));
                assert_ne!(path, paths.ini_path);
            }
        }
        for id in [NATIVE_FG_ID, "fg-streamline"] {
            let v = version(id);
            assert!(matches!(v.dispatch, LaunchDispatch::CandidateScript { .. }));
            assert_eq!(v.manifest.cache_dir, ciclo.manifest.cache_dir);
            assert_ne!(paths.settings_path(v).unwrap(), paths.ini_path);
        }
        let mut native = version(NATIVE_FG_ID).clone();
        for fg in [NativeFg::Anr, NativeFg::Uniforme] {
            native.entry.fg_nativo = Some(fg);
            let (cmd, _) = paths.job_command(&native, "series-x", LaunchMode::DryRun, None, false, None).unwrap();
            assert!(cmd.get_args().collect::<Vec<_>>().into_iter().rev().take(2).eq([OsStr::new(fg.key()), OsStr::new("-FgNativo")]));
        }
    }
}

#[cfg(test)]
#[path = "fixture.rs"]
pub(crate) mod fixture;
