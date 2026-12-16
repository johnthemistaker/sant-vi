//! Perfil privado da Next. O script lê o INI e seleciona as DLLs junto ao executável.
use super::capabilities::{BuildCapabilities, Support, field_support};
use super::model::{Values, RuntimeConfig};
use std::path::{Component, Path};

// Existing tuning knobs are owned by the catalog. Keep the installation,
// save, cache, cost history, driver and SDK bindings outside user presets.
pub fn tuning_key(key: &str) -> bool {
    key.starts_with("LARP_") && !key.ends_with("_DIR") && !key.ends_with("_PATH")
        && !matches!(key, "LARP_S3_PLAN" | "LARP_S3_COST_EPOCH" | "LARP_SHADER_REPLACE" |
            "LARP_NVPROFILE_READONLY" | "LARP_FRAME_RATE" | "LARP_FRAME_GENERATION" |
            "LARP_FRAME_GENERATOR" | "LARP_XESS_FG" | "LARP_RR" | "LARP_REFLEX" |
            "LARP_FRAME_WARP" | "LARP_FRAME_WARP_WITH_FG" | "LARP_RESOLUTION" |
            "LARP_UPSCALER" | "LARP_UPSCALER_SCALE")
}

pub fn validate_runtime(base: &RuntimeConfig, cfg: &RuntimeConfig) -> Result<(), String> {
    if cfg.cache != base.cache || cfg.official_budget || cfg.official_fps || cfg.fg_nativo.is_some()
        || !cfg.vars.keys().eq(base.vars.keys())
        || cfg.vars.iter().any(|(key, v)| !tuning_key(key) && base.vars.get(key) != Some(v))
    {
        return Err("A Next mantém os caminhos do pacote, o cache privado e o save vinculado.".into());
    }
    if !matches!(cfg.console.as_str(), "series-s" | "series-x") {
        return Err("Use Series S ou Series X.".into());
    }
    if cfg.budget != "default" && (cfg.budget.starts_with('0')
        || !cfg.budget.bytes().all(|b| b.is_ascii_digit())
        || !cfg.budget.parse::<u32>().is_ok_and(|n| (1..=1_048_576).contains(&n))) {
        return Err("Escolha o pool automático ou informe de 1 a 1048576 MiB.".into());
    }
    Ok(())
}

pub fn apply_profile(base: &RuntimeConfig, profile: &RuntimeConfig) -> RuntimeConfig {
    let mut runtime = base.clone();
    runtime.console.clone_from(&profile.console);
    runtime.budget.clone_from(&profile.budget);
    for (key, value) in &profile.vars {
        if tuning_key(key) && let Some(slot) = runtime.vars.get_mut(key) {
            slot.clone_from(value);
        }
    }
    runtime
}

pub const CONTROLS: &[(&str, &str)] = &[
    ("upscaler", "dlss"),
    ("frame_generator", "dlss"),
    ("frame_generation", "off"),
    ("reflex", "boost"),
    ("frame_warp", "off"),
    ("ray_reconstruction", "off"),
    ("performance_hud", "off"),
];

pub fn default_value(key: &str) -> Option<&'static str> {
    CONTROLS
        .iter()
        .find(|(name, _)| *name == key)
        .map(|(_, value)| *value)
}

pub fn effective<'a>(key: &str, value: &'a str) -> &'a str {
    if value == "default" {
        default_value(key).unwrap_or(value)
    } else {
        value
    }
}

fn get<'a>(values: &'a Values, key: &str) -> &'a str {
    effective(key, values.get(key).map_or("default", String::as_str))
}

// A matriz pode declarar DLLs opcionais com caminho relativo a bin. Não carregar
// bibliotecas no processo do lançador nem procurar no SDK global de outras versões.
fn sdk(caps: &BuildCapabilities, bin: &Path, key: &str, fallback: &[&str]) -> bool {
    let exists = |file: &str| {
        let path = Path::new(file);
        path.components().all(|c| matches!(c, Component::Normal(_))) && bin.join(path).is_file()
    };
    let mut files = caps
        .backends
        .get(key)
        .into_iter()
        .flatten()
        .filter(|file| file.to_ascii_lowercase().ends_with(".dll"))
        .peekable();
    if files.peek().is_some() {
        files.all(|file| exists(file))
    } else {
        !fallback.is_empty() && fallback.iter().all(|file| exists(file))
    }
}

pub fn support(build: Option<&BuildCapabilities>, exe: &str, key: &str, value: &str) -> Support {
    let value = effective(key, value);
    let field = field_support(build, key, value);
    if field != Support::Ready {
        return field;
    }
    let caps = build.expect("campo verificado");
    let Some(bin) = Path::new(exe).parent() else {
        return Support::Unknown("Pasta da Next desconhecida");
    };
    let problem = match (key, value) {
        ("upscaler", "dlss") if !bin.join("dlss/nvngx_dlss.dll").is_file() => {
            Some("DLL do DLSS ausente na Next")
        }
        ("upscaler", "xess") if !sdk(caps, bin, "xess", &["xess/libxess.dll"]) => {
            Some("SDK XeSS-SR ausente na Next")
        }
        ("upscaler", "fsr") if !sdk(caps, bin, "fsr", &["fsr/amd_fidelityfx_loader_dx12.dll", "fsr/amd_fidelityfx_upscaler_dx12.dll"]) => Some("DLLs do FSR ausentes na Next"),
        ("upscaler", "dlss" | "fsr" | "xess" | "off") => None,
        ("upscaler", _) => Some("Upscaler incompatível com a Next"),
        ("frame_generator", "dlss") if !bin.join("dlss/nvngx_dlssg.dll").is_file() => {
            Some("DLL do DLSS-G ausente na Next")
        }
        ("frame_generator", "xess")
            if !sdk(
                caps,
                bin,
                "xefg",
                &["xess/libxess_fg.dll", "xess/libxell.dll"],
            ) =>
        {
            Some("DLLs nativas do Intel XeFG ausentes na Next")
        }
        ("frame_generator", "fsr") if !sdk(caps, bin, "fsr_fg", &["fsr/amd_fidelityfx_loader_dx12.dll", "fsr/amd_fidelityfx_framegeneration_dx12.dll"]) => Some("DLLs de geração FSR ausentes na Next"),
        ("frame_generator", "dlss" | "fsr" | "xess") => None,
        ("frame_generator", _) => Some("Escolha DLSS, FSR ou XeSS na Next"),
        ("ray_reconstruction", "on") if !bin.join("dlss/nvngx_dlssd.dll").is_file() => {
            Some("DLL de Ray Reconstruction ausente na Next")
        }
        ("frame_warp", "on") if !sdk(caps, bin, "frame_warp", &[]) => {
            Some("Reflex 2 experimental requer o SDK Frame Warp verificado para esta versão")
        }
        _ => None,
    };
    problem.map_or(Support::Ready, Support::Unavailable)
}

pub fn multiplier(build: Option<&BuildCapabilities>, generator: &str, factor: &str) -> Support {
    let field = field_support(build, "frame_generation", factor);
    if field != Support::Ready || factor == "off" {
        return field;
    }
    let n = match factor {
        "2x" => 2,
        "3x" => 3,
        "4x" => 4,
        _ => return Support::Unavailable("A Next aceita 2×, 3× ou 4×"),
    };
    match build.and_then(|build| build.fg_limits.get(generator)) {
        Some(limit) if *limit >= n => Support::Ready,
        Some(_) => Support::Unavailable("Multiplicador acima do limite deste gerador"),
        None => Support::Unknown("Limite do gerador não verificado para a Next"),
    }
}

fn compatibility(values: &Values) -> Result<(), &'static str> {
    let fg = get(values, "frame_generation") != "off";
    if get(values, "frame_warp") == "on" {
        if get(values, "upscaler") != "dlss" {
            return Err("Frame Warp requer o upscaler DLSS.");
        }
        if !matches!(get(values, "reflex"), "on" | "boost") {
            return Err("Frame Warp requer Reflex ligado ou Boost.");
        }
    }
    if get(values, "ray_reconstruction") == "on" && get(values, "upscaler") != "dlss" {
        return Err("Ray Reconstruction requer o upscaler DLSS.");
    }
    if fg && get(values, "upscaler") == "off" {
        return Err("Escolha DLSS, FSR ou XeSS para usar a geração de quadros.");
    }
    Ok(())
}

pub fn validate(
    build: Option<&BuildCapabilities>,
    exe: &str,
    values: &Values,
) -> Result<(), String> {
    compatibility(values).map_err(str::to_owned)?;
    for &(key, _) in CONTROLS {
        if key == "performance_hud" { continue; }
        let value = get(values, key);
        if matches!(key, "frame_warp" | "ray_reconstruction") && value == "off" {
            continue;
        }
        let generator = get(values, "frame_generator");
        let status = match key {
            "frame_generation" => multiplier(build, generator, value),
            "frame_generator"
                if get(values, "frame_generation") == "off" && matches!(value, "dlss" | "fsr" | "xess") =>
            {
                field_support(build, key, value)
            }
            _ => support(build, exe, key, value),
        };
        if let Some(reason) = status.reason() {
            return Err(format!("{key} · {reason}"));
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    #[test]
    fn next_restores_user_choices_without_importing_paths_or_driver_flags() {
        let base: RuntimeConfig = serde_json::from_value(json!({
            "console":"series-x","streamBudget":2800,"LARP_CACHE_DIR":"C:/cache",
            "ambiente":{"LARP_DATA_DIR":"C:/data","LARP_NVPROFILE_READONLY":"1",
                        "LARP_THIN_THREADS":"4","LARP_S3_COST_EPOCH":"orig"}
        })).unwrap();
        let mut profile=base.clone();
        profile.console="series-s".into();
        profile.cache.clear();
        profile.budget="3200".into();
        for key in ["LARP_DATA_DIR","LARP_NVPROFILE_READONLY","LARP_S3_COST_EPOCH","LARP_OTHER"] {
            profile.vars.insert(key.into(),"0".into());
        }
        profile.vars.insert("LARP_THIN_THREADS".into(),"6".into());
        let mut cfg=apply_profile(&base,&profile);
        validate_runtime(&base,&cfg).unwrap();
        assert_eq!((&cfg.console[..],&cfg.budget[..],&cfg.vars["LARP_THIN_THREADS"][..]),("series-s","3200","6"));
        assert_eq!(cfg.cache,base.cache);
        assert_eq!(cfg.vars["LARP_DATA_DIR"],base.vars["LARP_DATA_DIR"]);
        assert_eq!(cfg.vars["LARP_NVPROFILE_READONLY"],"1");
        assert_eq!(cfg.vars["LARP_S3_COST_EPOCH"],"orig");
        assert!(!cfg.vars.contains_key("LARP_OTHER"));
        for invalid in ["0","01","-1","1048577","+4",""] {
            cfg.budget=invalid.into();
            assert!(validate_runtime(&base,&cfg).is_err());
        }
        cfg.budget="default".into();
        validate_runtime(&base,&cfg).unwrap();
        cfg.vars.insert("LARP_NVPROFILE_READONLY".into(),"0".into());
        assert!(validate_runtime(&base,&cfg).is_err());
    }

    fn caps() -> BuildCapabilities {
        serde_json::from_value(json!({
            "fields": {
                "frame_generator": {"key":"frame_generator", "values":["dlss","xess"]},
                "frame_generation": {"key":"frame_generation", "values":["off","2x","3x","4x","5x"]},
                "upscaler": {"key":"upscaler", "values":["dlss","xess","off"]},
                "reflex": {"key":"reflex", "values":["off","on","boost"]},
                "frame_warp": {"key":"frame_warp", "values":["off","on"]},
                "ray_reconstruction": {"key":"ray_reconstruction", "values":["off","on"]}
            },
            "backends": {},
            "fg_limits": {"dlss":4,"xess":4}
        })).unwrap()
    }

    #[test]
    fn next_limits_are_independent_of_legacy_xefg() {
        let mut build = caps();
        for generator in ["dlss", "xess"] {
            for value in ["off", "2x", "3x", "4x"] {
                assert_eq!(multiplier(Some(&build), generator, value), Support::Ready);
            }
            assert_ne!(multiplier(Some(&build), generator, "5x"), Support::Ready);
        }
        build.fg_limits.insert("xess".into(), 2);
        assert_ne!(multiplier(Some(&build), "xess", "3x"), Support::Ready);
        assert_eq!(multiplier(Some(&build), "dlss", "4x"), Support::Ready);
    }

    #[test]
    fn next_native_sdk_and_combination_checks() {
        use std::fs;
        let mut build = caps();
        let bin = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("target").join(format!("sant-launcher-next-sdk-{}", std::process::id()));
        fs::create_dir(&bin).unwrap();
        let exe = bin.join("next.exe");
        let exe = exe.to_str().unwrap();
        for dir in ["dlss", "xess"] {
            fs::create_dir(bin.join(dir)).unwrap();
        }
        let mut values = Values::from([
            ("frame_generator".into(), "xess".into()),
            ("frame_generation".into(), "4x".into()),
            ("upscaler".into(), "dlss".into()),
            ("ray_reconstruction".into(), "on".into()),
        ]);
        let files = [
            "dlss/nvngx_dlss.dll",
            "dlss/nvngx_dlssd.dll",
            "dlss/nvngx_dlssg.dll",
            "xess/libxess.dll",
            "xess/libxess_fg.dll",
            "xess/libxell.dll",
            "warp-test.dll",
        ];
        for file in &files[..5] {
            fs::write(bin.join(file), []).unwrap();
        }
        let check = |caps: &BuildCapabilities, values: &Values| validate(Some(caps), exe, values);
        assert!(check(&build, &values).unwrap_err().contains("XeFG"));
        fs::write(bin.join(files[5]), []).unwrap();
        check(&build, &values).unwrap();
        values.insert("upscaler".into(), "xess".into());
        assert!(
            check(&build, &values)
                .unwrap_err()
                .contains("Ray Reconstruction")
        );
        values.insert("ray_reconstruction".into(), "off".into());
        check(&build, &values).unwrap();
        values.insert("frame_warp".into(), "on".into());
        assert!(check(&build, &values).unwrap_err().contains("DLSS"));
        values.insert("frame_generator".into(), "dlss".into());
        assert!(check(&build, &values).unwrap_err().contains("DLSS"));
        values.insert("frame_generation".into(), "off".into());
        assert!(check(&build, &values).unwrap_err().contains("DLSS"));
        values.insert("upscaler".into(), "dlss".into());
        assert!(check(&build, &values).unwrap_err().contains("SDK"));
        build
            .backends
            .insert("frame_warp".into(), vec![files[6].into()]);
        assert!(check(&build, &values).unwrap_err().contains("SDK"));
        fs::write(bin.join(files[6]), []).unwrap();
        for mode in ["boost", "on", "off"] {
            values.insert("reflex".into(), mode.into());
            for factor in ["off", "2x", "3x", "4x"] {
                values.insert("frame_generation".into(), factor.into());
                assert_eq!(check(&build, &values).is_ok(), mode != "off");
            }
        }
        values.insert("frame_generator".into(), "xess".into());
        values.insert("frame_generation".into(), "2x".into());
        values.insert("ray_reconstruction".into(), "on".into());
        values.insert("reflex".into(), "boost".into());
        check(&build, &values).unwrap(); // Warp permanece configurado, mas o runtime o pausa com XeFG.
        build.fg_limits.insert("xess".into(), 2); // RTX 5060 Ti, XeFG max_supported_interpolations=1
        build.backends.insert("frame_warp_xefg".into(), vec!["LARP_FRAME_WARP_WITH_FG=1".into()]);
        check(&build, &values).unwrap();
        for bad in ["3x", "4x"] {
            values.insert("frame_generation".into(), bad.into());
            assert!(check(&build, &values).is_err());
        }
        values.insert("frame_generation".into(), "2x".into());
        values.insert("frame_warp".into(), "off".into());
        check(&build, &values).unwrap();
        for file in files {
            fs::remove_file(bin.join(file)).unwrap();
        }
        for dir in ["dlss", "xess"] {
            fs::remove_dir(bin.join(dir)).unwrap();
        }
        fs::remove_dir(bin).unwrap();
    }
}
