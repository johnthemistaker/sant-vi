# larp-more-better v0.5.0 Corresponding Source

This is the GPL-3.0-or-later source for the Windows release built from engine commit `cbcdac24f1c7b9cc13223bf8b60bb12b2386053a`. It includes the runtime, launcher and shader sources and the final launcher preset fix. Download the ready-to-run Windows build and its checksums from the release page. [v0.5.0 release](https://github.com/larp-more-better/larp-more-better/releases/tag/v0.5.0)

You need your own copy of `game_scarlett_master.exe` to run the game.

## Source layout

- `apps/larp/` and `crates/` contain the Rust runtime, Direct3D 12 backend and shader translator.
- `shaders/replace/` contains the open source HLSL shader replacements.
- `packaging/shader_tune_table.json` is the 92-entry tuning table shipped in the Windows build.
- `packaging/frontier-launcher/` contains the launcher and presets. Its `tests/` directory contains the PowerShell suite. UI catalogs are in `locales/`.

## Build for Windows x64

Use the Rust toolchain pinned in `rust-toolchain.toml`. Install the MSVC build tools and Windows SDK for a native build. On Linux or macOS, install `cargo-xwin` and LLVM with `lld-link` for a cross-build. Install the DirectX Shader Compiler (`dxc`) for shader compilation.

For the universal `x86-64-v3` build on Linux or macOS, run from the source root.

```sh
CARGO_TARGET_X86_64_PC_WINDOWS_MSVC_RUSTFLAGS="-C target-cpu=x86-64-v3 -C link-arg=/OPT:REF -C link-arg=/OPT:NOICF" \
  cargo xwin build --locked --profile release-znver5 --target x86_64-pc-windows-msvc --bin larp
```

Use `-C target-cpu=znver5` instead for AMD Zen 5. On Windows, use `cargo build` in place of `cargo xwin build` and set the same flags in PowerShell. The published executables use fat LTO and profile-guided optimization. The commands above build unprofiled executables.

Run the launcher tests from the source root.

```sh
pwsh -NoProfile -File packaging/frontier-launcher/tests/launch-options.Tests.ps1
```

See [LICENSE](LICENSE) for the license and [CONTRIBUTING.md](CONTRIBUTING.md) for upstream contribution guidance.
