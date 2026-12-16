use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

fn resource_compiler() -> PathBuf {
    if let Some(sdk_bin) = env::var_os("WindowsSdkVerBinPath") {
        let compiler = Path::new(&sdk_bin).join("x64/rc.exe");
        if compiler.is_file() {
            return compiler;
        }
    }
    let sdk = PathBuf::from(env::var_os("ProgramFiles(x86)").expect("Windows SDK directory"))
        .join("Windows Kits/10/bin");
    fs::read_dir(sdk)
        .expect("Windows SDK must be installed to embed the Sant Launcher resources")
        .filter_map(Result::ok)
        .map(|entry| entry.path().join("x64/rc.exe"))
        .filter(|path| path.is_file())
        .max()
        .expect("Windows SDK resource compiler (rc.exe)")
}

fn main() {
    println!("cargo:rerun-if-changed=assets/sant-launcher.ico");
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("windows") {
        return;
    }

    let output = PathBuf::from(env::var_os("OUT_DIR").expect("Cargo output directory"));
    let manifest = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").expect("Cargo manifest directory"));
    let icon = manifest.join("assets/sant-launcher.ico").display().to_string().replace('\\', "\\\\");
    let script = output.join("sant-launcher.rc");
    let rc = format!(
        "1 ICON \"{icon}\"\r\n\
1 VERSIONINFO\r\n\
FILEVERSION 1,0,0,0\r\n\
PRODUCTVERSION 1,0,0,0\r\n\
FILEOS 0x40004\r\n\
FILETYPE 0x1\r\n\
BEGIN\r\n\
    BLOCK \"StringFileInfo\"\r\n\
    BEGIN\r\n\
        BLOCK \"041604B0\"\r\n\
        BEGIN\r\n\
            VALUE \"FileDescription\", \"Sant Launcher\\0\"\r\n\
            VALUE \"ProductName\", \"Sant Launcher\\0\"\r\n\
            VALUE \"InternalName\", \"Sant Launcher\\0\"\r\n\
            VALUE \"OriginalFilename\", \"Sant Launcher.exe\\0\"\r\n\
            VALUE \"FileVersion\", \"1.0.0.0\\0\"\r\n\
            VALUE \"ProductVersion\", \"1.0.0.0\\0\"\r\n\
        END\r\n\
    END\r\n\
    BLOCK \"VarFileInfo\"\r\n\
    BEGIN\r\n\
        VALUE \"Translation\", 0x0416, 1200\r\n\
    END\r\n\
END\r\n"
    );
    fs::write(&script, rc).expect("write Sant Launcher resource");
    let resource = output.join("sant-launcher.res");
    let status = Command::new(resource_compiler())
        .arg("/nologo")
        .arg("/fo")
        .arg(&resource)
        .arg(&script)
        .status()
        .expect("run Windows resource compiler");
    assert!(status.success(), "Sant Launcher resource compilation failed");
    println!("cargo:rustc-link-arg-bin=lancador={}", resource.display());
}
