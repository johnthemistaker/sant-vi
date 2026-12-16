use std::path::{Path, PathBuf};
use std::sync::{Arc, Mutex};
use eframe::egui;

#[derive(Clone, Default)]
pub struct Measurement {
    pub bytes: u64,
    pub files: u64,
    pub errors: u64,
}

fn visit(path: &Path, result: &mut Measurement) {
    let entries = match std::fs::read_dir(path) {
        Ok(entries) => entries,
        Err(err) if err.kind() == std::io::ErrorKind::NotFound => return,
        Err(_) => { result.errors += 1; return; }
    };
    for entry in entries {
        let Ok(entry) = entry else { result.errors += 1; continue };
        match entry.file_type() {
            Ok(kind) if kind.is_dir() && !kind.is_symlink() => visit(&entry.path(), result),
            Ok(kind) if kind.is_file() => match entry.metadata() {
                Ok(meta) => { result.files += 1; result.bytes = result.bytes.saturating_add(meta.len()); }
                Err(_) => result.errors += 1,
            },
            Ok(_) => {},
            Err(_) => result.errors += 1,
        }
    }
}

pub fn start(cache: PathBuf, ctx: egui::Context) -> Arc<Mutex<Option<Measurement>>> {
    let shared = Arc::new(Mutex::new(None));
    let output = Arc::clone(&shared);
    std::thread::spawn(move || {
        let mut result = Measurement::default();
        for name in ["shaders", "pipelines"] { visit(&cache.join(name), &mut result); }
        if let Ok(mut slot) = output.lock() { *slot = Some(result); }
        ctx.request_repaint();
    });
    shared
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn counts_nested_files_and_ignores_missing_directories() {
        let root = PathBuf::from("target").join(format!("cache-measure-test-{}", std::process::id()));
        std::fs::create_dir_all(root.join("shaders/nested")).unwrap();
        std::fs::write(root.join("shaders/a"), b"abc").unwrap();
        std::fs::write(root.join("shaders/nested/b"), b"12345").unwrap();
        let mut value = Measurement::default();
        visit(&root.join("shaders"), &mut value);
        visit(&root.join("pipelines"), &mut value);
        assert_eq!((value.files, value.bytes, value.errors), (2, 8, 0));
        std::fs::remove_dir_all(root).unwrap();
    }
}
