//! Fail-fast CPUID ISA compatibility guard for microarchitecture-tuned builds
//! (`znver5`, `x86-64-v3`).
//!
//! Why raw `CPUID` instead of `std::arch::is_x86_feature_detected!`:
//! When `larp.exe` is compiled with `-C target-cpu=znver5`, the std macro
//! constant-folds compile-time enabled features (`avxvnni`, `avx512f`, etc.) to
//! `true` without querying hardware. On AMD Ryzen 7000 series (Zen 4: 7600X,
//! 7700X, 7800X3D, 7900X3D, 7950X3D), AVX-512F/BW/DQ/VL/VNNI are supported so
//! the binary boots past startup, but Zen 4 lacks VEX `AVX-VNNI` (`CPUID.7.1:EAX[4]`)
//! and `AVX-512 VP2INTERSECT` (`CPUID.7.0:EDX[8]`). The first SILK/Opus audio
//! packet hitting `{vex} vpdpwssd` then crashes with `0xC000001D`
//! (`STATUS_ILLEGAL_INSTRUCTION`).
//!
//! Running a raw `CPUID` + `XGETBV` check at entry catches incompatible CPUs
//! immediately and directs the user to the `x86-64-v3` build.

/// Snapshot of host CPU ISA features queried directly via `CPUID` + `XGETBV`.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct HostCpuFeatures {
    pub avx2: bool,
    pub fma: bool,
    pub bmi1: bool,
    pub bmi2: bool,
    pub f16c: bool,
    pub lzcnt: bool,
    pub movbe: bool,
    pub popcnt: bool,
    pub avx512f: bool,
    pub avx512bw: bool,
    pub avx512dq: bool,
    pub avx512vl: bool,
    pub avx512vnni: bool,
    pub avxvnni: bool,
    pub avx512vp2intersect: bool,
    pub vpclmulqdq: bool,
}

/// Minimum ISA level required by the compiled binary.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum RequiredIsa {
    /// Baseline x86-64 (SSE2).
    Generic,
    /// `x86-64-v3` (AVX2, FMA, BMI1/2, F16C, LZCNT, MOVBE, POPCNT).
    X86_64V3,
    /// `znver5` (AMD Zen 5 / Ryzen 9000: AVX-512 + VEX AVX-VNNI + VP2INTERSECT).
    Znver5,
}

impl RequiredIsa {
    /// ISA required by the currently compiled binary.
    #[must_use]
    pub const fn compiled() -> Self {
        if cfg!(all(
            target_feature = "avx512f",
            any(target_feature = "avxvnni", target_feature = "avx512vp2intersect")
        )) {
            Self::Znver5
        } else if cfg!(target_feature = "avx2") {
            Self::X86_64V3
        } else {
            Self::Generic
        }
    }

    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Generic => "x86-64",
            Self::X86_64V3 => "x86-64-v3",
            Self::Znver5 => "znver5 (AMD Ryzen 9000 / Zen 5)",
        }
    }
}

/// Decodes `HostCpuFeatures` from raw `CPUID` leaf registers and `XCR0` (`XGETBV(0)`).
/// Kept pure so every CPU generation (Zen 3, Zen 4, Zen 5, Intel 12-14th gen, pre-AVX2)
/// can be verified deterministically in unit tests.
#[must_use]
#[allow(clippy::too_many_arguments)]
pub fn decode_cpuid_features(
    max_leaf: u32,
    max_ext_leaf: u32,
    leaf1_ecx: u32,
    leaf7_0_ebx: u32,
    leaf7_0_ecx: u32,
    leaf7_0_edx: u32,
    leaf7_1_eax: u32,
    ext1_ecx: u32,
    xcr0: u64,
) -> HostCpuFeatures {
    let osxsave = (leaf1_ecx & (1 << 27)) != 0;
    let avx_bit = (leaf1_ecx & (1 << 28)) != 0;
    let os_avx = osxsave && avx_bit && (xcr0 & 0x6) == 0x6;
    // AVX-512 requires XMM (bit 1), YMM (bit 2), opmask k0-k7 (bit 5),
    // ZMM_Hi256 (bit 6), and Hi16_ZMM (bit 7): mask 0xE6.
    let os_avx512 = os_avx && (xcr0 & 0xE6) == 0xE6;

    let has_leaf7 = max_leaf >= 7;
    HostCpuFeatures {
        avx2: os_avx && has_leaf7 && (leaf7_0_ebx & (1 << 5)) != 0,
        fma: os_avx && (leaf1_ecx & (1 << 12)) != 0,
        bmi1: has_leaf7 && (leaf7_0_ebx & (1 << 3)) != 0,
        bmi2: has_leaf7 && (leaf7_0_ebx & (1 << 8)) != 0,
        f16c: os_avx && (leaf1_ecx & (1 << 29)) != 0,
        lzcnt: max_ext_leaf >= 0x8000_0001 && (ext1_ecx & (1 << 5)) != 0,
        movbe: (leaf1_ecx & (1 << 22)) != 0,
        popcnt: (leaf1_ecx & (1 << 23)) != 0,
        avx512f: os_avx512 && has_leaf7 && (leaf7_0_ebx & (1 << 16)) != 0,
        avx512bw: os_avx512 && has_leaf7 && (leaf7_0_ebx & (1 << 30)) != 0,
        avx512dq: os_avx512 && has_leaf7 && (leaf7_0_ebx & (1 << 17)) != 0,
        avx512vl: os_avx512 && has_leaf7 && (leaf7_0_ebx & (1 << 31)) != 0,
        avx512vnni: os_avx512 && has_leaf7 && (leaf7_0_ecx & (1 << 11)) != 0,
        avxvnni: os_avx && has_leaf7 && (leaf7_1_eax & (1 << 4)) != 0,
        avx512vp2intersect: os_avx512 && has_leaf7 && (leaf7_0_edx & (1 << 8)) != 0,
        vpclmulqdq: os_avx && has_leaf7 && (leaf7_0_ecx & (1 << 10)) != 0,
    }
}

/// Queries the live host CPU via raw `CPUID` + `XGETBV` without compile-time folding.
#[cfg(target_arch = "x86_64")]
#[inline(never)]
pub fn detect_host_features() -> HostCpuFeatures {
    use core::arch::x86_64::{__cpuid, __cpuid_count, _xgetbv};

    // SAFETY: `CPUID` is architecturally required on all x86_64 CPUs; `_xgetbv(0)`
    // is only executed when `CPUID.1:ECX[27]` (OSXSAVE) is set.
    unsafe {
        let leaf0 = __cpuid(0);
        let max_leaf = leaf0.eax;
        let ext0 = __cpuid(0x8000_0000);
        let max_ext_leaf = ext0.eax;

        let leaf1 = if max_leaf >= 1 { __cpuid(1) } else { core::mem::zeroed() };
        let osxsave = (leaf1.ecx & (1 << 27)) != 0;
        let xcr0 = if osxsave { _xgetbv(0) } else { 0 };

        let leaf7_0 = if max_leaf >= 7 {
            __cpuid_count(7, 0)
        } else {
            core::mem::zeroed()
        };
        let leaf7_1 = if max_leaf >= 7 && leaf7_0.eax >= 1 {
            __cpuid_count(7, 1)
        } else {
            core::mem::zeroed()
        };
        let ext1 = if max_ext_leaf >= 0x8000_0001 {
            __cpuid(0x8000_0001)
        } else {
            core::mem::zeroed()
        };

        decode_cpuid_features(
            max_leaf,
            max_ext_leaf,
            leaf1.ecx,
            leaf7_0.ebx,
            leaf7_0.ecx,
            leaf7_0.edx,
            leaf7_1.eax,
            ext1.ecx,
            xcr0,
        )
    }
}

/// Returns the list of ISA features required by `required` that `host` does not support.
#[must_use]
pub fn missing_features(required: RequiredIsa, host: HostCpuFeatures) -> Vec<&'static str> {
    let mut missing = Vec::new();
    if matches!(required, RequiredIsa::X86_64V3 | RequiredIsa::Znver5) {
        if !host.avx2 { missing.push("avx2"); }
        if !host.fma { missing.push("fma"); }
        if !host.bmi1 { missing.push("bmi1"); }
        if !host.bmi2 { missing.push("bmi2"); }
        if !host.f16c { missing.push("f16c"); }
        if !host.lzcnt { missing.push("lzcnt"); }
        if !host.movbe { missing.push("movbe"); }
        if !host.popcnt { missing.push("popcnt"); }
    }
    if required == RequiredIsa::Znver5 {
        if !host.avx512f { missing.push("avx512f"); }
        if !host.avx512bw { missing.push("avx512bw"); }
        if !host.avx512dq { missing.push("avx512dq"); }
        if !host.avx512vl { missing.push("avx512vl"); }
        if !host.avx512vnni { missing.push("avx512vnni"); }
        if !host.avxvnni { missing.push("avxvnni"); }
        if !host.avx512vp2intersect { missing.push("avx512vp2intersect"); }
        if !host.vpclmulqdq { missing.push("vpclmulqdq"); }
    }
    missing
}

/// Formats an actionable error message when the host CPU lacks required ISA extensions.
#[must_use]
pub fn format_incompatible_message(required: RequiredIsa, missing: &[&str]) -> String {
    let list = missing.join(", ");
    match required {
        RequiredIsa::Znver5 => format!(
            "Incompatible CPU for this {} build: missing required instruction set feature(s): {list}.\n\
             AMD Ryzen 7000 series (Zen 4: 7600X/7700X/7800X3D/7900X3D/7950X3D), Ryzen 5000 (Zen 3), \
             and Intel CPUs do not support all Zen 5 instructions (e.g. VEX AVX-VNNI / VP2INTERSECT) \
             and will crash with 0xC000001D (STATUS_ILLEGAL_INSTRUCTION) during gameplay.\n\
             Please download and run the `x86-64-v3` build instead.",
            required.label()
        ),
        RequiredIsa::X86_64V3 => format!(
            "Incompatible CPU for this {} build: missing required instruction set feature(s): {list}.\n\
             This build requires a CPU with AVX2/FMA/BMI2 (AMD Ryzen or Intel Haswell/4th-gen and newer).",
            required.label()
        ),
        RequiredIsa::Generic => format!(
            "Incompatible CPU: missing required instruction set feature(s): {list}."
        ),
    }
}

/// Checks host CPUID against the compiled binary's ISA requirements and
/// exits with an actionable message if the CPU or OS lacks them.
#[inline(never)]
pub fn check_host_cpu_or_exit() {
    let required = RequiredIsa::compiled();
    if required == RequiredIsa::Generic {
        return;
    }
    #[cfg(target_arch = "x86_64")]
    {
        let host = detect_host_features();
        let missing = missing_features(required, host);
        if !missing.is_empty() {
            let msg = format_incompatible_message(required, &missing);
            eprintln!("larp: {msg}");
            #[cfg(windows)]
            show_windows_error_box(&msg);
            std::process::exit(0x4E4F_4350_u32 as i32); // distinct non-zero exit (not 0xC000001D)
        }
    }
}

#[cfg(windows)]
fn show_windows_error_box(msg: &str) {
    use windows_sys::Win32::UI::WindowsAndMessaging::{MB_ICONERROR, MB_OK, MessageBoxW};

    // Only pop a dialog if stdin/stdout isn't explicitly headless/automated.
    if std::env::var_os("LARP_NO_MESSAGEBOX").is_some() {
        return;
    }
    let title: Vec<u16> = "larp: Incompatible CPU Build\0".encode_utf16().collect();
    let body: Vec<u16> = msg.encode_utf16().chain(core::iter::once(0)).collect();
    // SAFETY: NUL-terminated UTF-16 buffers, null owner window.
    unsafe {
        MessageBoxW(core::ptr::null_mut(), body.as_ptr(), title.as_ptr(), MB_OK | MB_ICONERROR);
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn v3_base() -> HostCpuFeatures {
        HostCpuFeatures {
            avx2: true,
            fma: true,
            bmi1: true,
            bmi2: true,
            f16c: true,
            lzcnt: true,
            movbe: true,
            popcnt: true,
            ..Default::default()
        }
    }

    fn zen4_ryzen_7000() -> HostCpuFeatures {
        // Zen 4 (Ryzen 7600X/7700X/7800X3D/7900X3D/7950X3D): full AVX-512 + EVEX VNNI + VPCLMULQDQ,
        // but NO VEX AVX-VNNI and NO AVX-512 VP2INTERSECT.
        HostCpuFeatures {
            avx512f: true,
            avx512bw: true,
            avx512dq: true,
            avx512vl: true,
            avx512vnni: true,
            vpclmulqdq: true,
            avxvnni: false,
            avx512vp2intersect: false,
            ..v3_base()
        }
    }

    fn zen5_ryzen_9000() -> HostCpuFeatures {
        HostCpuFeatures {
            avxvnni: true,
            avx512vp2intersect: true,
            ..zen4_ryzen_7000()
        }
    }

    fn intel_alder_raptor_lake() -> HostCpuFeatures {
        // Intel 12th-14th gen desktop: has VEX AVX-VNNI and AVX2, lacks AVX-512.
        HostCpuFeatures {
            avxvnni: true,
            vpclmulqdq: true,
            ..v3_base()
        }
    }

    #[test]
    fn zen4_ryzen_7000_passes_v3_and_fails_znver5_with_actionable_message() {
        let z4 = zen4_ryzen_7000();
        assert!(missing_features(RequiredIsa::Generic, z4).is_empty());
        assert!(missing_features(RequiredIsa::X86_64V3, z4).is_empty());

        let missing = missing_features(RequiredIsa::Znver5, z4);
        assert_eq!(missing, vec!["avxvnni", "avx512vp2intersect"]);
        let msg = format_incompatible_message(RequiredIsa::Znver5, &missing);
        assert!(msg.contains("avxvnni"));
        assert!(msg.contains("Ryzen 7000"));
        assert!(msg.contains("x86-64-v3"));
    }

    #[test]
    fn zen5_passes_all_and_zen3_and_intel_fail_znver5() {
        let z5 = zen5_ryzen_9000();
        assert!(missing_features(RequiredIsa::Znver5, z5).is_empty());
        assert!(missing_features(RequiredIsa::X86_64V3, z5).is_empty());

        let zen3 = v3_base();
        assert!(missing_features(RequiredIsa::X86_64V3, zen3).is_empty());
        assert!(missing_features(RequiredIsa::Znver5, zen3).contains(&"avx512f"));
        assert!(missing_features(RequiredIsa::Znver5, zen3).contains(&"avxvnni"));

        let intel = intel_alder_raptor_lake();
        assert!(missing_features(RequiredIsa::X86_64V3, intel).is_empty());
        let intel_missing = missing_features(RequiredIsa::Znver5, intel);
        assert!(intel_missing.contains(&"avx512f"));
        assert!(!intel_missing.contains(&"avxvnni"));
    }

    #[test]
    fn pre_haswell_fails_x86_64_v3() {
        let old = HostCpuFeatures::default();
        let missing = missing_features(RequiredIsa::X86_64V3, old);
        assert!(missing.contains(&"avx2"));
        assert!(missing.contains(&"fma"));
        assert!(missing.contains(&"bmi2"));
    }

    #[test]
    fn cpuid_decoder_respects_xcr0_os_state_and_zen4_vs_zen5_bits() {
        let leaf1_ecx = (1 << 12) | (1 << 22) | (1 << 23) | (1 << 27) | (1 << 28) | (1 << 29);
        let leaf7_0_ebx = (1 << 3) | (1 << 5) | (1 << 8) | (1 << 16) | (1 << 17) | (1 << 30) | (1 << 31);
        let leaf7_0_ecx = (1 << 10) | (1 << 11);
        let ext1_ecx = 1 << 5;

        // Zen 4 raw CPUID: leaf7_1_eax=0 (no avxvnni), leaf7_0_edx=0 (no vp2intersect), XCR0=0xE7.
        let z4 = decode_cpuid_features(0x10, 0x8000_0008, leaf1_ecx, leaf7_0_ebx, leaf7_0_ecx, 0, 0, ext1_ecx, 0xE7);
        assert_eq!(z4, zen4_ryzen_7000());

        // Zen 5 raw CPUID: leaf7_1_eax bit 4 (avxvnni) + leaf7_0_edx bit 8 (vp2intersect).
        let z5 = decode_cpuid_features(
            0x10,
            0x8000_0008,
            leaf1_ecx,
            leaf7_0_ebx,
            leaf7_0_ecx,
            1 << 8,
            1 << 4,
            ext1_ecx,
            0xE7,
        );
        assert_eq!(z5, zen5_ryzen_9000());

        // OS with AVX enabled (0x6) but AVX-512 disabled in XCR0 masks off all AVX-512 bits.
        let no_os_512 = decode_cpuid_features(
            0x10,
            0x8000_0008,
            leaf1_ecx,
            leaf7_0_ebx,
            leaf7_0_ecx,
            1 << 8,
            1 << 4,
            ext1_ecx,
            0x07,
        );
        assert!(no_os_512.avx2 && no_os_512.avxvnni);
        assert!(!no_os_512.avx512f && !no_os_512.avx512vp2intersect);
    }
}
