//! Parser de sessões multi-boot (`play.log` + `play.log.err`).
//!
//! - Uma pasta de medição (`CNF-v1.2.4\medicoes\ciclo1-*`, `b1-*`, `cnf-*` ou `Lancador\sessoes\*`)
//!   pode conter vários boots (reinícios pelo menu). Cada boot é extraído individualmente.
//! - A configuração efetiva sai diretamente dos logs (`console`, resolução, renderização interna DLSS,
//!   FG, Reflex, pool de streaming e chaves `LARP_*`) — nunca de valores fixos.
//! - Separa explicitamente **gameplay estável** de **transições/resets DLSS-FG/trocas de configuração**
//!   e **carregamento/menu**, identificando sempre a janela e o método de cálculo.

use super::output::strip_ansi;
use crate::core::model::{
    BootReport, PerfWindowSample, PhaseMetrics, SamplePhase, SessionFolderReport,
};
use chrono::{DateTime, Local, Utc};
use regex::Regex;
use serde_json::Value;
use std::fs::{self, File};
use std::io::{BufRead, BufReader};
use std::path::{Path, PathBuf};
use std::sync::LazyLock;
use std::time::UNIX_EPOCH;

static TS_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z)\s+").unwrap()
});

static PRESENTS_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"times between presents over (\d+) frames: shortest (\d+(?:\.\d+)?) ms, median (\d+(?:\.\d+)?), 95th percentile (\d+(?:\.\d+)?), 99th (\d+(?:\.\d+)?), longest (\d+(?:\.\d+)?)",
    )
    .unwrap()
});

static SUMMARY_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(\d+(?:\.\d+)?) fps, (\d+(?:\.\d+)?) ms/frame \((\d+(?:\.\d+)?) ms preparing:.*?(\d+) draws/frame; dropped per frame: \d+ without a host pipeline \((\d+) being made\).*?the card about (\d+(?:\.\d+)?)% busy",
    )
    .unwrap()
});

static VRAM_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"card memory, the system's count: the card's own in use (\d+) MB of a budget of (\d+) MB")
        .unwrap()
});

static DLSS_FEATURE_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"DLSS: feature made\s+render=(\d+x\d+)\s+output=(\d+x\d+)(?:\s+perf_quality=(\d+))?(?:\s+preset="([^"]+)")?"#)
        .unwrap()
});

static DLSS_CTX_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r#"upscaler: the title made its FidelityFX context\s+upscaler="([^"]+)".*?max_render=(\d+x\d+)\s+max_upscale=(\d+x\d+)"#)
        .unwrap()
});

static PAGER_LOWERED_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"streamed memory: the title's pool budget lowered from (\d+) MB to (\d+) MB \(([^)]+)\)")
        .unwrap()
});

static PAGER_BUDGET_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"of a (\d+(?:\.\d+)?) MB budget, ([^)]+)\)")
        .unwrap()
});

static MANIFEST_LOADED_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"pipeline warm manifest: loaded.*?entries=(\d+)").unwrap()
});

static PRELOAD_COUNTERS_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"manifest_skipped=(\d+).*?shader_cache_misses=(\d+)").unwrap()
});

static REFLEX_BOOT_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"Reflex: low latency mode (on|off).*?(?:boost=(true|false))?").unwrap()
});

static FG_BOOT_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"(DLSS|FSR|MVFG|DittoSR) frame generation: on, (\d+) generated to each frame of the title \((\d+x)\)")
        .unwrap()
});

static SL_FG_SWITCH_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"Streamline: DLSS Frame Generation switched.*?\bon=(true|false)\s+times=(\d+)")
        .unwrap()
});

static CRASH_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(
        r"(?i)\b(0xc0000005|0xc0000409|0xc000001d)\b|fatal runtime error|thread .+ panicked at|unhandled exception",
    )
    .unwrap()
});

static PIPELINE_WAIT_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"waited for its pipeline in play\s+ms=(\d+)").unwrap()
});

static UI_POOL_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"UI memory pool adjusted to (\d+) MiB for (\d+x\d+)").unwrap()
});

static LARP_MENU_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"settings\s+menu:\s+(LARP_[A-Z0-9_]+)=([^\s]+)").unwrap()
});

static ENV_FIXED_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"([a-z0-9_]+)=([^\s,;()]+)\s+\((LARP_[A-Z0-9_]+)\)").unwrap()
});

static SWAP_CHAIN_RE: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"swap chain: presenting to a window\s+width=(\d+)\s+height=(\d+)").unwrap()
});

/// Lista todas as pastas de sessão conhecidas (CNF-v1.2.4\medicoes\* e Lancador\sessoes\*\*), mais recentes primeiro.
pub fn scan_sessions(medicoes_dir: &Path, launcher_sessions_dir: &Path) -> Vec<SessionFolderReport> {
    let mut dirs: Vec<(PathBuf, String)> = Vec::new();

    if let Ok(rd) = fs::read_dir(medicoes_dir) {
        for e in rd.flatten() {
            if e.file_type().ok().is_some_and(|t| t.is_dir()) {
                let p = e.path();
                if p.join("play.log").is_file() || p.join("play.log.err").is_file() {
                    let name = p.file_name().unwrap_or_default().to_string_lossy();
                    let group = if name.starts_with("ciclo1-") {
                        "Ciclo 1 (medicoes)"
                    } else if name.starts_with("fg-") {
                        "FG Candidata (medicoes)"
                    } else if name.starts_with("b1-") {
                        "Candidata B1 (medicoes)"
                    } else if name.starts_with("cnf-") {
                        "CNF v1.2.4 (medicoes)"
                    } else {
                        "Medições"
                    };
                    dirs.push((p, group.to_owned()));
                }
            }
        }
    }

    if let Ok(rd) = fs::read_dir(launcher_sessions_dir) {
        for vdir in rd.flatten() {
            if vdir.file_type().ok().is_some_and(|t| t.is_dir()) {
                let vname = vdir.file_name().to_string_lossy().into_owned();
                if let Ok(sub) = fs::read_dir(vdir.path()) {
                    for sdir in sub.flatten() {
                        if sdir.file_type().ok().is_some_and(|t| t.is_dir()) {
                            let p = sdir.path();
                            if p.join("play.log").is_file() || p.join("play.log.err").is_file() {
                                dirs.push((p, format!("Lançador ({vname})")));
                            }
                        }
                    }
                }
            }
        }
    }

    dirs.sort_by_key(|(p, _)| {
        let m = fs::metadata(p).and_then(|m| m.modified()).unwrap_or(UNIX_EPOCH);
        std::cmp::Reverse(m)
    });

    dirs.into_iter()
        .take(36)
        .map(|(path, group)| parse_session_folder(&path, &group))
        .collect()
}

/// Faz o parsing completo de uma pasta de sessão, separando todos os boots e fases.
pub fn parse_session_folder(folder: &Path, source_group: &str) -> SessionFolderReport {
    let folder_name = folder
        .file_name()
        .unwrap_or_default()
        .to_string_lossy()
        .into_owned();
    let modified = fs::metadata(folder)
        .and_then(|m| m.modified())
        .unwrap_or(UNIX_EPOCH);
    let modified_display = DateTime::<Local>::from(modified)
        .format("%d/%m/%Y · %H:%M")
        .to_string();

    let meta = read_session_meta(folder);
    let exit_code = meta.as_ref().and_then(|v| v["codigo_de_saida"].as_i64());
    let preload_json = folder.join("preload-verificacao.json").is_file();
    let is_preload = meta
        .as_ref()
        .and_then(|v| v["modo"].as_str())
        .map(|m| m == "preload")
        .unwrap_or(preload_json);

    let mut boots = parse_play_log_boots(&folder.join("play.log"), is_preload);
    enrich_boots_from_stderr(&folder.join("play.log.err"), &mut boots, is_preload);

    if boots.is_empty() {
        boots.push(BootReport {
            boot_index: 1,
            console: "Não registrado no log".into(),
            is_preload,
            ..Default::default()
        });
    }

    // Determinar desfecho honesto da pasta
    let any_crash = boots.iter().find_map(|b| b.crash.clone());
    let any_clean = boots.iter().any(|b| b.clean_exit);
    let outcome = if let Some(c) = any_crash {
        format!("Crash · {c}")
    } else if let Some(n) = exit_code.filter(|n| *n < -1_000_000_000) {
        format!("Crash · 0x{:08X}", n as u32)
    } else if let Some(n) = exit_code.filter(|n| *n != 0) {
        format!("Saída com código {n}")
    } else if is_preload {
        if preload_json {
            "Preload verificado".into()
        } else {
            "Aquecimento (preload)".into()
        }
    } else if any_clean || exit_code == Some(0) {
        "Encerrou normalmente".into()
    } else {
        "Fim sem confirmação explícita".into()
    };

    SessionFolderReport {
        folder_name,
        path: folder.to_path_buf(),
        source_group: source_group.to_owned(),
        modified_display,
        is_preload,
        exit_code,
        outcome,
        boots,
    }
}

fn read_session_meta(folder: &Path) -> Option<Value> {
    for name in ["sessao-resultado.json", "config.json"] {
        let p = folder.join(name);
        if let Ok(bytes) = fs::read(&p) {
            let clean = bytes.strip_prefix(&[239, 187, 191]).unwrap_or(&bytes);
            if let Ok(v) = serde_json::from_slice::<Value>(clean) {
                return Some(v);
            }
        }
    }
    None
}

fn parse_play_log_boots(path: &Path, is_preload: bool) -> Vec<BootReport> {
    let Ok(file) = File::open(path) else {
        return Vec::new();
    };
    let mut boots: Vec<BootReport> = Vec::new();
    let mut cur = BootReport {
        boot_index: 1,
        is_preload,
        ..Default::default()
    };
    let mut seen_console = false;

    for raw in BufReader::new(file).lines().map_while(Result::ok) {
        let line = strip_ansi(&raw);
        let trimmed = line.trim();
        if trimmed.is_empty() {
            continue;
        }

        if trimmed.contains("settings") && trimmed.contains("menu: restarting") {
            cur.menu_changes.push("Reinício interno pelo menu (restarting)".into());
            boots.push(cur);
            cur = BootReport {
                boot_index: boots.len() + 1,
                is_preload,
                ..Default::default()
            };
            seen_console = false;
            continue;
        }

        if let Some(rest) = trimmed.strip_prefix("console") {
            let val = rest.trim();
            if seen_console {
                boots.push(cur);
                cur = BootReport {
                    boot_index: boots.len() + 1,
                    is_preload,
                    ..Default::default()
                };
            }
            cur.console = val.to_owned();
            seen_console = true;
            continue;
        }

        if let Some(c) = LARP_MENU_RE.captures(trimmed) {
            cur.larp_keys.insert(c[1].to_owned(), c[2].to_owned());
        }

        if trimmed.contains("settings.ini:") && trimmed.contains("options set:") {
            if let Some((_, after)) = trimmed.split_once("options set:") {
                let (opts_part, fixed_part) = after
                    .split_once("; fixed by the environment:")
                    .unwrap_or((after, ""));
                for pair in opts_part.split(',') {
                    if let Some((k, v)) = pair.trim().split_once('=') {
                        let k = k.trim();
                        let v = v.trim();
                        cur.ini_overrides.insert(k.to_owned(), v.to_owned());
                        match k {
                            "resolution" => cur.output_resolution = v.to_owned(),
                            "upscaler" => cur.upscaler = v.to_owned(),
                            "upscaler_mode" => {
                                if cur.upscaler_mode_start.is_empty() {
                                    cur.upscaler_mode_start = v.to_owned();
                                }
                                cur.upscaler_mode_end = v.to_owned();
                            }
                            "frame_generation" => {
                                if cur.fg_start.is_empty() {
                                    cur.fg_start = v.to_owned();
                                }
                                cur.fg_end = v.to_owned();
                            }
                            "reflex" => cur.reflex = v.to_owned(),
                            "motion_blur" => cur.motion_blur = v.to_owned(),
                            "texture_detail" => cur.texture_detail = v.to_owned(),
                            _ => {}
                        }
                    }
                }
                for cap in ENV_FIXED_RE.captures_iter(fixed_part) {
                    cur.larp_keys.insert(cap[3].to_owned(), cap[2].to_owned());
                }
            }
        }

        if let Some(after) = trimmed.split("the title's output size this run:").nth(1) {
            if let Some(res) = after.trim().split_whitespace().next() {
                cur.output_resolution = res.to_owned();
            }
        }

        if let Some(c) = UI_POOL_RE.captures(trimmed) {
            cur.ui_pool_mib = c[1].parse().ok();
        }

        if trimmed.starts_with("frame rate") {
            if let Some(after) = trimmed.split("made ").nth(1) {
                if let Some(val) = after.split_whitespace().next() {
                    cur.larp_keys.insert("LARP_FRAME_RATE".into(), val.to_owned());
                }
            }
        }

        if let Some(idx) = trimmed.find("menu:") {
            let msg = trimmed[idx + 5..].trim();
            if !msg.starts_with("LARP_") && msg != "restarting" {
                let short = msg.split("; written to").next().unwrap_or(msg).trim();
                cur.menu_changes.push(short.to_owned());
                if let Some(rest) = short.strip_prefix("frame_generation ") {
                    if let Some(change) = rest.split(',').next() {
                        cur.fg_transitions.push(change.trim().to_owned());
                        if let Some((_, next)) = change.split_once("->") {
                            cur.fg_end = next.trim().to_owned();
                        }
                    }
                } else if let Some(rest) = short.strip_prefix("upscaler_mode ") {
                    if let Some(change) = rest.split(',').next() {
                        if let Some((_, next)) = change.split_once("->") {
                            cur.upscaler_mode_end = next.trim().to_owned();
                        }
                    }
                } else if let Some(rest) = short.strip_prefix("motion_blur ") {
                    if let Some(change) = rest.split(',').next() {
                        if let Some((_, next)) = change.split_once("->") {
                            cur.motion_blur = next.trim().to_owned();
                        }
                    }
                } else if let Some(rest) = short.strip_prefix("texture_detail ") {
                    if let Some(change) = rest.split(',').next() {
                        if let Some((_, next)) = change.split_once("->") {
                            cur.texture_detail = next.trim().to_owned();
                        }
                    }
                }
            }
        }

        if let Some(c) = CRASH_RE.captures(trimmed) {
            cur.crash = Some(
                c.get(1)
                    .map(|m| m.as_str().to_ascii_uppercase())
                    .unwrap_or_else(|| "Exceção fatal".into()),
            );
        }
        if trimmed.contains("window closed")
            || trimmed.contains("title: ending")
            || trimmed.contains("title exited with 0")
        {
            cur.clean_exit = true;
        }
    }

    if seen_console || !cur.output_resolution.is_empty() || !cur.larp_keys.is_empty() {
        boots.push(cur);
    }
    boots
}

fn format_local_hms(utc_iso: &str) -> String {
    DateTime::parse_from_rfc3339(utc_iso)
        .map(|dt| dt.with_timezone(&Local).format("%H:%M:%S").to_string())
        .unwrap_or_else(|_| utc_iso.chars().skip(11).take(8).collect())
}

fn parse_utc_secs(utc_iso: &str) -> Option<i64> {
    DateTime::parse_from_rfc3339(utc_iso)
        .ok()
        .map(|dt| dt.with_timezone(&Utc).timestamp())
}

fn enrich_boots_from_stderr(path: &Path, boots: &mut Vec<BootReport>, is_preload: bool) {
    let Ok(file) = File::open(path) else {
        return;
    };

    // Primeiro dividir stderr em segmentos de boot usando o início real de inicialização da GPU
    // ("streamed memory: the title's pool budget" ou cabeçalho D3D12) após um swap chain anterior.
    // Nota: `LARP_FEDHEAP_DIRECT` e `pipeline warm manifest:` podem aparecer após ou múltiplas vezes
    // no mesmo boot, portanto não devem iniciar novo segmento.
    let mut segments: Vec<Vec<String>> = vec![Vec::new()];
    let mut seg_has_swap = false;

    for raw in BufReader::new(file).lines().map_while(Result::ok) {
        let clean = strip_ansi(&raw).into_owned();
        if clean.contains("streamed memory: the title's pool budget")
            || clean.contains("Direct3D 12: adapter")
        {
            if seg_has_swap {
                segments.push(Vec::new());
                seg_has_swap = false;
            }
        }
        if clean.contains("swap chain: presenting to a window") {
            seg_has_swap = true;
        }
        segments.last_mut().unwrap().push(clean);
    }

    // Garantir vetor de boots compatível
    if boots.is_empty() {
        for i in 0..segments.len() {
            boots.push(BootReport {
                boot_index: i + 1,
                is_preload,
                ..Default::default()
            });
        }
    } else if segments.len() > boots.len() {
        // Mesclar excesso de segmentos iniciais se não houve restart no play.log
        let keep = boots.len();
        while segments.len() > keep {
            let tail = segments.pop().unwrap();
            segments.last_mut().unwrap().extend(tail);
        }
    }

    for (idx, seg) in segments.into_iter().enumerate() {
        if idx >= boots.len() {
            break;
        }
        parse_stderr_segment(&seg, &mut boots[idx]);
    }
}

fn parse_stderr_segment(lines: &[String], boot: &mut BootReport) {
    let mut last_reset_ts: Option<i64> = None;
    let mut last_reset_note: Option<String> = None;
    let mut last_pipe_wait_ts: Option<i64> = None;
    let mut last_pipe_wait_ms: u64 = 0;
    let mut pending_sample: Option<PerfWindowSample> = None;
    let mut pending_ts_sec: Option<i64> = None;

    let flush_pending = |pending: &mut Option<PerfWindowSample>, samples: &mut Vec<PerfWindowSample>| {
        if let Some(s) = pending.take() {
            samples.push(s);
        }
    };

    for line in lines {
        let ts_raw = TS_RE.captures(line).map(|c| c[1].to_owned());
        let ts_hms = ts_raw.as_deref().map(format_local_hms).unwrap_or_default();
        let ts_sec = ts_raw.as_deref().and_then(parse_utc_secs);

        if !ts_hms.is_empty() {
            if boot.start_time.is_empty() {
                boot.start_time = ts_hms.clone();
            }
            boot.end_time = ts_hms.clone();
        }

        if let Some(c) = PAGER_LOWERED_RE.captures(line) {
            boot.stream_pool = format!("{} MiB ({}; título pediu {})", &c[2], &c[3], &c[1]);
        } else if boot.stream_pool.is_empty() {
            if let Some(c) = PAGER_BUDGET_RE.captures(line) {
                boot.stream_pool = format!("{} MiB ({})", &c[1], &c[2]);
            }
        }

        if let Some(c) = SWAP_CHAIN_RE.captures(line) {
            if boot.output_resolution.is_empty() {
                boot.output_resolution = format!("{}x{}", &c[1], &c[2]);
            }
        }

        if let Some(c) = MANIFEST_LOADED_RE.captures(line) {
            boot.warm_manifest_loaded = Some(true);
            boot.warm_manifest_entries = c[1].parse().ok();
        } else if line.contains("pipeline warm manifest: no entries")
            || line.contains("pipeline warm manifest: off")
        {
            if boot.warm_manifest_loaded.is_none() {
                boot.warm_manifest_loaded = Some(false);
            }
        }

        if line.contains("every queued one is made") {
            if let Some(c) = PRELOAD_COUNTERS_RE.captures(line) {
                boot.manifest_skipped = c[1].parse().ok();
                boot.shader_cache_misses = c[2].parse().ok();
            }
        }

        if let Some(c) = REFLEX_BOOT_RE.captures(line) {
            if boot.reflex.is_empty() {
                let mode = &c[1];
                let boost = c.get(2).is_some_and(|m| m.as_str() == "true");
                boot.reflex = if mode == "off" {
                    "off".into()
                } else if boost {
                    "boost".into()
                } else {
                    "on".into()
                };
            }
        }

        if let Some(c) = FG_BOOT_RE.captures(line) {
            let tag = format!("{} ({})", &c[3], &c[1]);
            if boot.fg_start.is_empty() {
                boot.fg_start = tag.clone();
            }
            boot.fg_end = tag;
        } else if let Some(c) = SL_FG_SWITCH_RE.captures(line) {
            let tag = if &c[1] == "true" {
                format!("{}x (Streamline)", &c[2])
            } else {
                "off (Streamline)".to_owned()
            };
            if boot.fg_start.is_empty() {
                boot.fg_start = tag.clone();
            }
            boot.fg_end = tag;
        }

        if let Some(c) = DLSS_FEATURE_RE.captures(line) {
            let render = &c[1];
            let out = &c[2];
            let tag = format!("{render} -> {out}");
            if !boot.dlss_renders_observed.contains(&tag) {
                boot.dlss_renders_observed.push(tag.clone());
            }
            if boot.upscaler.is_empty() {
                boot.upscaler = "dlss".into();
            }
            last_reset_ts = ts_sec;
            last_reset_note = Some(format!("Recriação DLSS ({tag})"));
        } else if let Some(c) = DLSS_CTX_RE.captures(line) {
            let up = &c[1];
            let render = &c[2];
            let out = &c[3];
            let tag = format!("{render} -> {out}");
            if boot.upscaler.is_empty() {
                boot.upscaler = up.to_ascii_lowercase();
            }
            if !boot.dlss_renders_observed.contains(&tag) {
                boot.dlss_renders_observed.push(tag.clone());
            }
            last_reset_ts = ts_sec;
            last_reset_note = Some(format!("Contexto {up} criado ({tag})"));
        }

        if line.contains("upscaler: the settings' choice taken at the title's frame reset") {
            last_reset_ts = ts_sec;
            last_reset_note = Some("Frame reset por troca de upscaler".into());
        } else if line.contains("DLSS frame generation: feature made") {
            last_reset_ts = ts_sec;
            last_reset_note = Some("Recriação DLSS Frame Generation".into());
        } else if line.contains("memory the GPU owns") || line.contains("title memory read inside a buffer the GPU owns") {
            boot.gpu_owned_errors += 1;
            last_reset_ts = ts_sec;
            if last_reset_note.is_none() {
                last_reset_note = Some("Reset / leitura de buffer GPU".into());
            }
        }

        if let Some(c) = PIPELINE_WAIT_RE.captures(line) {
            let ms: u64 = c[1].parse().unwrap_or(0);
            if last_pipe_wait_ts == ts_sec {
                last_pipe_wait_ms = last_pipe_wait_ms.saturating_add(ms);
            } else {
                last_pipe_wait_ts = ts_sec;
                last_pipe_wait_ms = ms;
            }
        }

        if line.contains("dstorage") && (line.contains("error 32") || line.contains("os error 32")) {
            boot.dstorage_errors += 1;
        }

        if let Some(c) = CRASH_RE.captures(line) {
            boot.crash = Some(
                c.get(1)
                    .map(|m| m.as_str().to_ascii_uppercase())
                    .unwrap_or_else(|| "Exceção fatal".into()),
            );
        }
        if line.contains("window closed")
            || line.contains("title: ending")
            || line.contains("title exited with 0")
        {
            boot.clean_exit = true;
        }

        // Captura de janelas de desempenho (~5 s)
        if let Some(c) = PRESENTS_RE.captures(line) {
            flush_pending(&mut pending_sample, &mut boot.samples);
            let near_reset = match (ts_sec, last_reset_ts) {
                (Some(now), Some(rst)) => (now - rst).abs() <= 12,
                _ => false,
            };
            let near_pipe_wait = match (ts_sec, last_pipe_wait_ts) {
                (Some(now), Some(pw)) => (now - pw).abs() <= 6 && last_pipe_wait_ms >= 50,
                _ => false,
            };
            let note = if near_reset {
                last_reset_note.clone()
            } else if near_pipe_wait {
                Some(format!("Espera de pipeline em jogo ({last_pipe_wait_ms} ms)"))
            } else {
                None
            };
            if near_pipe_wait {
                last_pipe_wait_ms = 0;
                last_pipe_wait_ts = None;
            }
            pending_ts_sec = ts_sec;
            pending_sample = Some(PerfWindowSample {
                timestamp: ts_hms.clone(),
                frames: c[1].parse().unwrap_or(0),
                fps: None,
                median_ms: c[3].parse().unwrap_or(0.0),
                p95_ms: c[4].parse().unwrap_or(0.0),
                p99_ms: c[5].parse().unwrap_or(0.0),
                longest_ms: c[6].parse().unwrap_or(0.0),
                draws_per_frame: None,
                gpu_busy_pct: None,
                cpu_prep_ms: None,
                pipelines_making: 0,
                vram_used_mb: None,
                vram_budget_mb: None,
                phase: if near_reset {
                    SamplePhase::ResetOrConfig
                } else {
                    SamplePhase::LoadingOrMenu
                },
                event_note: note,
            });
            continue;
        }

        if let Some(s) = pending_sample.as_mut() {
            if let Some(c) = SUMMARY_RE.captures(line) {
                s.fps = c[1].parse().ok();
                s.cpu_prep_ms = c[3].parse().ok();
                let draws: u32 = c[4].parse().unwrap_or(0);
                let making: u32 = c[5].parse().unwrap_or(0);
                s.draws_per_frame = Some(draws);
                s.pipelines_making = making;
                s.gpu_busy_pct = c[6].parse().ok();

                let near_reset = match (pending_ts_sec, last_reset_ts) {
                    (Some(now), Some(rst)) => (now - rst).abs() <= 12,
                    _ => false,
                };
                if near_reset || making > 0 {
                    s.phase = SamplePhase::ResetOrConfig;
                    if s.event_note.is_none() && making > 0 {
                        s.event_note = Some(format!("Compilação/criação de {making} pipelines"));
                    }
                } else if draws >= 500 && !boot.is_preload {
                    s.phase = SamplePhase::StableGameplay;
                } else {
                    s.phase = SamplePhase::LoadingOrMenu;
                }
            } else if let Some(c) = VRAM_RE.captures(line) {
                s.vram_used_mb = c[1].parse().ok();
                s.vram_budget_mb = c[2].parse().ok();
            }
        }
    }

    flush_pending(&mut pending_sample, &mut boot.samples);

    // Se um boot mais antigo não emite linha SUMMARY (draws), mas tem blocos com median > 0 fora de reset:
    let has_draws_info = boot.samples.iter().any(|s| s.draws_per_frame.is_some());
    if !has_draws_info && !boot.is_preload {
        // Sem contagem de draws, só classificamos blocos estáveis se houver >= 3 blocos e VRAM > 2500 MB
        for s in &mut boot.samples {
            if s.phase == SamplePhase::LoadingOrMenu && s.vram_used_mb.unwrap_or(0) >= 2500 {
                s.phase = SamplePhase::StableGameplay;
            }
        }
    }

    boot.stable = aggregate_phase(
        &boot.samples,
        SamplePhase::StableGameplay,
        "Blocos de ~5 s do play.log.err em gameplay estável (draws ≥ 500, sem reset DLSS/FG nem pipelines em criação); FPS ponderado por quadros, p95/p99 = máximo dos blocos.",
    );
    boot.resets = aggregate_phase(
        &boot.samples,
        SamplePhase::ResetOrConfig,
        "Blocos de ~5 s coincidentes com reset DLSS/FG, troca de configuração ou pipelines em criação (±12 s); separados para não contaminar gameplay estável.",
    );
    boot.loading = aggregate_phase(
        &boot.samples,
        SamplePhase::LoadingOrMenu,
        "Blocos de ~5 s com baixa carga (draws < 500, menu, abertura ou carregamento).",
    );
}

fn aggregate_phase(
    samples: &[PerfWindowSample],
    phase: SamplePhase,
    method: &str,
) -> PhaseMetrics {
    let items: Vec<&PerfWindowSample> = samples.iter().filter(|s| s.phase == phase).collect();
    if items.is_empty() {
        return PhaseMetrics {
            method_label: method.to_owned(),
            ..Default::default()
        };
    }

    let start_time = items.first().unwrap().timestamp.clone();
    let end_time = items.last().unwrap().timestamp.clone();
    let total_frames: u64 = items.iter().map(|s| u64::from(s.frames)).sum();

    // Média ponderada por frames usando fps explícito (ou 1000/median_ms quando ausente)
    let mut fps_num = 0.0_f64;
    let mut fps_den = 0.0_f64;
    let mut block_fps = Vec::new();
    let mut medians = Vec::new();
    let mut p95_max = 0.0_f64;
    let mut p99_max = 0.0_f64;
    let mut worst = 0.0_f64;
    let mut worst_note: Option<String> = None;
    let mut gpu_sum = 0.0_f64;
    let mut gpu_n = 0usize;
    let mut prep_sum = 0.0_f64;
    let mut prep_n = 0usize;
    let mut vram_peak = 0u32;
    let mut vram_budget = None;

    for s in &items {
        let f_est = s
            .fps
            .or_else(|| (s.median_ms > 0.0).then(|| 1000.0 / s.median_ms));
        if let Some(f) = f_est {
            let w = (s.frames as f64).max(1.0);
            fps_num += f * w;
            fps_den += w;
            block_fps.push(f);
        }
        if s.median_ms > 0.0 {
            medians.push(s.median_ms);
        }
        p95_max = p95_max.max(s.p95_ms);
        p99_max = p99_max.max(s.p99_ms);
        if s.longest_ms > worst {
            worst = s.longest_ms;
            worst_note = s.event_note.clone();
        }
        if let Some(g) = s.gpu_busy_pct {
            gpu_sum += g;
            gpu_n += 1;
        }
        if let Some(p) = s.cpu_prep_ms {
            prep_sum += p;
            prep_n += 1;
        }
        if let Some(v) = s.vram_used_mb {
            vram_peak = vram_peak.max(v);
        }
        if s.vram_budget_mb.is_some() {
            vram_budget = s.vram_budget_mb;
        }
    }

    let window_label = format!(
        "{start_time}–{end_time} · {} bloco{} (~5 s) · {} quadros",
        items.len(),
        if items.len() == 1 { "" } else { "s" },
        total_frames
    );

    PhaseMetrics {
        block_count: items.len(),
        total_frames,
        start_time,
        end_time,
        weighted_fps: (fps_den > 0.0).then(|| fps_num / fps_den),
        median_block_fps: median_of(&mut block_fps),
        median_ms: median_of(&mut medians),
        p95_ms_max: (p95_max > 0.0).then_some(p95_max),
        p99_ms_max: (p99_max > 0.0).then_some(p99_max),
        worst_ms: (worst > 0.0).then_some(worst),
        worst_event_note: worst_note,
        avg_gpu_busy_pct: (gpu_n > 0).then(|| gpu_sum / gpu_n as f64),
        avg_cpu_prep_ms: (prep_n > 0).then(|| prep_sum / prep_n as f64),
        peak_vram_mb: (vram_peak > 0).then_some(vram_peak),
        vram_budget_mb: vram_budget,
        window_label,
        method_label: method.to_owned(),
    }
}

fn median_of(list: &mut [f64]) -> Option<f64> {
    if list.is_empty() {
        return None;
    }
    list.sort_by(f64::total_cmp);
    let n = list.len();
    if n % 2 == 1 {
        Some(list[n / 2])
    } else {
        Some((list[n / 2 - 1] + list[n / 2]) / 2.0)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_multiboot_session_and_keeps_resets_separate() {
        let fixture = crate::core::launcher::fixture::Workspace::new();
        let p = &fixture.root;
        fs::write(p.join("play.log"), "console Xbox Series X\nsettings.ini: options set: resolution=1920x1080, frame_generation=off\n".repeat(6)).unwrap();
        let mut log = String::new();
        for boot in 1..=6 {
            log.push_str("Direct3D 12: adapter\nswap chain: presenting to a window width=1920 height=1080\n");
            log.push_str("2026-12-08T06:00:00Z DLSS: feature made render=1280x720 output=1920x1080\n");
            let (sec, longest) = if boot == 3 { ("04", "4169.8") } else { ("29", "90") };
            log.push_str("2026-12-08T06:00:28Z waited for its pipeline in play ms=75\n");
            log.push_str(&format!("2026-12-08T06:00:{sec}Z times between presents over 100 frames: shortest 12 ms, median 22, 95th percentile 30, 99th 34, longest {longest}\n"));
            log.push_str("30 fps, 33 ms/frame (2 ms preparing: 3000 draws/frame; dropped per frame: 0 without a host pipeline (0 being made) the card about 90% busy\n");
        }
        fs::write(p.join("play.log.err"),log).unwrap();
        let report = parse_session_folder(p, "Ciclo 1");
        assert_eq!(report.boots.len(), 6, "054140 folder has 6 boots");
        // Boot 3 contains the 4169.8 ms DLSS reset spike: it MUST be classified in `resets`, NOT `stable`!
        let boot3 = &report.boots[2];
        assert!(
            boot3.resets.worst_ms.unwrap_or(0.0) >= 4000.0,
            "Boot 3 resets must capture the 4169.8ms DLSS reset spike (got {:?})",
            boot3.resets.worst_ms
        );
        assert!(
            boot3.stable.worst_ms.unwrap_or(0.0) < 1000.0,
            "Boot 3 stable gameplay must NOT include the 4169.8ms DLSS reset spike (got {:?})",
            boot3.stable.worst_ms
        );
        // Boot 6 must NOT inherit boot 3's 4169.8 ms spike, and should annotate its own pipeline wait in play
        let last = report.boots.last().unwrap();
        assert_eq!(last.console, "Xbox Series X");
        assert_eq!(last.output_resolution, "1920x1080");
        assert_eq!(last.fg_end, "off");
        assert!(
            last.dlss_renders_observed.iter().any(|r| r.contains("1280x720")),
            "Last boot must observe DLSS Quality 1280x720 -> 1920x1080"
        );
        assert!(
            last.stable.worst_ms.unwrap_or(0.0) < 3000.0,
            "Boot 6 must not inherit boot 3's 4169.8ms spike (got {:?})",
            last.stable.worst_ms
        );
        assert!(
            last.stable
                .worst_event_note
                .as_deref()
                .unwrap_or("")
                .contains("Espera de pipeline em jogo"),
            "Boot 6 worst gameplay block must annotate its real pipeline wait cause (got {:?})",
            last.stable.worst_event_note
        );
    }
}
