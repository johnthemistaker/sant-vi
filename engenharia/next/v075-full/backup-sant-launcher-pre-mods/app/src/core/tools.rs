//! Ferramentas locais da Next. As operações de sistema e de disco rodam no worker.
use super::launcher::{hash_file, inspect_processes, wide};
use super::manifest::check_no_reparse;
use super::model::{Res, VersionEntry};
use std::ffi::{OsStr, OsString};
use std::fs::{self, File};
use std::io::{Read, Seek, SeekFrom};
use std::os::windows::{ffi::OsStringExt, process::CommandExt};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::ptr::{null, null_mut};
use windows_sys::Win32::{
    Foundation::*,
    System::{Power::*, Registry::*, SystemInformation::GetSystemDirectoryW, Threading::*},
    UI::{Shell::*, WindowsAndMessaging::*},
};

const HEAP: &str = r"C:\Sant-VI-dev\Sant-VI-Next\Configurar Shader Heap NVIDIA (Admin).cmd";
const GRAPHICS: &str = r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers";
pub const PREPARE_LOG: &str = "logs/prepare.log";

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Tdr {
    #[default]
    Unknown,
    Default,
    Seconds(u32),
}

impl Tdr {
    fn parse(status: u32, kind: u32, bytes: &[u8]) -> Self {
        match status {
            ERROR_FILE_NOT_FOUND => Self::Default,
            ERROR_SUCCESS if kind == REG_DWORD && bytes.len() == 4 => {
                Self::Seconds(u32::from_le_bytes(bytes.try_into().unwrap()))
            }
            _ => Self::Unknown,
        }
    }
    pub fn label(self) -> String {
        match self {
            Self::Default => "2 s (padrão do Windows)".into(),
            Self::Seconds(n) => format!("{n} s"),
            Self::Unknown => "Leitura indisponível".into(),
        }
    }
    fn read() -> Self {
        let mut bytes = [0u8; 4];
        let mut size = 4;
        let mut kind = 0;
        let status = unsafe {
            RegGetValueW(
                HKEY_LOCAL_MACHINE,
                wide(GRAPHICS.as_ref()).as_ptr(),
                windows_sys::w!("TdrDelay"),
                RRF_RT_REG_DWORD,
                &mut kind,
                bytes.as_mut_ptr().cast(),
                &mut size,
            )
        };
        Self::parse(status, kind, bytes.get(..size as usize).unwrap_or_default())
    }
}

#[derive(Debug, PartialEq, Eq, Default)]
pub enum Diagnosis {
    #[default]
    NoSession,
    Gpu,
    Storage,
    Memory,
    Clean,
    Unknown,
}
impl Diagnosis {
    pub fn message(&self) -> &'static str {
        match self {
            Self::NoSession => "Ainda não há uma sessão da Next para analisar.",
            Self::Gpu => {
                "O Windows perdeu a comunicação com a GPU. Pode ter ocorrido uma reinicialização do driver. Confira Shader Heap NVIDIA 2048 MiB e, se necessário, TDR 10 s em NVIDIA e TDR."
            }
            Self::Storage => {
                "Falha de leitura de arquivos. Verifique a unidade de armazenamento e a integridade dos pacotes do jogo."
            }
            Self::Memory => {
                "Memória insuficiente. Confira o uso de VRAM e RAM e o arquivo de paginação do Windows."
            }
            Self::Clean => "OK · A sessão terminou sem erros.",
            Self::Unknown => {
                "Sem conclusão. A partida pode estar em andamento ou o registro ficou incompleto. Consulte Sessões e logs."
            }
        }
    }
}

fn classify(log: &str, code: Option<i64>) -> Diagnosis {
    let lower = log.to_ascii_lowercase();
    if matches!(
        code,
        Some(-2005270523 | -2005270522 | 0x887A0005 | 0x887A0006)
    ) || [
        "0x887a0005",
        "0x887a0006",
        "-2005270523",
        "-2005270522",
        "device removed",
        "dxgi_error_device_hung",
        "dxgi_error_device_removed",
    ]
    .iter()
    .any(|x| lower.contains(x))
    {
        return Diagnosis::Gpu;
    }
    if matches!(code, Some(-2147024882 | 0x8007000e))
        || [
            "e_outofmemory",
            "0x8007000e",
            "out of memory",
            "out of video memory",
            "out of vram",
        ]
        .iter()
        .any(|x| lower.contains(x))
    {
        return Diagnosis::Memory;
    }
    if lower.lines().any(|line| {
        [
            "packs.rpf",
            ".rpf",
            "directstorage",
            "dstorage",
            "archive",
            "disk read",
        ]
        .iter()
        .any(|key| line.contains(key))
            && [
                "fail",
                "error",
                "corrupt",
                "cannot",
                "could not",
                "not found",
                "denied",
                "short read",
                "unexpected eof",
                "falha",
                "erro de leitura",
            ]
            .iter()
            .any(|key| line.contains(key))
    }) {
        return Diagnosis::Storage;
    }
    if code == Some(0)
        || (code.is_none()
            && [
                "title exited with 0",
                "exit code: 0",
                "clean exit",
                "title: ending",
            ]
            .iter()
            .any(|x| lower.contains(x)))
    {
        Diagnosis::Clean
    } else {
        Diagnosis::Unknown
    }
}

fn tail(path: &Path) -> String {
    const LIMIT: u64 = 128 * 1024;
    let mut data = vec![];
    let Ok(mut file) = File::open(path) else {
        return String::new();
    };
    let Ok(size) = file.metadata().map(|m| m.len()) else {
        return String::new();
    };
    if file
        .seek(SeekFrom::Start(size.saturating_sub(LIMIT)))
        .is_ok()
    {
        let _ = file.take(LIMIT).read_to_end(&mut data);
    }
    String::from_utf8_lossy(&data).into_owned()
}

fn latest(dir: &Path) -> (String, Diagnosis) {
    let Some(folder) = fs::read_dir(dir)
        .ok()
        .into_iter()
        .flatten()
        .flatten()
        .filter(|e| e.file_type().is_ok_and(|ty| ty.is_dir()))
        .max_by_key(|e| e.file_name())
    else {
        return Default::default();
    };
    // A Next nomeia as sessões AAAAMMDD-HHMMSS-mmm-pid. Copiar logs antigos altera mtime.
    let path = folder.path();
    let metadata = tail(&path.join("sessao-resultado.json"));
    let code = serde_json::from_str::<serde_json::Value>(metadata.trim_start_matches('\u{feff}'))
        .ok()
        .and_then(|v| v["codigo_de_saida"].as_i64());
    let logs = format!(
        "{}\n{}",
        tail(&path.join("play.log.err")),
        tail(&path.join("play.log"))
    );
    let mut label = folder.file_name().to_string_lossy().into_owned();
    if let Some(code) = code {
        label.push_str(&format!(" · saída {code}"));
    }
    (label, classify(&logs, code))
}

fn power_saver() -> bool {
    unsafe {
        let mut battery: SYSTEM_POWER_STATUS = std::mem::zeroed();
        if GetSystemPowerStatus(&mut battery) != 0 && battery.SystemStatusFlag == 1 {
            return true;
        }
        let mut scheme = null_mut();
        if PowerGetActiveScheme(null_mut(), &mut scheme) != 0 || scheme.is_null() {
            return false;
        }
        let current = *scheme;
        LocalFree(scheme.cast());
        let saver = windows_sys::core::GUID::from_u128(0xa1841308_3541_4fab_bc81_f71556f20b4a);
        (current.data1, current.data2, current.data3, current.data4)
            == (saver.data1, saver.data2, saver.data3, saver.data4)
    }
}

pub fn warning(rtss: bool, multiplier: &str, saver: bool) -> Option<&'static str> {
    let fg = multiplier
        .strip_suffix('x')
        .and_then(|n| n.parse::<u8>().ok())
        .is_some_and(|n| n > 1);
    match (rtss && fg, saver) {
        (true, true) => Some(
            "RivaTuner pode interferir na geração de quadros. A economia de energia também pode reduzir o desempenho.",
        ),
        (true, false) => Some(
            "RivaTuner (RTSS) pode interferir na geração de quadros. Se houver travamentos, feche o RTSS.",
        ),
        (false, true) => {
            Some("A economia de energia do Windows pode reduzir o desempenho do jogo.")
        }
        _ => None,
    }
}

#[derive(Default)]
pub struct Environment {
    pub saver: bool,
    pub tdr: Tdr,
    pub session: String,
    pub diagnosis: Diagnosis,
    pub has_log: bool,
    pub progress: Option<(u64, u64)>,
}
impl Environment {
    pub fn read(root: &Path, preparing: bool) -> Self {
        let (session, diagnosis) = latest(&root.join("sessoes/sant-vi-next"));
        Self {
            saver: power_saver(),
            tdr: Tdr::read(),
            session,
            diagnosis,
            has_log: root.join(PREPARE_LOG).is_file(),
            progress: preparing
                .then(|| counts(&tail(&root.join(PREPARE_LOG)), "PROGRESS"))
                .flatten(),
        }
    }
}

pub fn is_game(name: &str) -> bool {
    matches!(
        name,
        "santvi.exe" | "vodka.exe" | "game_scarlett_master.exe"
    )
}

unsafe extern "system" fn close_window(window: HWND, pid: LPARAM) -> BOOL {
    let mut owner = 0;
    unsafe {
        GetWindowThreadProcessId(window, &mut owner);
        if owner == pid as u32 && IsWindowVisible(window) != 0 {
            PostMessageW(window, WM_CLOSE, 0, 0);
        }
    }
    1
}

pub fn stop(games: Vec<(u32, String)>) -> Res<String> {
    for (pid, name) in games {
        if !is_game(&name) {
            return Err("Processo fora da lista de jogos.".into());
        }
        // O handle fixa a identidade durante o pedido de fechamento e a espera.
        unsafe {
            let h = OpenProcess(
                PROCESS_TERMINATE | PROCESS_SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION,
                0,
                pid,
            );
            if h.is_null() {
                if GetLastError() == ERROR_INVALID_PARAMETER {
                    continue;
                }
                return Err(format!(
                    "Não foi possível acessar {name} · {}",
                    std::io::Error::last_os_error()
                ));
            }
            let mut path = [0u16; 32768];
            let mut len = path.len() as u32;
            let matches = QueryFullProcessImageNameW(h, 0, path.as_mut_ptr(), &mut len) != 0
                && Path::new(&OsString::from_wide(&path[..len as usize]))
                    .file_name()
                    .is_some_and(|n| n.eq_ignore_ascii_case(OsStr::new(&name)));
            if !matches {
                CloseHandle(h);
                return Err("O processo mudou. Confira o jogo aberto.".into());
            }
            EnumWindows(Some(close_window), pid as isize);
            if WaitForSingleObject(h, 4000) == WAIT_TIMEOUT {
                TerminateProcess(h, 1);
            }
            let done = WaitForSingleObject(h, 1500) == WAIT_OBJECT_0;
            CloseHandle(h);
            if !done {
                return Err(format!("Não foi possível encerrar {name}."));
            }
        }
    }
    Ok("Jogo encerrado.".into())
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Admin {
    Heap,
    Increase,
    Restore,
}
impl Admin {
    pub fn available(self, tdr: Tdr) -> bool {
        match self {
            Self::Heap => true,
            Self::Increase => matches!(tdr, Tdr::Default | Tdr::Seconds(0..=9)),
            Self::Restore => matches!(tdr, Tdr::Seconds(_)),
        }
    }
    fn args(self) -> String {
        match self {
            Self::Increase => format!(r"add HKLM\{GRAPHICS} /v TdrDelay /t REG_DWORD /d 10 /f"),
            Self::Restore => format!(r"delete HKLM\{GRAPHICS} /v TdrDelay /f"),
            Self::Heap => String::new(),
        }
    }
    pub fn run(self) -> Res<String> {
        if inspect_processes().runtime_running {
            return Err("Feche o jogo antes de configurar o driver.".into());
        }
        if self == Self::Heap {
            let script = Path::new(HEAP);
            if !script.is_file() {
                return Err(format!("Arquivo não encontrado · {HEAP}"));
            }
            let result = unsafe {
                ShellExecuteW(
                    null_mut(),
                    windows_sys::w!("runas"),
                    wide(script.as_os_str()).as_ptr(),
                    null(),
                    wide(script.parent().unwrap().as_os_str()).as_ptr(),
                    SW_SHOWNORMAL,
                )
            };
            if result as isize <= 32 {
                return Err("Elevação cancelada ou indisponível. Confira o UAC.".into());
            }
            return Ok("Ferramenta aberta. Confira o resultado na janela do perfil NVIDIA e feche-a antes de jogar.".into());
        }
        if !self.available(Tdr::read()) {
            return Err(
                "O valor de TdrDelay mudou ou está indisponível. Confira o diagnóstico.".into(),
            );
        }
        let mut system = [0u16; 260];
        let n = unsafe { GetSystemDirectoryW(system.as_mut_ptr(), system.len() as u32) } as usize;
        if n == 0 || n >= system.len() {
            return Err("Pasta do Windows indisponível.".into());
        }
        let program = PathBuf::from(OsString::from_wide(&system[..n])).join("reg.exe");
        let program = wide(program.as_os_str());
        let args = wide(OsStr::new(&self.args()));
        unsafe {
            // A variante Ex permite verificar a saída de reg.exe depois da elevação.
            let mut info: SHELLEXECUTEINFOW = std::mem::zeroed();
            info.cbSize = std::mem::size_of_val(&info) as u32;
            info.fMask = SEE_MASK_NOCLOSEPROCESS | SEE_MASK_NOASYNC;
            info.lpVerb = windows_sys::w!("runas");
            info.lpFile = program.as_ptr();
            info.lpParameters = args.as_ptr();
            info.nShow = SW_HIDE;
            if ShellExecuteExW(&mut info) == 0 || info.hProcess.is_null() {
                return Err(format!(
                    "Elevação não concluída · {}",
                    std::io::Error::last_os_error()
                ));
            }
            let mut code = 1;
            let done = WaitForSingleObject(info.hProcess, 30000) == WAIT_OBJECT_0
                && GetExitCodeProcess(info.hProcess, &mut code) != 0;
            CloseHandle(info.hProcess);
            if !done || code != 0 {
                return Err("O Windows não confirmou a alteração de TdrDelay.".into());
            }
        }
        let expected = if self == Self::Restore {
            Tdr::Default
        } else {
            Tdr::Seconds(10)
        };
        if Tdr::read() != expected {
            return Err("TdrDelay não corresponde ao valor solicitado.".into());
        }
        Ok(format!(
            "TdrDelay · {}. Reinicie o Windows para aplicar.",
            expected.label()
        ))
    }
}

fn prepare_command(entry: &VersionEntry) -> Res<Command> {
    let exe = Path::new(&entry.exe);
    if !entry.is_sant_vi_next()
        || !exe.is_absolute()
        || !exe
            .file_name()
            .is_some_and(|n| n.eq_ignore_ascii_case(OsStr::new("SantVi.exe")))
    {
        return Err("Selecione uma instalação da Next com SantVi.exe.".into());
    }
    let mut cmd = Command::new(exe);
    cmd.current_dir(exe.parent().unwrap())
        .arg("prepare-shaders")
        .creation_flags(0x08000000)
        .stdin(Stdio::null());
    for (key, _) in std::env::vars_os() {
        if key
            .to_string_lossy()
            .to_ascii_uppercase()
            .starts_with("LARP_")
        {
            cmd.env_remove(key);
        }
    }
    for key in [
        "LARP_CACHE_DIR",
        "LARP_SHADER_REPLACE",
        "LARP_GAME_DIR",
        "LARP_DATA_DIR",
    ] {
        let value = if key == "LARP_CACHE_DIR" {
            entry.cache.as_str()
        } else {
            entry.ambiente.get(key).map_or("", String::as_str)
        };
        if !Path::new(value).is_absolute() {
            return Err(format!("Caminho inválido para {key} no catálogo."));
        }
        cmd.env(key, value);
    }
    Ok(cmd)
}

pub fn prepare(root: PathBuf, entry: VersionEntry) -> Res<String> {
    let mut cmd = prepare_command(&entry)?;
    if !hash_file(Path::new(&entry.exe))?.eq_ignore_ascii_case(&entry.sha256) {
        return Err("O executável mudou. Recarregue o catálogo.".into());
    }
    if inspect_processes().runtime_running {
        return Err("Feche o jogo para preparar os shaders.".into());
    }
    let log = root.join(PREPARE_LOG);
    check_no_reparse(&log)?;
    fs::create_dir_all(log.parent().unwrap()).map_err(|e| e.to_string())?;
    let file = File::create(&log).map_err(|e| format!("{} · {e}", log.display()))?;
    run_preparation(&mut cmd, file, &log)
}

fn counts(text: &str, prefix: &str) -> Option<(u64, u64)> {
    text.lines().rev().find_map(|line| {
        let mut fields = line.split_whitespace();
        if fields.next()? != prefix {
            return None;
        }
        let (n, total) = fields.next()?.split_once('/')?;
        let n = n.parse().ok()?;
        let total = total.parse().ok()?;
        (n <= total).then_some((n, total))
    })
}

fn run_preparation(cmd: &mut Command, file: File, log: &Path) -> Res<String> {
    let status = cmd
        .stdout(file.try_clone().map_err(|e| e.to_string())?)
        .stderr(file)
        .status()
        .map_err(|e| format!("Não foi possível preparar shaders · {e}"))?;
    if status.success() {
        let output = tail(log);
        if output.lines().any(|l| l.contains("shader cache errors.")) {
            return Err("Erros ao gravar o cache · saída 0. Consulte prepare.log.".into());
        }
        match counts(&output, "prepared") {
            Some((0, _)) => Err("Nenhum shader preparado · saída 0. Consulte prepare.log.".into()),
            Some((n, total)) => Ok(format!("Shaders preparados · {n}/{total} · saída 0")),
            None => Ok("Preparação encerrada · saída 0. Confira a contagem em prepare.log.".into()),
        }
    } else {
        Err(format!(
            "Preparação interrompida · {status}. Consulte prepare.log."
        ))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::launcher::fixture::Workspace;

    #[test]
    fn registry_distinguishes_missing_zero_explicit_and_unreadable_values() {
        assert_eq!(
            Tdr::parse(ERROR_FILE_NOT_FOUND, 0, &[]).label(),
            "2 s (padrão do Windows)"
        );
        for n in [0u32, 2, 10, 256, u32::MAX] {
            assert_eq!(
                Tdr::parse(ERROR_SUCCESS, REG_DWORD, &n.to_le_bytes()).label(),
                format!("{n} s")
            );
        }
        assert_eq!(Tdr::parse(ERROR_ACCESS_DENIED, 0, &[]), Tdr::Unknown);
        assert_eq!(Tdr::parse(ERROR_SUCCESS, REG_SZ, &[1; 4]), Tdr::Unknown);
        assert_eq!(Tdr::parse(ERROR_SUCCESS, REG_DWORD, &[1; 3]), Tdr::Unknown);
    }

    #[test]
    fn admin_targets_only_tdr_delay_and_never_lowers_a_longer_timeout() {
        assert_eq!(
            Admin::Increase.args(),
            r"add HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers /v TdrDelay /t REG_DWORD /d 10 /f"
        );
        assert_eq!(
            Admin::Restore.args(),
            r"delete HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers /v TdrDelay /f"
        );
        assert!(Admin::Increase.available(Tdr::Default));
        assert!(!Admin::Increase.available(Tdr::Seconds(15)));
        assert!(!Admin::Restore.available(Tdr::Default));
        assert!(Admin::Restore.available(Tdr::Seconds(10)));
        assert!(!Admin::Restore.available(Tdr::Unknown));
        assert_eq!(
            HEAP,
            r"C:\Sant-VI-dev\Sant-VI-Next\Configurar Shader Heap NVIDIA (Admin).cmd"
        );
    }

    #[test]
    fn game_allowlist_excludes_launcher_and_other_tools() {
        for name in ["santvi.exe", "vodka.exe", "game_scarlett_master.exe"] {
            assert!(is_game(name))
        }
        for name in [
            "sant launcher.exe",
            "sant launcher.new.exe",
            "rtss.exe",
            "pwsh.exe",
            "clancy.exe",
            "santvi.exe.bak",
        ] {
            assert!(!is_game(name))
        }
    }

    #[test]
    fn gpu_crash_markers_take_precedence_over_shutdown() {
        for text in [
            "0x887A0005",
            "0x887a0006",
            "-2005270523",
            "DEVICE REMOVED",
            "DXGI_ERROR_DEVICE_HUNG",
        ] {
            assert_eq!(
                classify(&format!("{text}\ntitle: ending"), Some(0)),
                Diagnosis::Gpu
            );
        }
        assert_eq!(classify("", Some(-2005270523)), Diagnosis::Gpu);
    }

    #[test]
    fn storage_memory_clean_and_incomplete_are_distinct() {
        for text in [
            "Failed to read packs.rpf",
            "DirectStorage error",
            "archive read failure",
        ] {
            assert_eq!(classify(text, None), Diagnosis::Storage);
        }
        assert_eq!(classify("E_OUTOFMEMORY", None), Diagnosis::Memory);
        assert_eq!(classify("out of video memory", None), Diagnosis::Memory);
        assert_eq!(
            classify("DirectStorage initialized\nopened packs.rpf", Some(0)),
            Diagnosis::Clean
        );
        assert_eq!(classify("title exited with 0", None), Diagnosis::Clean);
        assert_eq!(classify("title: ending", Some(1)), Diagnosis::Unknown);
        assert_eq!(classify("", None), Diagnosis::Unknown);
    }

    #[test]
    fn latest_session_uses_bounded_tails_of_both_streams_and_exit_file() {
        let fixture = Workspace::new();
        let root = fixture.root.join("sessions");
        assert_eq!(latest(&root).1, Diagnosis::NoSession);
        let dir = root.join("20261215-161111-226-30176");
        fs::create_dir_all(&dir).unwrap();
        fs::create_dir(root.join("20261214-222252-978-40104")).unwrap();
        fs::write(
            dir.join("play.log.err"),
            format!("device removed{}\n", "x".repeat(150000)),
        )
        .unwrap();
        fs::write(dir.join("play.log"), "Failed to read packs.rpf").unwrap();
        assert_eq!(latest(&root).1, Diagnosis::Storage);
        fs::write(dir.join("play.log"), "").unwrap();
        fs::write(
            dir.join("sessao-resultado.json"),
            "\u{feff}{\"codigo_de_saida\":0}",
        )
        .unwrap();
        assert_eq!(latest(&root).1, Diagnosis::Clean);
        fs::write(dir.join("play.log.err"), "E_OUTOFMEMORY").unwrap();
        assert_eq!(latest(&root).1, Diagnosis::Memory);
    }

    #[test]
    fn warnings_require_rtss_with_fg_or_a_power_saver() {
        for off in ["off", "default", "1x", ""] {
            assert_eq!(warning(true, off, false), None)
        }
        for on in ["2x", "3x", "4x", "6x"] {
            assert!(warning(true, on, false).unwrap().contains("RivaTuner"));
            assert_eq!(warning(false, on, false), None);
        }
        assert!(warning(false, "off", true).unwrap().contains("energia"));
        let both = warning(true, "2x", true).unwrap();
        assert!(both.contains("RivaTuner") && both.contains("energia"));
    }

    #[test]
    fn offline_command_is_exact_and_uses_only_catalog_paths() {
        let fixture = Workspace::new();
        let mut entry = fixture.paths.snapshot().unwrap().versions.remove(0).entry;
        entry.cache = fixture.root.join("meu cache").display().to_string();
        let cmd = prepare_command(&entry).unwrap();
        assert_eq!(cmd.get_program(), OsStr::new(&entry.exe));
        assert_eq!(cmd.get_current_dir(), Path::new(&entry.exe).parent());
        assert!(cmd.get_args().eq([OsStr::new("prepare-shaders")]));
        let vars = cmd
            .get_envs()
            .filter_map(|(k, v)| v.map(|v| (k, v)))
            .collect::<std::collections::BTreeMap<_, _>>();
        assert_eq!(vars.len(), 4);
        assert_eq!(vars[OsStr::new("LARP_CACHE_DIR")], OsStr::new(&entry.cache));
        for key in ["LARP_GAME_DIR", "LARP_DATA_DIR", "LARP_SHADER_REPLACE"] {
            assert_eq!(vars[OsStr::new(key)], OsStr::new(&entry.ambiente[key]));
        }
        entry.ambiente.remove("LARP_DATA_DIR");
        assert!(prepare_command(&entry).is_err());
        entry.id = "foreign".into();
        assert!(prepare_command(&entry).is_err());
    }

    #[test]
    fn shader_progress_and_empty_results() {
        assert_eq!(
            counts("PROGRESS 10/12\nPROGRESS 11/12\nPROGRESS 12/", "PROGRESS"),
            Some((11, 12))
        );
        assert_eq!(counts("PROGRESS 13/12", "PROGRESS"), None);
        assert_eq!(
            counts(
                "prepared     0/0 shaders (no shader containers found)",
                "prepared"
            ),
            Some((0, 0))
        );
        assert_eq!(
            counts("prepared     80/100 shaders (20 skipped)", "prepared"),
            Some((80, 100))
        );
    }

    #[test]
    fn log_captures_both_streams_and_reports_nonzero_exit() {
        let fixture = Workspace::new();
        let path = fixture.root.join(PREPARE_LOG);
        fs::create_dir_all(path.parent().unwrap()).unwrap();
        // Use a deterministic stand-in. No PowerShell, runtime, driver or game.
        let run = |code: u32| {
            let mut cmd = Command::new("cmd.exe");
            cmd.args(["/D", "/C"]).raw_arg(format!(
                "echo prepared 3/4 shaders & echo stderr-marker 1>&2 & exit /b {code}"
            ));
            run_preparation(&mut cmd, File::create(&path).unwrap(), &path)
        };
        assert!(run(0).unwrap().contains("3/4"));
        let text = tail(&path);
        assert!(text.contains("prepared 3/4") && text.contains("stderr-marker"));
        assert!(run(7).is_err());
    }
}
