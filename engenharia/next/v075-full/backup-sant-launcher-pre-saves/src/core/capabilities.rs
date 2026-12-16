use crate::core::model::Values;
use crate::core::settings_schema::IniFile;
use serde::Deserialize;
use std::collections::BTreeMap;
use std::path::Path;

pub const PROFILE_FIELDS: &[&str] = &[
    "resolution", "upscaler", "upscaler_mode", "frame_generator", "frame_generation",
    "reflex", "frame_warp", "ray_reconstruction", "performance_hud", "motion_blur", "texture_detail", "texture_streaming_quality", "texture_distance_all",
    "bvh_quality", "rt_directional_shadows", "rt_local_shadows", "rt_dynamic_shadows",
    "rt_lod_light_shadows", "lighting_quality", "global_illumination_quality",
    "directional_shadow_quality", "local_shadow_quality", "reflection_quality", "mirror_quality",
    "water_reflection_ssr",
];

#[derive(Deserialize)]
pub struct Field {
    pub key: String,
    pub values: Vec<String>,
    pub env: Option<String>,
}

impl Field {
    pub fn accepts(&self, value: &str) -> bool {
        value == "default" || self.values.iter().any(|option| option == value)
    }
}

#[derive(Deserialize)]
pub struct BuildCapabilities {
    pub fields: BTreeMap<String, Field>,
    pub backends: BTreeMap<String, Vec<String>>,
    #[serde(default)]
    pub fg_limits: BTreeMap<String, u8>,
}

#[derive(Default, Deserialize)]
pub struct Matrix {
    builds: BTreeMap<String, Option<BuildCapabilities>>,
}

impl Matrix {
    pub fn load(root: &Path) -> Self {
        let mut matrix: Self = std::fs::read(root.join("capacidades-builds.json")).ok()
            .and_then(|bytes| serde_json::from_slice(&bytes).ok())
            .unwrap_or_default();
        // Contrato da Next, enquanto a matriz gerada ainda reflete a build anterior.
        let catalog: Option<serde_json::Value> = std::fs::read(root.join("versoes.json")).ok()
            .and_then(|bytes| serde_json::from_slice(&bytes).ok());
        if let Some(commit) = catalog.as_ref().and_then(|v| v.as_array())
            .and_then(|items| items.iter().find(|item| item["id"] == "sant-vi-next"))
            .and_then(|item| item["commit"].as_str())
            && let Some(Some(build)) = matrix.builds.get_mut(commit)
        {
            build.fields.entry("performance_hud".into()).or_insert_with(|| Field {
                key: "performance_hud".into(), values: vec!["off".into(), "compact".into(), "detailed".into()], env: None,
            });
        }
        matrix
    }

    pub fn build(&self, commit: &str) -> Option<&BuildCapabilities> {
        self.builds.get(commit).and_then(Option::as_ref)
    }
}

pub fn values(build: Option<&BuildCapabilities>, ini: &IniFile) -> Values {
    let Some(build) = build else { return Values::new(); };
    build.fields.iter().filter_map(|(key, field)| {
        let value = ini.build_value(key, &field.key, &field.values);
        value.map(|value| (key.clone(), value))
    }).collect()
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Support {
    Ready,
    Unavailable(&'static str),
    Unknown(&'static str),
}

impl Support {
    pub fn reason(self) -> Option<&'static str> {
        match self {
            Self::Ready => None,
            Self::Unavailable(reason) | Self::Unknown(reason) => Some(reason),
        }
    }
}

pub fn field_support(caps: Option<&BuildCapabilities>, key: &str, value: &str) -> Support {
    let Some(build) = caps else { return Support::Unknown("Capacidades desta build ainda não verificadas"); };
    match build.fields.get(key) {
        Some(field) if field.accepts(value) => Support::Ready,
        Some(_) => Support::Unavailable("Valor indisponível nesta build"),
        None => Support::Unavailable("Ajuste sem equivalente nesta build"),
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PlanStatus {
    Applied,
    Unavailable,
    Unknown,
    Overridden,
}

pub struct PlanRow {
    pub key: String,
    pub requested: String,
    pub value: Option<String>,
    pub detail: String,
    pub status: PlanStatus,
}

pub struct LaunchPlan {
    pub rows: Vec<PlanRow>,
    pub edits: Values,
}

pub enum ChoiceRoute<'a> {
    Ini(Support),
    Backend { ini_value: Option<&'a str>, detail: &'a str },
}

pub fn plan<'a>(
    caps: Option<&BuildCapabilities>,
    canonical: &Values,
    ini: &IniFile,
    boot: &Values,
    protected: bool,
    boot_resolution: impl Fn(&str) -> Option<String>,
    route: impl Fn(&str, &str) -> ChoiceRoute<'a>,
) -> LaunchPlan {
    let mut plan = LaunchPlan { rows: Vec::new(), edits: Values::new() };
    for &key in PROFILE_FIELDS {
        let Some(requested) = canonical.get(key) else { continue; };
        let mut row = PlanRow {
            key: key.into(), requested: requested.clone(), value: None,
            detail: String::new(), status: PlanStatus::Applied,
        };
        let field = caps.and_then(|build| build.fields.get(key));
        let current = field.and_then(|field| ini.build_value(key, &field.key, &field.values))
            .unwrap_or_else(|| "default".into());
        let boot_value = field.and_then(|field| field.env.as_deref())
            .and_then(|env| boot.get(env).map(|value| (env, value)));
        let (ini_value, backend_detail) = match route(key, requested) {
            ChoiceRoute::Ini(Support::Ready) => (Some(requested.as_str()), None),
            ChoiceRoute::Backend { ini_value, detail } => (ini_value, Some(detail)),
            ChoiceRoute::Ini(support) => {
                row.status = match support {
                    Support::Unknown(_) => PlanStatus::Unknown,
                    _ => PlanStatus::Unavailable,
                };
                row.detail = support.reason().unwrap_or_default().into();
                row.value = field.map(|_| boot_value.map_or(current, |(_, value)| value.clone()));
                plan.rows.push(row);
                continue;
            }
        };
        if let Some(value) = ini_value {
            let support = field_support(caps, key, value);
            if let Some(reason) = support.reason() {
                row.status = if matches!(support, Support::Unknown(_)) {
                    PlanStatus::Unknown
                } else {
                    PlanStatus::Unavailable
                };
                row.detail = reason.into();
            } else if let Some((env, effective)) = boot_value {
                if effective != value {
                    row.status = PlanStatus::Overridden;
                    row.value = Some(effective.clone());
                }
                row.detail = format!("Variável de boot da versão · {env}={effective}");
            } else if protected && current != value && !matches!(key, "frame_generator" | "frame_generation") {
                row.status = PlanStatus::Overridden;
                row.value = Some(current);
                row.detail = "INI do Ciclo 1 preservado. Ajuste o valor no Ciclo 1.".into();
            } else {
                let field = field.expect("suporte implica campo na matriz");
                if current != value {
                    plan.edits.insert(key.into(), value.into());
                }
                row.detail = format!("INI · {}", field.key);
                if key == "resolution" && let Some(actual) = boot_resolution(value)
                    && let Some(env) = &field.env
                {
                    row.detail = format!("INI · {} → {env}={actual} no boot", field.key);
                    if value != "default" && value != actual {
                        row.status = PlanStatus::Overridden;
                        row.value = Some(actual);
                        plan.edits.remove(key);
                    }
                }
            }
        }
        if row.status == PlanStatus::Applied {
            row.value = Some(requested.clone());
            if let Some(detail) = backend_detail {
                row.detail = detail.into();
            }
        }
        plan.rows.push(row);
    }
    plan
}

#[cfg(test)]
mod profile_tests {
    use super::*;

    fn test_ini() -> IniFile {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("target").join(format!(
            "sant-launcher-capabilities-{}-{:?}.ini",
            std::process::id(),
            std::thread::current().id(),
        ).replace(['(', ')'], ""));
        std::fs::write(&path, "upscaler = dlss\nframe_generator = fsr\n").unwrap();
        let ini = IniFile::load(&path).unwrap();
        std::fs::remove_file(path).unwrap();
        ini
    }

    fn test_build() -> BuildCapabilities {
        serde_json::from_value(serde_json::json!({
            "fields": {
                "upscaler": {"key": "upscaler", "values": ["dlss", "fsr"], "env": "LARP_UPSCALER"},
                "frame_generator": {"key": "frame_generator", "values": ["dlss", "fsr"]},
                "frame_generation": {"key": "frame_generation", "values": ["off", "2x", "3x", "4x"]},
                "resolution": {"key": "resolution", "values": ["1920x1080", "3840x2160"], "env": "VODKA_RESOLUTION"}
            },
            "backends": {}
        })).unwrap()
    }

    #[test]
    fn incompatible_and_unknown_values_keep_the_builds_ini() {
        let requested = Values::from([("upscaler".into(), "xess".into())]);
        let build = test_build();
        let ini = test_ini();
        for (caps, expected, fallback) in [
            (Some(&build), PlanStatus::Unavailable, Some("dlss")),
            (None, PlanStatus::Unknown, None),
        ] {
            let plan = plan(caps, &requested, &ini, &Values::new(), false, |_| None,
                |key, value| ChoiceRoute::Ini(field_support(caps, key, value)));
            assert_eq!(plan.rows.len(), 1);
            assert_eq!(plan.rows[0].requested, "xess");
            assert_eq!(plan.rows[0].status, expected);
            assert_eq!(plan.rows[0].value.as_deref(), fallback);
            assert!(plan.edits.is_empty());
        }
    }

    #[test]
    fn anr_plan_keeps_the_backend_preference_while_translating_the_ini() {
        let requested = Values::from([("frame_generator".into(), "anr".into())]);
        let build = test_build();
        let ini = test_ini();
        let route = |_: &str, _: &str| ChoiceRoute::Backend { ini_value: Some("dlss"), detail: "ANR" };
        let plan_open = plan(Some(&build), &requested, &ini, &Values::new(), false, |_| None, route);
        assert_eq!(plan_open.rows.len(), 1);
        assert_eq!(plan_open.rows[0].status, PlanStatus::Applied);
        assert_eq!(plan_open.rows[0].value.as_deref(), Some("anr"));
        assert_eq!(plan_open.edits["frame_generator"], "dlss");
        let ciclo1 = plan(Some(&build), &requested, &ini, &Values::new(), true, |_| None, route);
        assert_eq!(ciclo1.rows[0].status, PlanStatus::Applied);
        assert_eq!(ciclo1.edits["frame_generator"], "dlss");
        assert_eq!(requested["frame_generator"], "anr");
    }

    #[test]
    fn xefg_counts_each_profile_value_and_uses_no_ini_edits() {
        let requested = Values::from([
            ("frame_generator".into(), "xefg".into()),
            ("frame_generation".into(), "4x".into()),
        ]);
        let build = test_build();
        let plan = plan(Some(&build), &requested, &test_ini(), &Values::new(), false, |_| None, |_, _|
            ChoiceRoute::Backend { ini_value: None, detail: "XeFG 4x" });
        assert_eq!(plan.rows.len(), 2);
        assert!(plan.rows.iter().all(|row| row.status == PlanStatus::Applied));
        assert!(plan.edits.is_empty());
    }

    #[test]
    fn explicit_resolution_overridden_by_boot_is_not_counted_as_applied() {
        let requested = Values::from([("resolution".into(), "3840x2160".into())]);
        let build = test_build();
        let plan = plan(Some(&build), &requested, &test_ini(), &Values::new(), false,
            |_| Some("1920x1080".into()), |_, _| ChoiceRoute::Ini(Support::Ready));
        assert_eq!(plan.rows[0].status, PlanStatus::Overridden);
        assert_eq!(plan.rows[0].value.as_deref(), Some("1920x1080"));
        assert!(plan.edits.is_empty());
    }
}
