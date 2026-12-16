//! Identidade e leitura do manifesto quente de pipelines (`warm-manifest-v1.bin`).
//!
//! Espelha diretamente `codigo/larp/crates/larp-gpu/src/pipeline/manifest.rs` (commit `aae4e6e`):
//! - Variáveis `LARP_*` e `VKD3D_*` entram na identidade, EXCETO `RUNTIME_ONLY` e `RUNTIME_ONLY_PREFIXES`.
//! - Formato binário: 8 bytes magic (`VICMAN01`) + 32 bytes identity + registros de 32 bytes.
//! - NUNCA sobrescreve `CNF-v1.2.4\evidencias\manifesto-do-joao\`.

use crate::core::model::{NativeFg, NATIVE_FG_MODE_VARS, Res, Values, WarmManifestInfo};
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::Read;
use std::os::windows::fs::MetadataExt;
use std::path::{Path, PathBuf};

pub const MANIFEST_FILE: &str = "warm-manifest-v1.bin";
const MAGIC: &[u8; 8] = b"VICMAN01";
const HEADER_LEN: usize = 40;
const RECORD_LEN: usize = 32;

/// Exatamente as 17 variáveis `RUNTIME_ONLY` de `crates/larp-gpu/src/pipeline/manifest.rs:51-69`.
pub const RUNTIME_ONLY: [&str; 17] = [
    "LARP_PRELOAD",
    "LARP_KEEP_GRAPHICS_PIPELINES",
    "LARP_KEEP_DRAWN_PIPELINES",
    "LARP_KEEP_WORLD_LOAD",
    "LARP_QUAD_PREWARM",
    "LARP_QUAD_VARIANT_WAIT",
    "LARP_PIPELINE_WAIT_MS",
    "LARP_PIPELINE_HOLD_PRIORITY",
    "LARP_PIPELINE_BLOBS_MEMORY_MB",
    "LARP_WORKER_STACK_MB",
    "LARP_LOG",
    "LARP_CARD_TIMES",
    "LARP_RT_CARD_DETAIL",
    "LARP_RT_SKIP_POSTBUILD_UAV",
    "LARP_SHADER_SAVE",
    "LARP_SHADER_SAVE_ONLY",
    "LARP_WARM_MANIFEST",
];

/// Exatamente os 2 prefixos `RUNTIME_ONLY_PREFIXES` de `crates/larp-gpu/src/pipeline/manifest.rs:71`.
pub const RUNTIME_ONLY_PREFIXES: [&str; 2] = ["LARP_PRELOAD_", "LARP_LOG_"];

/// Espelho direto de `affects_blobs` em `crates/larp-gpu/src/pipeline/manifest.rs:530-535`.
pub fn affects_manifest(key: &str) -> bool {
    let upper = key.to_ascii_uppercase();
    (upper.starts_with("LARP_") || upper.starts_with("VKD3D_"))
        && !RUNTIME_ONLY.contains(&upper.as_str())
        && !RUNTIME_ONLY_PREFIXES
            .iter()
            .any(|prefix| upper.starts_with(prefix))
}

/// O commit d993ecad exclui as opções dos geradores diretos da identidade.
fn affects_build_manifest(key: &str, value: &str, native_fg: bool) -> bool {
    affects_manifest(key)
        && !(native_fg
            && NATIVE_FG_MODE_VARS.iter().any(|name| key.eq_ignore_ascii_case(name))
            && (!key.eq_ignore_ascii_case("LARP_FG_BACKEND")
                || ["anr", "ngx"].iter().any(|mode| value.trim().eq_ignore_ascii_case(mode))))
}

#[derive(Clone, Debug)]
pub struct ManifestHeader {
    pub identity: String,
    pub sha256: String,
    pub entries: usize,
}

/// Lê somente leitura o cabeçalho `VICMAN01`, identidade (32 bytes hex) e SHA-256.
pub fn read_manifest_header(path: &Path) -> Option<ManifestHeader> {
    let mut file = File::open(path).ok()?;
    let len = file.metadata().ok()?.len() as usize;
    if len < HEADER_LEN + RECORD_LEN || (len - HEADER_LEN) % RECORD_LEN != 0 {
        return None;
    }
    let mut header = [0u8; HEADER_LEN];
    file.read_exact(&mut header).ok()?;
    if &header[..8] != MAGIC {
        return None;
    }
    let identity: String = header[8..].iter().map(|b| format!("{b:02X}")).collect();
    let entries = (len - HEADER_LEN) / RECORD_LEN;

    let mut hasher = Sha256::new();
    hasher.update(&header);
    std::io::copy(&mut file, &mut hasher).ok()?;
    let sha256 = format!("{:X}", hasher.finalize());

    Some(ManifestHeader {
        identity,
        sha256,
        entries,
    })
}

/// Hash do ambiente exatamente como o armazém e os scripts indexam (ordenado Ordinal).
pub fn env_manifest_hash(env: &Values, native_fg: bool) -> String {
    let mut parts: Vec<String> = env
        .iter()
        .filter(|(k, v)| affects_build_manifest(k, v, native_fg))
        .map(|(k, v)| format!("{k}={v}"))
        .collect();
    parts.sort();
    let json = serde_json::to_vec(&parts).unwrap_or_default();
    format!("{:X}", Sha256::digest(&json))
}

/// Chave do arquivo no armazém (`<EXE_SHA>-<ENV_HASH>.bin`).
pub fn archive_filename(exe_sha: &str, env: &Values, native_fg: bool) -> (String, String) {
    let env_hash = env_manifest_hash(env, native_fg);
    let key = format!("{}-{env_hash}.bin", exe_sha.to_ascii_uppercase());
    (env_hash, key)
}

/// Compara dois ambientes (e executável/cache) e lista exatamente o que invalida o manifesto quente.
pub fn manifest_invalidation_causes(
    old_exe_sha: &str,
    new_exe_sha: &str,
    old_env: &Values,
    new_env: &Values,
    native_fg: bool,
) -> Vec<String> {
    let mut causes = Vec::new();
    if !old_exe_sha.eq_ignore_ascii_case(new_exe_sha) {
        causes.push("Executável (SHA-256) alterado".to_owned());
    }
    let mut all_keys = std::collections::BTreeSet::new();
    for (k, v) in old_env.iter().chain(new_env.iter()) {
        if affects_build_manifest(k, v, native_fg) {
            all_keys.insert(k.as_str());
        }
    }
    for k in all_keys {
        let a = old_env.get(k);
        let b = new_env.get(k);
        if a != b {
            match (a, b) {
                (Some(va), Some(vb)) => causes.push(format!("{k}: {va} -> {vb}")),
                (None, Some(vb)) => causes.push(format!("{k} adicionada ({vb})")),
                (Some(_), None) => causes.push(format!("{k} removida")),
                (None, None) => {}
            }
        }
    }
    causes
}

pub fn check_no_reparse(path: &Path) -> Res<()> {
    for p in path.ancestors().filter(|p| !p.as_os_str().is_empty()) {
        match fs::symlink_metadata(p) {
            Ok(m) if m.file_attributes() & 0x400 != 0 => {
                return Err(format!("Junção ou link inesperado: {}", p.display()));
            }
            Ok(_) => {}
            Err(e) if e.kind() == std::io::ErrorKind::NotFound => {}
            Err(e) => return Err(format!("{}: {e}", p.display())),
        }
    }
    Ok(())
}

pub fn find_blobs_dir(cache: &Path) -> Res<Option<PathBuf>> {
    let pipelines = cache.join("pipelines");
    check_no_reparse(&pipelines)?;
    let Ok(rd) = fs::read_dir(&pipelines) else {
        return Ok(None);
    };
    let mut dirs: Vec<PathBuf> = rd
        .filter_map(|e| e.ok())
        .filter(|e| e.file_type().ok().is_some_and(|t| t.is_dir()))
        .map(|e| e.path())
        .filter(|p| {
            let name = p.file_name().unwrap_or_default().to_string_lossy();
            name.starts_with("blobs-") && !name.ends_with("-pix")
        })
        .collect();
    dirs.sort();
    if dirs.len() > 1 {
        return Err(format!(
            "Há mais de uma pasta blobs-* sem PIX em {}",
            pipelines.display()
        ));
    }
    if dirs.is_empty() {
        // Newer Vodka builds store the active manifest in pipelines/blobs.
        let current = pipelines.join("blobs");
        check_no_reparse(&current)?;
        if current.is_dir() {
            return Ok(Some(current));
        }
    }
    if let Some(first) = dirs.first() {
        check_no_reparse(first)?;
    }
    Ok(dirs.into_iter().next())
}

pub fn inspect_warm_status(
    exe_sha: &str,
    sha_ok: bool,
    effective_env: &Values,
    cache_dir: &Path,
    default_cache: &Path,
    warehouse_dir: &Path,
    pinned_identity: &str,
    native_anr_path: Option<&str>,
) -> WarmManifestInfo {
    let native_fg = native_anr_path.is_some();
    let (env_hash, archive_file) = archive_filename(exe_sha, effective_env, native_fg);
    let private_cache = !cache_dir
        .as_os_str()
        .eq_ignore_ascii_case(default_cache.as_os_str());

    let mut manifest_vars = Vec::new();
    let mut runtime_only_vars = Vec::new();
    for (k, v) in effective_env {
        if affects_build_manifest(k, v, native_fg) {
            manifest_vars.push((k.clone(), v.clone()));
        } else {
            runtime_only_vars.push((k.clone(), v.clone()));
        }
    }

    let mut info = WarmManifestInfo {
        warm: false,
        archive_key: archive_file.trim_end_matches(".bin").to_owned(),
        env_hash,
        active_path: None,
        archive_path: None,
        active_identity: None,
        active_entries: None,
        archive_identity: None,
        archive_entries: None,
        private_cache,
        cache_dir: cache_dir.to_path_buf(),
        blobs_dir: None,
        manifest_vars,
        runtime_only_vars,
        problem: None,
    };

    match find_blobs_dir(cache_dir) {
        Ok(Some(blobs)) => {
            let active = blobs.join(MANIFEST_FILE);
            let blobs_hash = format!("{:X}", Sha256::digest(blobs.to_string_lossy().as_bytes()));
            let store = warehouse_dir.join(blobs_hash);
            let canonical_archive = store.join(&archive_file);
            let mut archive = canonical_archive.clone();
            if let Some(anr_path) = native_anr_path {
                let mut legacy_env = effective_env.clone();
                for key in NATIVE_FG_MODE_VARS {
                    legacy_env.remove(key);
                }
                NativeFg::Anr.apply(&mut legacy_env, anr_path);
                let legacy = store.join(archive_filename(exe_sha, &legacy_env, false).1);
                for path in [&active, &canonical_archive, &legacy] {
                    if let Err(error) = check_no_reparse(path) {
                        info.problem = Some(error);
                        return info;
                    }
                }
                if read_manifest_header(&canonical_archive).is_none()
                    && read_manifest_header(&legacy).is_some()
                {
                    archive = legacy;
                }
            }

            if let Some(h) = read_manifest_header(&active) {
                info.active_identity = Some(h.identity);
                info.active_entries = Some(h.entries);
            }
            if let Some(h) = read_manifest_header(&archive) {
                info.archive_identity = Some(h.identity);
                info.archive_entries = Some(h.entries);
            }

            if sha_ok {
                if !private_cache || native_fg {
                    if let Some(arch_id) = &info.archive_identity {
                        if !pinned_identity.is_empty()
                            && !arch_id.eq_ignore_ascii_case(pinned_identity)
                        {
                            info.problem = Some(
                                "Identidade do manifesto no armazém diverge da configurada.".into(),
                            );
                        } else {
                            info.warm = true;
                        }
                    }
                } else {
                    let expected = info.archive_identity.clone().or_else(|| {
                        (!pinned_identity.is_empty())
                            .then(|| pinned_identity.to_ascii_uppercase())
                    });
                    if let (Some(exp), Some(act)) = (expected, &info.active_identity) {
                        info.warm = exp.eq_ignore_ascii_case(act);
                    }
                }
            }

            info.blobs_dir = Some(blobs);
            info.active_path = Some(active);
            info.archive_path = Some(archive);
        }
        Ok(None) => {}
        Err(e) => {
            info.problem = Some(e);
        }
    }

    info
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn runtime_only_matches_manifest_rs() {
        for var in RUNTIME_ONLY {
            assert!(!affects_manifest(var), "{var} must not affect manifest");
        }
        assert!(!affects_manifest("LARP_PRELOAD_FLUSH_S"));
        assert!(!affects_manifest("LARP_LOG_FILE"));
        assert!(!affects_manifest("larp_log"));
        assert!(!affects_manifest("PATH"));
        assert!(affects_manifest("LARP_FEDHEAP_DIRECT"));
        assert!(affects_manifest("LARP_DATA_DIR"));
        assert!(affects_manifest("LARP_CACHE_DIR"));
        assert!(affects_manifest("LARP_PRELOADX"));
        assert!(affects_manifest("VKD3D_CONFIG"));
        assert!(affects_manifest("VKD3D_SHADER_DEBUG"));
    }

    #[test]
    fn invalidation_ignores_runtime_only_but_flags_vkd3d_and_larp() {
        let mut a = Values::new();
        a.insert("LARP_FEDHEAP_DIRECT".into(), "1".into());
        a.insert("LARP_LOG".into(), "info".into());

        let mut b = a.clone();
        b.insert("LARP_LOG".into(), "debug".into());
        b.insert("LARP_RT_SKIP_POSTBUILD_UAV".into(), "1".into());
        b.insert("LARP_SHADER_SAVE".into(), "1".into());
        assert!(manifest_invalidation_causes("AA", "AA", &a, &b, false).is_empty());

        b.insert("VKD3D_CONFIG".into(), "force_static_cbv".into());
        let causes = manifest_invalidation_causes("AA", "AA", &a, &b, false);
        assert_eq!(causes.len(), 1);
        assert!(causes[0].contains("VKD3D_CONFIG"));
    }

    #[test]
    fn native_modes_share_identity_and_render_changes_still_invalidate() {
        let shared = Values::from([("LARP_DATA_DIR".into(), r"C:\fg\data".into())]);
        let mut anr = shared.clone();
        NativeFg::Anr.apply(&mut anr, r"C:\Apex\nvngx_dlssg.dll");
        let mut ngx = shared;
        NativeFg::Uniforme.apply(&mut ngx, "");
        assert_eq!(archive_filename("AA", &anr, true), archive_filename("AA", &ngx, true));
        assert_ne!(archive_filename("AA", &anr, false), archive_filename("AA", &ngx, false));
        assert!(manifest_invalidation_causes("AA", "AA", &anr, &ngx, true).is_empty());
        ngx.insert("LARP_FG_BACKEND".into(), "streamline".into());
        assert_ne!(archive_filename("AA", &anr, true), archive_filename("AA", &ngx, true));
        ngx.insert("LARP_FG_BACKEND".into(), "ngx".into());
        ngx.insert("LARP_DATA_DIR".into(), r"C:\other\data".into());
        assert_ne!(archive_filename("AA", &anr, true), archive_filename("AA", &ngx, true));
    }
}
