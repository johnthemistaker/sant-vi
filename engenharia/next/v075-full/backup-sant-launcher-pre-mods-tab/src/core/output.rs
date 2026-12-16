use regex::Regex;
use std::borrow::Cow;
use std::sync::LazyLock;

static ANSI: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"(?:\x1b\[|\u{009b})[0-?]*[ -/]*[@-~]", // CSI, including color codes
        r"|(?:\x1b\]|\u{009d})[^\x07\x1b\u{009c}]*(?:\x07|\x1b\\|\u{009c})", // OSC
        r"|\x1b[PX^_][^\x1b]*\x1b\\", // Control strings
        r"|\x1b[ -/]*[@-_]|\x1b",
    ))
    .unwrap()
});

static LEVEL: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(concat!(
        r"^\s*(?:\d{4}-\d\d-\d\dT\S+\s+)?",
        r"(?:\[(TRACE|DEBUG|INFO|WARN|ERROR)\]|(TRACE|DEBUG|INFO|WARN|ERROR)(?:\s|:|$))",
    ))
    .unwrap()
});

static FPS: LazyLock<Regex> = LazyLock::new(|| {
    Regex::new(r"\blarp_gpu::host:\s+([0-9]+(?:\.[0-9]+)?) fps,\s+[0-9.]+ ms/frame").unwrap()
});

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LogLevel {
    Plain,
    Trace,
    Debug,
    Info,
    Warn,
    Error,
}

pub fn strip_ansi(line: &str) -> Cow<'_, str> {
    ANSI.replace_all(line, "")
}

pub fn decode_line(bytes: &[u8], stderr: bool) -> (String, LogLevel) {
    let utf8 = String::from_utf8_lossy(bytes);
    let text = strip_ansi(utf8.trim_start_matches('\u{feff}').trim_end());
    let prefix = text.trim_start();
    let level = LEVEL.captures(prefix).and_then(|caps| caps.get(1).or_else(|| caps.get(2)));
    let level = match level.map(|m| m.as_str()) {
        Some("TRACE") => LogLevel::Trace,
        Some("DEBUG") => LogLevel::Debug,
        Some("INFO") => LogLevel::Info,
        Some("WARN") => LogLevel::Warn,
        Some("ERROR") => LogLevel::Error,
        _ if stderr && ["Erro:", "Write-Error:", "ParserError:", "ParameterBindingException:"]
            .iter().any(|label| prefix.starts_with(label)) => LogLevel::Error,
        _ => LogLevel::Plain,
    };
    (text.into_owned(), level)
}

pub fn fps_status(line: &str) -> Option<String> {
    let captures = FPS.captures(line)?;
    Some(format!("{} FPS", captures[1].replace('.', ",")))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn classifies_runtime_stderr_and_keeps_utf8_without_ansi() {
        for (name, expected) in [
            ("TRACE", LogLevel::Trace),
            ("DEBUG", LogLevel::Debug),
            ("INFO", LogLevel::Info),
            ("WARN", LogLevel::Warn),
            ("ERROR", LogLevel::Error),
        ] {
            let bytes = format!(
                "\x1b[2m2026-12-09T14:25:59.123Z\x1b[0m \x1b[32m{name}\x1b[0m larp_gpu::host: executável; texto ERROR\r\n"
            );
            let (line, level) = decode_line(bytes.as_bytes(), true);
            assert_eq!(level, expected);
            assert_eq!(line, format!("2026-12-09T14:25:59.123Z {name} larp_gpu::host: executável; texto ERROR"));
        }
    }

    #[test]
    fn ignores_unclassified_stderr_and_recognizes_powershell_errors() {
        assert_eq!(decode_line(b"texto de diagn\xc3\xb3stico", true).1, LogLevel::Plain);
        assert_eq!(decode_line(b"Erro: exce\xc3\xa7\xc3\xa3o", true).1, LogLevel::Error);
        assert_eq!(decode_line(b"ParserError: missing expression", true).1, LogLevel::Error);
        assert_eq!(decode_line(b"INFO Erro: expected debug text", true).1, LogLevel::Info);
    }

    #[test]
    fn strips_terminal_links_and_extracts_host_fps() {
        assert_eq!(strip_ansi("\x1b]8;;https://example.test\x1b\\texto\x1b]8;;\x07"), "texto");
        assert_eq!(fps_status("INFO larp_gpu::host: 60.8 fps, 16.4 ms/frame").as_deref(), Some("60,8 FPS"));
        assert_eq!(fps_status("INFO outro: 60.8 fps, 16.4 ms/frame"), None);
    }
}
