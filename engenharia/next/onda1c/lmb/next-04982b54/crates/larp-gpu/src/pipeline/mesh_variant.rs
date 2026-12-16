//! Offline-validated mesh programs from 095d38c. Only the final MS bytecode
//! changes. Guest decoding, VSH1, root bindings, pixel programs and state
//! remain native. No arbitrary shader files are loaded by this experiment.
use std::sync::OnceLock;
const NAMES: [&str; 4] = ["B", "UMAD", "ISSUE", "UMAD+ISSUE"];
struct Target {
    guest: &'static str,
    base: &'static str,
    variants: [Option<(&'static [u8], &'static str)>; 4],
}
fn target(key: &str) -> Option<Target> {
    match key {
        "df4b2c7798c14c90" => Some(Target {
            guest: "df4b2c7798c14c908afe11ce97a420c5fe4d4cdd724bb800ab76aee60f602e96",
            base: "71ccdae5263d95f24d5266d31761f630ea04a99780a072bfc40506dd55eb7ca8",
            variants: [
                None,
                None,
                Some((
                    include_bytes!("mesh_dxil/df4b2c7798c14c90.u0-i1.dxil"),
                    "b307b36339a9bc71548af62e0e8454b44b37a88ff31211ca5efd79a79a223cb4",
                )),
                Some((
                    include_bytes!("mesh_dxil/df4b2c7798c14c90.u0-i1.dxil"),
                    "b307b36339a9bc71548af62e0e8454b44b37a88ff31211ca5efd79a79a223cb4",
                )),
            ],
        }),
        "a6a6702e5c2a8ba9" => Some(Target {
            guest: "a6a6702e5c2a8ba99defec91e55e45cb72ebd42979e8b3bd8bc7ec8b88e3c83e",
            base: "5458ccddc94dd3a69d0cc587b069e33077219ce2901181e7d29bb2038a3844e6",
            variants: [
                None,
                None,
                Some((
                    include_bytes!("mesh_dxil/a6a6702e5c2a8ba9.u0-i1.dxil"),
                    "30462e4d667cc5b398216f94e3a39da43301064d297f0dfd0210cba759345b7a",
                )),
                Some((
                    include_bytes!("mesh_dxil/a6a6702e5c2a8ba9.u0-i1.dxil"),
                    "30462e4d667cc5b398216f94e3a39da43301064d297f0dfd0210cba759345b7a",
                )),
            ],
        }),
        "adc5c689b0552cc2" => Some(Target {
            guest: "adc5c689b0552cc2e68bbcb196db73b24cfdeed06ecdaa221c975f785c7d5356",
            base: "66cc89e2b66cab20a2c44d0f361bfbcf989e597e1106993976b2400fb187db88",
            variants: [
                None,
                Some((
                    include_bytes!("mesh_dxil/adc5c689b0552cc2.u1-i0.dxil"),
                    "b0653e5bc03d6f9a1950ba5378304961b57414de09cfc8dcf27ff017403cbff6",
                )),
                Some((
                    include_bytes!("mesh_dxil/adc5c689b0552cc2.u0-i1.dxil"),
                    "acea3770b0d469e26d3004a386097aa27d152a1e3626699a110498543a12e5da",
                )),
                Some((
                    include_bytes!("mesh_dxil/adc5c689b0552cc2.u1-i1.dxil"),
                    "207cc248ae117dde8055e4d7df1f1c110dd8a69bed3590ebecf6d875daa642d2",
                )),
            ],
        }),
        _ => None,
    }
}
fn mode() -> usize {
    static M: OnceLock<usize> = OnceLock::new();
    *M.get_or_init(|| {
        let u = std::env::var("LARP_S32_UMAD").unwrap_or_default();
        let i = std::env::var("LARP_S32_ISSUE").unwrap_or_default();
        let flags = match (u.as_str(), i.as_str()) {
            ("1", "1") => 3,
            ("0", "1") => 2,
            ("1", "0") => 1,
            ("0", "0") | ("", "") => 0,
            _ => {
                tracing::warn!(umad=%u,issue=%i,"S32 mesh invalid flags; fallback B");
                0
            }
        };
        tracing::info!(requested = NAMES[flags], "S32 mesh configuration");
        flags
    })
}
fn digest(code: &[u8], expected: &str) -> bool {
    blake3::hash(code).to_hex().as_str() == expected
}
fn select(
    t: &Target,
    mode: usize,
    guest: &[u8],
    base: &[u8],
    replaced: bool,
) -> Result<(&'static [u8], usize), &'static str> {
    if replaced {
        return Err("replacement");
    }
    if !digest(guest, t.guest) {
        return Err("guest-identity");
    }
    if !digest(base, t.base) {
        return Err("native-dxil-identity");
    }
    let Some((bytes, h)) = t.variants[mode] else {
        return Err(if mode == 0 {
            "control"
        } else {
            "no-eligible-umad"
        });
    };
    if !digest(bytes, h) {
        return Err("variant-identity");
    }
    let effective = if mode == 3 && t.variants[2].is_some_and(|(_, x)| x == h) {
        2
    } else {
        mode
    };
    Ok((bytes, effective))
}
#[allow(clippy::too_many_arguments)]
pub(super) fn create<T, E: std::fmt::Debug>(
    key: &str,
    guest: &[u8],
    base: &[u8],
    replaced: bool,
    root: &[u8],
    ps: &[u8],
    state: &str,
    mut build: impl FnMut(&[u8], &str) -> Result<T, E>,
    passed: impl Fn() -> bool,
) -> Result<T, E> {
    let requested = mode();
    let name = |ms: &[u8], kind: &str| super::blobs::name(kind, root, &[ms, ps], state);
    let Some(t) = target(key) else {
        return build(base, &name(base, "mesh triangles"));
    };
    let reason = match select(&t, requested, guest, base, replaced) {
        Ok((bytes, effective)) => {
            let kind = [
                "mesh triangles",
                "mesh triangles S32 U",
                "mesh triangles S32 I",
                "mesh triangles S32 UI",
            ][requested];
            let id = name(bytes, kind);
            let result = build(bytes, &id);
            if result.is_ok() {
                tracing::info!(key,requested=NAMES[requested],loaded=NAMES[effective],blob=%id,dxil=%blake3::hash(bytes),"S32 mesh PSO ready");
                return result;
            }
            if passed() {
                tracing::info!(key,requested=NAMES[requested],blob=%id,"S32 mesh deferred, not loaded");
                return result;
            }
            tracing::warn!(key,requested=NAMES[requested],error=?result.as_ref().err(),"S32 mesh driver refusal");
            "driver-refusal"
        }
        Err(r) => r,
    };
    let id = name(base, "mesh triangles");
    let result = build(base, &id);
    let loaded = if result.is_ok() {
        if replaced { "replacement" } else { "B" }
    } else if passed() {
        "deferred"
    } else {
        "failed"
    };
    tracing::info!(key,requested=NAMES[requested],loaded,reason,blob=%id,dxil=%blake3::hash(base),"S32 mesh native path");
    result
}

#[test]
#[ignore = "requires the verified 095d38c corpus"]
fn s32_mesh_host_path() {
    let dir = std::path::PathBuf::from(std::env::var_os("S32_DXIL").unwrap());
    for key in ["df4b2c7798c14c90", "a6a6702e5c2a8ba9", "adc5c689b0552cc2"] {
        let read = |tail: &str| std::fs::read(dir.join(format!("{key}.{tail}"))).unwrap();
        let guest = read("container");
        let base = read("u0-i0.dxil");
        let m = mode();
        let want = read(&format!("u{}-i{}.dxil", m & 1, m >> 1));
        let t = target(key).unwrap();
        assert_eq!(
            select(&t, m, &[], &base, false).unwrap_err(),
            "guest-identity"
        );
        assert_eq!(
            select(&t, m, &guest, &[], false).unwrap_err(),
            "native-dxil-identity"
        );
        assert_eq!(
            select(&t, m, &guest, &base, true).unwrap_err(),
            "replacement"
        );
        for state in ["base", "quad mask"] {
            let run = |k: &str, refuse: bool, skip: bool| {
                let mut ids = vec![];
                let native =
                    super::blobs::name("mesh triangles", b"root", &[&base, b"pixel"], state);
                let result = create(
                    k,
                    &guest,
                    &base,
                    false,
                    b"root",
                    b"pixel",
                    state,
                    |ms, id| {
                        if ids.is_empty() && k == key {
                            assert_eq!(ms, want)
                        } else {
                            assert_eq!(ms, base)
                        }
                        assert_eq!(id == native, ms == base);
                        ids.push(id.to_owned());
                        if refuse && ms != base { Err(1) } else { Ok(()) }
                    },
                    || skip,
                );
                assert_eq!(result.is_err(), skip && refuse && want != base);
                assert_eq!(ids.len(), 1 + usize::from(!skip && refuse && want != base));
                ids[0].clone()
            };
            let id = run(key, false, false);
            println!(
                "S32HOST {key} {} {state} {id} {}",
                NAMES[m],
                blake3::hash(&want)
            );
            run(key, true, false);
            run(key, true, true);
            run("not-target", false, false);
        }
    }
}
