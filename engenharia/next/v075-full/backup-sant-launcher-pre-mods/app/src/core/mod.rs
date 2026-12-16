pub mod capabilities;
pub mod launcher;
pub mod manifest;
pub mod model;
pub mod next;
pub mod output;
pub mod sessions;
pub mod settings_schema;
pub mod tools;

#[cfg(test)]
pub fn test_dir() -> std::path::PathBuf {
    // Keep fixtures alongside the test binary, including external CARGO_TARGET_DIR builds.
    std::env::current_exe().unwrap().parent().unwrap().to_owned()
}
