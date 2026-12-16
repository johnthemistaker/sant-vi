//! Catálogo sintético. Cada teste possui sua própria árvore, inclusive fila e receitas.
use super::*;
use serde_json::json;
use std::sync::atomic::{AtomicU32, Ordering};

pub struct Workspace {
    pub root: PathBuf,
    pub paths: WorkspacePaths,
}

fn put(path: &Path, data: impl AsRef<[u8]>) {
    fs::create_dir_all(path.parent().unwrap()).unwrap();
    fs::write(path, data).unwrap();
}

impl Workspace {
    pub fn new() -> Self {
        static SERIAL: AtomicU32 = AtomicU32::new(0);
        let root = Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("target")
            .join(format!(
                "fixture-{}-{}",
                unique_stamp(),
                SERIAL.fetch_add(1, Ordering::Relaxed)
            ));
        fs::create_dir(&root).unwrap();
        let paths = WorkspacePaths {
            launcher_root: root.clone(),
            sant_vi_root: root.join("sant"),
            cnf_root: root.join("cnf"),
            instance_dir: root.join("instance"),
            save_dir: root.join("instance/data"),
            ini_path: root.join("instance/data/test.ini"),
            catalog_path: root.join("catalog.json"),
            profiles_path: root.join("profiles.json"),
            queue_dir: root.join("queue"),
            evidence_dir: root.join("evidence"),
            medicoes_dir: root.join("stats"),
            launcher_sessions_dir: root.join("sessions"),
            warehouse_dir: root.join("store"),
            ciclo1_script: root.join("ciclo.ps1"),
            ciclo1_json: root.join("ciclo.json"),
            process_probe: SystemState::default,
        };
        let fixture = Self { root, paths };
        fixture.populate();
        fixture
    }

    fn populate(&self) {
        let paths = &self.paths;
        let root = &self.root;
        fs::create_dir(&paths.queue_dir).unwrap();
        let bin = root.join("bin");
        let ini = "[picture]\nupscaler=dlss\nframe_generator=dlss\nframe_generation=off\nframe_warp=off\nray_reconstruction=off\nreflex=boost\n";
        put(&paths.ini_path, ini);
        for name in [
            "SantVi.exe",
            "larp.exe",
            "dlss/nvngx_dlss.dll",
            "dlss/nvngx_dlssg.dll",
            "dlss/nvngx_dlssd.dll",
            "xess/libxess.dll",
            "xess/libxess_fg.dll",
            "xess/libxell.dll",
            "fsr/amd_fidelityfx_loader_dx12.dll",
            "fsr/amd_fidelityfx_framegeneration_dx12.dll",
            "fsr/amd_fidelityfx_upscaler_dx12.dll",
            "streamline/sl.interposer.dll",
            "streamline/sl.common.dll",
            "streamline/sl.dlss_g.dll",
            "streamline/sl.reflex.dll",
            "streamline/sl.pcl.dll",
            "streamline/nvngx_dlssg.dll",
        ] {
            put(&bin.join(name), b"fixture");
        }
        put(&paths.apex_path(), b"fixture");
        put(&paths.ciclo1_script, b"");
        let sha = digest(b"fixture");
        let mut entries = vec![];
        let mut builds = json!({});
        for id in [
            "sant-vi-next",
            "ciclo1",
            "fg-nativo",
            "fg-streamline",
            "fork-vodka-v0-4-8",
            "larpcity-v1-3-0",
            "fork-clancy-v1-6-2",
            "fork-clancy-v1-7-5",
            "fork-vodka-v0-5-2",
            "fork-vodka-v0-4-15",
            "fork-clancy-v1-7-1-test-1",
        ] {
            let next = id == "sant-vi-next";
            let commit = digest(id.as_bytes())[..40].to_owned();
            let instance = paths.sant_vi_root.join("forks").join(id);
            let data = instance.join("data");
            let mut row = json!({"id":id, "nome":id,"estado":if next {"em-uso"} else {"teste"},
                "commit":commit, "sha256":sha, "exe":bin.join(if next {"SantVi.exe"} else {"larp.exe"}),
                "console":"series-x","streamBudget":2800,"ambiente":{}});
            if id == "ciclo1" {
                row["scriptOficial"] = json!(paths.ciclo1_script);
                row["configOficial"] = json!(paths.ciclo1_json);
                put(&paths.ciclo1_json, row.to_string());
            } else {
                put(&data.join(r"7952987A\settings.ini"), ini);
                row["ambiente"]["LARP_DATA_DIR"] = json!(data);
                if next || id.starts_with("fg-") {
                    let script = root.join(format!("jogar-{id}.ps1"));
                    put(&script, b"");
                    row["scriptCandidata"] = json!(script);
                    row["configCandidata"] = json!(paths.ciclo1_json);
                    if next {
                        row["LARP_CACHE_DIR"] = json!(instance.join("cache"));
                        row["ambiente"]["LARP_GAME_DIR"] = json!(root.join("game"));
                        row["ambiente"]["LARP_SHADER_REPLACE"] = json!(bin.join("shader-replace"));
                        row["ambiente"]["LARP_PRELOAD_NO_DEPTH"] = json!("drawn");
                    } else if id == "fg-nativo" {
                        row["fgNativo"] = json!("uniforme");
                        row["fgAnrPath"] = json!(paths.apex_path());
                    } else {
                        row["ambiente"]["LARP_FG_BACKEND"] = json!("streamline");
                    }
                } else {
                    row["forks"] = json!({"origem":"fixture","instancia":instance,"preload":false,
                        "fgPorVersao":id=="fork-clancy-v1-7-5","prefixo":"LARP"});
                }
            }
            if has_separate_anr_recipe(id) {
                let folder = root.join("fg/anr-local");
                let variant = folder.join(id).join(&sha).join("bin");
                put(&variant.join(format!("{id}-anr.exe")), b"fixture");
                let mut files = json!({});
                for name in [
                    "D3D12/D3D12Core.dll",
                    "dlss/nvngx_dlss.dll",
                    "dlss/nvngx_dlssg.dll",
                ] {
                    put(&variant.join(name), b"fixture");
                    files[name] = json!(sha);
                }
                put(
                    &folder.join(format!("{id}.json")),
                    json!({"baseCommit":commit,"baseSha256":sha,
                    "commit":commit,"sha256":sha,"dllSha256":sha,"arquivos":files})
                    .to_string(),
                );
            }
            let mut caps = json!({"fields":{},"backends":{"anr":[],"uniform":[],"streamline":[],
                "xefg-sdk-3.0.2":[],"frame_warp":["streamline/sl.reflex.dll"]},
                "fg_limits":{"dlss":4,"xess":2,"fsr":2,"mvfg":6}});
            for (key, values) in [
                ("frame_generator", "dlss fsr mvfg xess xefg"),
                ("upscaler", "dlss xess fsr off"),
                ("frame_generation", "off 2x 3x 4x 6x"),
                ("reflex", "off on boost"),
                ("frame_warp", "off on"),
                ("ray_reconstruction", "off on"),
                ("performance_hud", "off compact detailed"),
            ] {
                caps["fields"][key] =
                    json!({"key":key,"values":values.split_whitespace().collect::<Vec<_>>()});
            }
            if id == "fork-vodka-v0-4-8" {
                caps["fg_limits"].as_object_mut().unwrap().remove("mvfg");
            }
            builds[&commit] = caps;
            entries.push(row);
        }
        put(&paths.catalog_path, serde_json::to_vec(&entries).unwrap());
        put(
            &root.join("capacidades-builds.json"),
            json!({"builds":builds}).to_string(),
        );
    }
}
impl Drop for Workspace {
    fn drop(&mut self) {
        fs::remove_dir_all(&self.root).unwrap();
    }
}
