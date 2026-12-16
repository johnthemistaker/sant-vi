//! Catálogo completo de opções do `settings.ini` gerado diretamente de
//! `codigo/larp/crates/larp-game/src/settings.rs` (commit `aae4e6e`).
//!
//! Inclui chave, rótulo, escolhas, momento de aplicação (Now / Reset / Start),
//! descrição, aliases de chaves renomeadas e separação explícita das opções
//! untested sem leitor encontrado ("Opções sem efeito comprovado").

use crate::core::manifest::check_no_reparse;
use crate::core::model::{Res, Values};
use sha2::{Digest, Sha256};
use std::collections::BTreeMap;
use std::fs;
use std::path::Path;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ApplyWhen {
    Now,
    Reset,
    Start(&'static str),
}

impl ApplyWhen {
    pub fn detail(self) -> String {
        match self {
            Self::Now => "Aplica em tempo real pelo gerenciador do jogo ou da camada (Now).".into(),
            Self::Reset => "Aplica ao vivo mediante reset de frame do renderizador (Reset).".into(),
            Self::Start(why) => format!("Aplica somente na próxima abertura (Start): {why}."),
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum SettingSection {
    Picture,
    Untested,
    /// Opções untested em `settings.rs` marcadas com "no reader of it was found".
    NoReader,
    CacheLayer,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ControlKind {
    Toggle,
    Slider,
    Stepper,
    Path,
}

#[derive(Clone, Copy, Debug)]
pub struct ChoiceDef {
    pub value: &'static str,
    pub label: &'static str,
    pub number: f64,
}

#[derive(Clone, Copy, Debug)]
pub struct SettingDef {
    pub key: &'static str,
    pub ini_section: &'static str,
    pub section: SettingSection,
    pub group: &'static str,
    pub label: &'static str,
    pub label_en: &'static str,
    pub about: &'static str,
    pub when: ApplyWhen,
    pub env: Option<&'static str>,
    pub default_label: &'static str,
    pub control: ControlKind,
    pub choices: &'static [ChoiceDef],
    pub no_reader: bool,
}

/// Chaves antigas aceitas na leitura e convertidas para o nome atual (`RENAMED_KEYS` em `settings.rs`).
pub const RENAMED_KEYS: &[(&str, &str)] = &[
    ("lod_scale", "object_detail_distance"),
    ("tex_lod_scale_global", "texture_distance_all"),
    ("tex_lod_scale_mat_high", "texture_distance_high_mat"),
    ("tex_lod_scale_mat_med", "texture_distance_medium_mat"),
    ("tex_lod_scale_mat_low", "texture_distance_low_mat"),
    ("tex_lod_scale_buildings", "texture_distance_buildings"),
    ("tex_lod_scale_objects", "texture_distance_objects"),
    ("tex_lod_scale_hd", "texture_distance_hd_models"),
    ("tex_lod_scale_orphan_hd", "texture_distance_lone_hd"),
    ("tex_lod_scale_lod", "texture_distance_distant"),
    ("tex_lod_scale_slod1", "texture_distance_far_1"),
    ("tex_lod_scale_slod2", "texture_distance_far_2"),
    ("tex_lod_scale_slod3", "texture_distance_far_3"),
    ("tex_lod_scale_slod4", "texture_distance_far_4"),
    ("max_tex_upgrades_per_frame", "texture_upgrades_a_frame"),
    ("decoration_resolution_shift", "decoration_texture_shift"),
    ("manual_mip_bias", "texture_level_bias"),
    ("ped_max_texture_quality", "people_texture_limit"),
    ("ped_prop_max_texture_quality", "people_props_texture_limit"),
    ("vehicle_max_texture_quality", "vehicle_texture_limit"),
    ("weapon_max_texture_quality", "weapon_texture_limit"),
];

pub const SETTINGS: &[SettingDef] = &[
    SettingDef {
        key: "language",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA",
        label: "Idioma",
        label_en: "Language",
        about: "Idioma de exibição do menu, da sobreposição de desempenho e do advisor. Entra em vigor imediatamente.",
        when: ApplyWhen::Now,
        env: Some("LARP_LANGUAGE"),
        default_label: "Automático",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "en", label: "en", number: 0.0 }, ChoiceDef { value: "de", label: "de", number: 1.0 }, ChoiceDef { value: "fr", label: "fr", number: 2.0 }, ChoiceDef { value: "pl", label: "pl", number: 3.0 }, ChoiceDef { value: "tr", label: "tr", number: 4.0 }, ChoiceDef { value: "zh-CN", label: "zh-CN", number: 5.0 }, ChoiceDef { value: "zh-TW", label: "zh-TW", number: 6.0 }, ChoiceDef { value: "es", label: "es", number: 7.0 }, ChoiceDef { value: "pt-BR", label: "pt-BR", number: 8.0 }, ChoiceDef { value: "ru", label: "ru", number: 9.0 }, ChoiceDef { value: "it", label: "it", number: 10.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "resolution",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Resolução",
        label_en: "Resolution",
        about: "Tamanho de saída da janela e back buffers (a renderização interna do DLSS/FSR é fração desta saída). Após trocar a resolução, feche e reabra pelo lançador em vez do reinício interno do jogo, pois o cache do DirectStorage pode falhar nesse reinício.",
        when: ApplyWhen::Start("the title makes its window and back buffers at this size once, at start"),
        env: Some("LARP_RESOLUTION"),
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "3840x2400", label: "3840 × 2400", number: 251660640.0 }, ChoiceDef { value: "2560x1600", label: "2560 × 1600", number: 167773760.0 }, ChoiceDef { value: "1920x1200", label: "1920 × 1200", number: 125830320.0 }, ChoiceDef { value: "1680x1050", label: "1680 × 1050", number: 110101530.0 }, ChoiceDef { value: "1280x800", label: "1280 × 800", number: 83886880.0 }, ChoiceDef { value: "3840x2160", label: "3840 × 2160 (4K)", number: 251660400.0 }, ChoiceDef { value: "5120x1440", label: "5120 × 1440 (DQHD)", number: 335545760.0 }, ChoiceDef { value: "3440x1440", label: "3440 × 1440 (UWQHD)", number: 225445280.0 }, ChoiceDef { value: "2560x1440", label: "2560 × 1440 (1440p)", number: 167773600.0 }, ChoiceDef { value: "1920x1080", label: "1920 × 1080 (1080p)", number: 125830200.0 }, ChoiceDef { value: "1664x936", label: "1664 × 936 (936p)", number: 109052840.0 }, ChoiceDef { value: "1280x720", label: "1280 × 720 (720p)", number: 83886800.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "frame_rate",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "Limite de taxa de quadros",
        label_en: "Frame-rate cap",
        about: "Limite de quadros por segundo. A Next usa o valor salvo no arquivo de configurações do jogo.",
        when: ApplyWhen::Now,
        env: Some("LARP_FRAME_RATE"),
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "20", label: "20", number: 20.0 }, ChoiceDef { value: "30", label: "30", number: 30.0 }, ChoiceDef { value: "40", label: "40", number: 40.0 }, ChoiceDef { value: "60", label: "60", number: 60.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "upscaler",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Upscaler",
        label_en: "Upscaler",
        about: "Upscaling da imagem: NVIDIA DLSS ou AMD FSR (FSR 4 quando disponível, senão FSR 3.1), em vez do upscaler do jogo.",
        when: ApplyWhen::Reset,
        env: Some("LARP_UPSCALER"),
        default_label: "DLSS se disponível, senão FSR",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "off", label: "Upscaler do título", number: 0.0 }, ChoiceDef { value: "dlss", label: "NVIDIA DLSS", number: 1.0 }, ChoiceDef { value: "fsr", label: "AMD FSR", number: 2.0 }, ChoiceDef { value: "dittosr", label: "DittoSR", number: 3.0 }, ChoiceDef { value: "xess", label: "Intel XeSS", number: f64::NAN }],
        no_reader: false,
    },
    SettingDef {
        key: "upscaler_mode",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Modo do upscaler",
        label_en: "Upscaler mode",
        about: "Escala de renderização com DLSS/FSR: qualidade 0,667; balanceado 0,58; desempenho 0,5; ultra desempenho 0,333.",
        when: ApplyWhen::Reset,
        env: Some("LARP_UPSCALER_SCALE"),
        default_label: "Desempenho (50%)",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "native", label: "Nativo (100%)", number: 1.0 }, ChoiceDef { value: "ultra quality", label: "Ultra Qualidade (77%)", number: 0.77 }, ChoiceDef { value: "quality", label: "Qualidade (67%)", number: 0.6666666666666666 }, ChoiceDef { value: "balanced", label: "Equilibrado (58%)", number: 0.58 }, ChoiceDef { value: "performance", label: "Desempenho (50%)", number: 0.5 }, ChoiceDef { value: "ultra performance", label: "Ultra Desempenho (33%)", number: 0.3333333333333333 }],
        no_reader: false,
    },
    SettingDef {
        key: "upscaler_sharpening",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Nitidez do upscaler",
        label_en: "Upscaler sharpening",
        about: "Nitidez após upscaling: RCAS no FSR, NVIDIA Image Scaling no DLSS e nenhuma no upscaler do jogo.",
        when: ApplyWhen::Now,
        env: Some("LARP_SHARPENING"),
        default_label: "Desativado",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "0.1", label: "0.1", number: 0.1 }, ChoiceDef { value: "0.2", label: "0.2", number: 0.2 }, ChoiceDef { value: "0.3", label: "0.3", number: 0.3 }, ChoiceDef { value: "0.4", label: "0.4", number: 0.4 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.6", label: "0.6", number: 0.6 }, ChoiceDef { value: "0.7", label: "0.7", number: 0.7 }, ChoiceDef { value: "0.8", label: "0.8", number: 0.8 }, ChoiceDef { value: "0.9", label: "0.9", number: 0.9 }, ChoiceDef { value: "1", label: "1", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "hud_placement",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA",
        label: "Posição do HUD",
        label_en: "HUD placement",
        about: "Posicionamento experimental do radar na saída ultrawide nativa.",
        when: ApplyWhen::Now,
        env: Some("LARP_HUD_PLACEMENT"),
        default_label: "Centralizado",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "centered", label: "Centralizado", number: 0.0 }, ChoiceDef { value: "screen edges", label: "Bordas da tela", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "hud_scale",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA",
        label: "Escala do HUD",
        label_en: "HUD scale",
        about: "Tamanho experimental do radar, ancorado no canto inferior esquerdo.",
        when: ApplyWhen::Now,
        env: Some("LARP_HUD_SCALE"),
        default_label: "100%",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "50%", label: "50%", number: 0.5 }, ChoiceDef { value: "75%", label: "75%", number: 0.75 }, ChoiceDef { value: "100%", label: "100%", number: 1.0 }, ChoiceDef { value: "125%", label: "125%", number: 1.25 }, ChoiceDef { value: "150%", label: "150%", number: 1.5 }],
        no_reader: false,
    },
    SettingDef {
        key: "exposure",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Exposição (EV)",
        label_en: "Exposure (EV)",
        about: "Deslocamento de brilho em tempo real em EV para a imagem final (-2,0 a +2,0 EV). Funciona imediatamente sem reiniciar.",
        when: ApplyWhen::Now,
        env: Some("LARP_EXPOSURE"),
        default_label: "0.0 EV",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "-2.0", label: "-2.0", number: -2.0 }, ChoiceDef { value: "-1.5", label: "-1.5", number: -1.5 }, ChoiceDef { value: "-1.0", label: "-1.0", number: -1.0 }, ChoiceDef { value: "-0.75", label: "-0.75", number: -0.75 }, ChoiceDef { value: "-0.5", label: "-0.5", number: -0.5 }, ChoiceDef { value: "-0.25", label: "-0.25", number: -0.25 }, ChoiceDef { value: "0.0", label: "0.0", number: 0.0 }, ChoiceDef { value: "+0.25", label: "+0.25", number: 0.25 }, ChoiceDef { value: "+0.5", label: "+0.5", number: 0.5 }, ChoiceDef { value: "+0.75", label: "+0.75", number: 0.75 }, ChoiceDef { value: "+1.0", label: "+1.0", number: 1.0 }, ChoiceDef { value: "+1.5", label: "+1.5", number: 1.5 }, ChoiceDef { value: "+2.0", label: "+2.0", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "frame_generation",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "Geração de quadros",
        label_en: "Frame generation",
        about: "Quadros gerados entre os quadros do jogo: 1 a 5 por quadro real (2x a 6x; FSR e DittoSR geram 1). Requer upscaling DLSS, FSR ou DittoSR.",
        when: ApplyWhen::Now,
        env: Some("LARP_FRAME_GENERATION"),
        default_label: "Desativado",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "2x", label: "2x", number: 1.0 }, ChoiceDef { value: "3x", label: "3x", number: 2.0 }, ChoiceDef { value: "4x", label: "4x", number: 3.0 }, ChoiceDef { value: "5x", label: "5x", number: 4.0 }, ChoiceDef { value: "6x", label: "6x", number: 5.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "frame_generator",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "Gerador de quadros",
        label_en: "Frame generator",
        about: "Motor de geração de quadros: NVIDIA DLSS (NGX ou Streamline), AMD FSR, MVFG (próprio da camada, até 6x) ou DittoSR. Todos funcionam com qualquer upscaler.",
        when: ApplyWhen::Now,
        env: Some("LARP_FRAME_GENERATOR"),
        default_label: "DLSS se disponível, senão FSR",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "dlss", label: "NVIDIA DLSS", number: 1.0 }, ChoiceDef { value: "fsr", label: "AMD FSR", number: 2.0 }, ChoiceDef { value: "mvfg", label: "MVFG (Camada)", number: 3.0 }, ChoiceDef { value: "ditto", label: "DittoSR", number: 4.0 }, ChoiceDef { value: "xefg", label: "Intel XeSS-FG", number: f64::NAN }, ChoiceDef { value: "xess", label: "Intel XeFG nativo", number: f64::NAN }],
        no_reader: false,
    },
    SettingDef {
        key: "reflex",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "NVIDIA Reflex",
        label_en: "NVIDIA Reflex",
        about: "Inicia a lógica de cada quadro o mais tarde possível para reduzir a latência de entrada. O Boost mantém o clock máximo (NVIDIA).",
        when: ApplyWhen::Now,
        env: Some("LARP_REFLEX"),
        default_label: "Ativado",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }, ChoiceDef { value: "boost", label: "Boost", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_detail",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Detalhe de textura",
        label_en: "Texture detail",
        about: "Texturas em streaming 1–2 níveis menos detalhadas; cada nível reduz cerca de 75% da VRAM das texturas próximas (veja F9).",
        when: ApplyWhen::Now,
        env: Some("LARP_TEXTURE_DETAIL"),
        default_label: "Completo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "full", label: "Completo", number: 0.0 }, ChoiceDef { value: "1 level down", label: "1 nível abaixo", number: 1.0 }, ChoiceDef { value: "2 levels down", label: "2 níveis abaixo", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "nvapi_cvv",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA",
        label: "VRAM visível pela CPU (NVAPI CVV)",
        label_en: "NVAPI CPU-Visible VRAM (CVV)",
        about: "VRAM visível pela CPU via NVIDIA NVAPI (opcional) para GPUs NVIDIA com Resizable BAR / BAR1 expandido (> 256 MiB) quando o D3D12 GPU_UPLOAD não está disponível (ex.: RTX 20 Turing ou RTX 30/40/50 no Windows 10 / pré-24H2). Desativado por padrão; aplicado na próxima inicialização.",
        when: ApplyWhen::Start("host GPU upload buffers are chosen once at device startup"),
        env: Some("LARP_CVV"),
        default_label: "Desativado",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "first_person",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA",
        label: "Visão em primeira pessoa",
        label_en: "First-person view",
        about: "A visão dos olhos do personagem, a pé e dirigindo (o jogo tem essa vista, mas nenhum controle a alcança). F7 também alterna. Somente na build 1.0.2.1.",
        when: ApplyWhen::Now,
        env: Some("LARP_FIRST_PERSON"),
        default_label: "Desativado",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "scaling_mode",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Escala de renderização",
        label_en: "Render scale (title's)",
        about: "O tamanho de renderização próprio do jogo como parte do tamanho de saída; a imagem é depois ampliada até a saída. Menor é mais rápido e mais suave. Com DLSS ou FSR ativado, o modo do upscaler define o tamanho no lugar dela.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "1/1", label: "1/1", number: 0.0 }, ChoiceDef { value: "1/2", label: "1/2", number: 1.0 }, ChoiceDef { value: "2/3", label: "2/3", number: 2.0 }, ChoiceDef { value: "3/4", label: "3/4", number: 3.0 }, ChoiceDef { value: "4/5", label: "4/5", number: 4.0 }, ChoiceDef { value: "5/6", label: "5/6", number: 5.0 }, ChoiceDef { value: "7/8", label: "7/8", number: 6.0 }, ChoiceDef { value: "9/10", label: "9/10", number: 7.0 }, ChoiceDef { value: "11/12", label: "11/12", number: 8.0 }, ChoiceDef { value: "14/15", label: "14/15", number: 9.0 }, ChoiceDef { value: "29/30", label: "29/30", number: 10.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "taa",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "Suavização temporal (TAA)",
        label_en: "Temporal anti-aliasing",
        about: "O anti-aliasing temporal do jogo: 0 desativa, acima de 0 ativa (1 é o padrão do jogo).",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "motion_blur",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Desfoque de movimento",
        label_en: "Motion blur",
        about: "O desfoque de movimento do jogo.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "motion_blur_limit",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Limite do desfoque de movimento",
        label_en: "Motion blur limit",
        about: "Comprimento máximo do desfoque de movimento (o padrão do jogo é 16).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "12", label: "12", number: 12.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }, ChoiceDef { value: "24", label: "24", number: 24.0 }, ChoiceDef { value: "32", label: "32", number: 32.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "motion_blur_scale",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Escala do desfoque de movimento",
        label_en: "Motion blur scale",
        about: "Intensidade do desfoque de movimento, um fator sobre o comprimento dele (o padrão do jogo é 1).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "gamma",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "IMAGEM E PÓS-PROCESSAMENTO",
        label: "Gama",
        label_en: "Gamma",
        about: "O gama da imagem, 2,4 no padrão 15 do jogo (gama x 0,0533 + 1,6).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "5", label: "5", number: 5.0 }, ChoiceDef { value: "6", label: "6", number: 6.0 }, ChoiceDef { value: "7", label: "7", number: 7.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "9", label: "9", number: 9.0 }, ChoiceDef { value: "10", label: "10", number: 10.0 }, ChoiceDef { value: "11", label: "11", number: 11.0 }, ChoiceDef { value: "12", label: "12", number: 12.0 }, ChoiceDef { value: "13", label: "13", number: 13.0 }, ChoiceDef { value: "14", label: "14", number: 14.0 }, ChoiceDef { value: "15", label: "15", number: 15.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }, ChoiceDef { value: "17", label: "17", number: 17.0 }, ChoiceDef { value: "18", label: "18", number: 18.0 }, ChoiceDef { value: "19", label: "19", number: 19.0 }, ChoiceDef { value: "20", label: "20", number: 20.0 }, ChoiceDef { value: "21", label: "21", number: 21.0 }, ChoiceDef { value: "22", label: "22", number: 22.0 }, ChoiceDef { value: "23", label: "23", number: 23.0 }, ChoiceDef { value: "24", label: "24", number: 24.0 }, ChoiceDef { value: "25", label: "25", number: 25.0 }, ChoiceDef { value: "26", label: "26", number: 26.0 }, ChoiceDef { value: "27", label: "27", number: 27.0 }, ChoiceDef { value: "28", label: "28", number: 28.0 }, ChoiceDef { value: "29", label: "29", number: 29.0 }, ChoiceDef { value: "30", label: "30", number: 30.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "sync_interval",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "Intervalo de sincronização",
        label_en: "Sync interval",
        about: "Atualizações de tela por quadro; define a taxa de quadros somente enquanto o limite de taxa de quadros é 0.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "desired_fps",
        ini_section: "untested",
        section: SettingSection::NoReader,
        group: "SEM EFEITO COMPROVADO",
        label: "Taxa de quadros desejada",
        label_en: "Desired frame rate",
        about: "Uma taxa de quadros que o jogo mantém junto ao limite; não foi encontrado nenhum código que leia esse valor. Nenhum leitor encontrado no código do título (sem efeito comprovado).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "30", label: "30", number: 30.0 }, ChoiceDef { value: "40", label: "40", number: 40.0 }, ChoiceDef { value: "60", label: "60", number: 60.0 }],
        no_reader: true,
    },
    SettingDef {
        key: "directional_shadow_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Qualidade de sombra do sol",
        label_en: "Sun shadow quality",
        about: "Qualidade das sombras do sol.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "global_illumination_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade da iluminação global",
        label_en: "Global illumination quality",
        about: "Qualidade da iluminação global.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "graphics_quality_preset",
        ini_section: "untested",
        section: SettingSection::NoReader,
        group: "SEM EFEITO COMPROVADO",
        label: "Predefinição gráfica",
        label_en: "Graphics quality preset",
        about: "O número da predefinição gráfica do jogo; não foi encontrado nenhum código que leia esse valor. Nenhum leitor encontrado no código do título (sem efeito comprovado).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }],
        no_reader: true,
    },
    SettingDef {
        key: "lighting_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade da iluminação",
        label_en: "Lighting quality",
        about: "Qualidade da iluminação.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "local_shadow_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Qualidade de sombra local",
        label_en: "Local shadow quality",
        about: "Qualidade das sombras de luzes locais.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "mirror_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade de espelhos",
        label_en: "Mirror quality",
        about: "Qualidade dos reflexos de espelhos.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "particle_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade de partículas",
        label_en: "Particle quality",
        about: "Qualidade das partículas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "reflection_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade de reflexos",
        label_en: "Reflection quality",
        about: "Qualidade dos reflexos.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "subsurface_scatter_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Espalhamento subsuperficial",
        label_en: "Subsurface scattering",
        about: "Qualidade do espalhamento subsuperficial (pele e semelhantes).",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "tessellation",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Tesselação",
        label_en: "Tessellation",
        about: "Nível de tesselação.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_quality",
        ini_section: "untested",
        section: SettingSection::NoReader,
        group: "SEM EFEITO COMPROVADO",
        label: "Qualidade de textura",
        label_en: "Texture quality",
        about: "Qualidade de textura; não foi encontrado nenhum código que leia esse valor. Nenhum leitor encontrado no código do título (sem efeito comprovado).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: true,
    },
    SettingDef {
        key: "volumetrics_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade dos volumétricos",
        label_en: "Volumetrics quality",
        about: "Qualidade de efeitos volumétricos, como neblina e feixes de luz.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ÁGUA",
        label: "Qualidade da água",
        label_en: "Water quality",
        about: "Qualidade da água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "async_compute_enabled",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "FILAS, MAPA E GPU",
        label: "Computação assíncrona",
        label_en: "Asynchronous compute",
        about: "Permite que o jogo execute trabalho na fila de computação assíncrona.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "alpha_transmission",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Luz em superfícies finas",
        label_en: "Light through thin surfaces",
        about: "Qualidade da luz através de superfícies finas (folhas, tecido).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "bvh_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Qualidade de estruturas RT",
        label_en: "Ray-tracing structure quality",
        about: "Qualidade das estruturas de ray tracing.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "damage_models_enabled",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Modelos de dano",
        label_en: "Damage models",
        about: "Modelos de dano de veículos e objetos.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "decal_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Qualidade de decalques",
        label_en: "Decal quality",
        about: "Qualidade dos decalques.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "decoration_texture_shift",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Redução textura decorativa",
        label_en: "Decoration texture shift",
        about: "Resolução das texturas de decoração, como redução em potência de dois.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "deepsurface_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade superfície profunda",
        label_en: "Deep surface quality",
        about: "Qualidade de superfícies profundas (neve, lama, areia que se deforma).",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "directional_screen_space_shadow_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras do sol em tela",
        label_en: "Sun screen-space shadows",
        about: "Qualidade das sombras do sol em espaço de tela.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "fur_display_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade de pelagem",
        label_en: "Fur display quality",
        about: "Qualidade da pelagem.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "grass_lod",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Distância de detalhe da grama",
        label_en: "Grass detail distance",
        about: "Escala de distância do detalhe da grama.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "hair_gpu_memory_budget",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Orçamento de memória de cabelo",
        label_en: "Hair memory budget",
        about: "Orçamento de memória de cabelo na placa.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "hair_simulation_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade de cabelo simulado",
        label_en: "Hair simulation quality",
        about: "Qualidade da simulação de cabelo.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "object_detail_distance",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "FILAS, MAPA E GPU",
        label: "Distância de detalhe de objetos",
        label_en: "Object detail distance",
        about: "Escala de distância do detalhe de objetos.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_all",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Distância de textura, todas",
        label_en: "Texture distance, all",
        about: "Escala de distância de detalhe de textura, todas as texturas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_high_mat",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Distância de textura, mat. alta",
        label_en: "Texture distance, high mat.",
        about: "Escala de distância de detalhe de textura, materiais em alta definição.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.0625", label: "0.0625", number: 0.0625 }, ChoiceDef { value: "0.125", label: "0.125", number: 0.125 }, ChoiceDef { value: "0.1875", label: "0.1875", number: 0.1875 }, ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.375", label: "0.375", number: 0.375 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "1", label: "1", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_medium_mat",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, mat. média",
        label_en: "Texture distance, medium mat.",
        about: "Escala de distância de detalhe de textura, materiais em definição média.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.125", label: "0.125", number: 0.125 }, ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.375", label: "0.375", number: 0.375 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_low_mat",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, mat. baixa",
        label_en: "Texture distance, low mat.",
        about: "Escala de distância de detalhe de textura, materiais em baixa definição.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_buildings",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Distância de textura, edifícios",
        label_en: "Texture distance, buildings",
        about: "Escala de distância de detalhe de textura, edifícios.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_objects",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Distância de textura, objetos",
        label_en: "Texture distance, objects",
        about: "Escala de distância de detalhe de textura, objetos.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_hd_models",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, modelos HD",
        label_en: "Texture distance, HD models",
        about: "Escala de distância de detalhe de textura, modelos em alta definição.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_lone_hd",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, HD sem pai",
        label_en: "Texture distance, lone HD",
        about: "Escala de distância de detalhe de textura, modelos em alta definição sem pai.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_distant",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Distância de textura, distantes",
        label_en: "Texture distance, distant",
        about: "Escala de distância de detalhe de textura, modelos distantes.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_far_1",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, distante 1",
        label_en: "Texture distance, far 1",
        about: "Escala de distância de detalhe de textura, modelos distantes, nível 1.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "6", label: "6", number: 6.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_far_2",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, distante 2",
        label_en: "Texture distance, far 2",
        about: "Escala de distância de detalhe de textura, modelos distantes, nível 2.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "6", label: "6", number: 6.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "12", label: "12", number: 12.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }, ChoiceDef { value: "32", label: "32", number: 32.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_far_3",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, distante 3",
        label_en: "Texture distance, far 3",
        about: "Escala de distância de detalhe de textura, modelos distantes, nível 3.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "12", label: "12", number: 12.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }, ChoiceDef { value: "24", label: "24", number: 24.0 }, ChoiceDef { value: "32", label: "32", number: 32.0 }, ChoiceDef { value: "64", label: "64", number: 64.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_distance_far_4",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Dist. de textura, distante 4",
        label_en: "Texture distance, far 4",
        about: "Escala de distância de detalhe de textura, modelos distantes, nível 4.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "8", label: "8", number: 8.0 }, ChoiceDef { value: "16", label: "16", number: 16.0 }, ChoiceDef { value: "24", label: "24", number: 24.0 }, ChoiceDef { value: "32", label: "32", number: 32.0 }, ChoiceDef { value: "48", label: "48", number: 48.0 }, ChoiceDef { value: "64", label: "64", number: 64.0 }, ChoiceDef { value: "128", label: "128", number: 128.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "small_cull_threshold",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Descarte de objetos pequenos",
        label_en: "Small object cull size",
        about: "Tamanho abaixo do qual objetos pequenos não são desenhados.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_upgrades_a_frame",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Atualiz. de textura/quadro",
        label_en: "Texture upgrades a frame",
        about: "O sistema de streaming faz no máximo esta quantidade de atualizações de detalhe de textura por quadro.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "5", label: "5", number: 5.0 }, ChoiceDef { value: "10", label: "10", number: 10.0 }, ChoiceDef { value: "20", label: "20", number: 20.0 }, ChoiceDef { value: "40", label: "40", number: 40.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_streaming_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Streaming de texturas",
        label_en: "Texture streaming quality",
        about: "Qualidade do streaming de texturas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "lens_flares_screen_res_div_exponent",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Resol. de reflexos de lente",
        label_en: "Lens flare resolution shift",
        about: "Resolução dos reflexos de lente, reduzida em potência de dois em relação à tela.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "people_texture_limit",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Limite de textura de pedestres",
        label_en: "People texture limit",
        about: "Qualidade máxima de textura de pedestres.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "people_props_texture_limit",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Limite textura props pedestres",
        label_en: "People props texture limit",
        about: "Qualidade máxima de textura de adereços de pedestres.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "pom_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Qualidade oclusão paralaxe",
        label_en: "Parallax occlusion quality",
        about: "Qualidade do mapeamento de oclusão por paralaxe.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "rt_directional_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras do sol por ray tracing",
        label_en: "Ray-traced sun shadows",
        about: "Sombras do sol por ray tracing.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "rt_local_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras locais por ray tracing",
        label_en: "Ray-traced local shadows",
        about: "Sombras de luzes locais por ray tracing.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "rt_lod_light_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras de luzes distantes RT",
        label_en: "Ray-traced distant lights",
        about: "Sombras de luzes distantes por ray tracing.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "rt_dynamic_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras móveis por RT",
        label_en: "Ray-traced moving shadows",
        about: "Sombras de objetos em movimento por ray tracing.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_alpha_shadow_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Qualidade sombras translúcidas",
        label_en: "See-through shadow quality",
        about: "Qualidade das sombras de superfícies translúcidas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_alpha_tinted_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras translúcidas coloridas",
        label_en: "Tinted see-through shadows",
        about: "Sombras coloridas de superfícies translúcidas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_grass_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras da grama",
        label_en: "Grass shadows",
        about: "Qualidade das sombras da grama.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_long_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras longas",
        label_en: "Long shadows",
        about: "Sombras longas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_particle_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras de partículas",
        label_en: "Particle shadows",
        about: "Sombras de partículas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "shadow_soft_shadows",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Sombras suaves",
        label_en: "Soft shadows",
        about: "Sombras suaves.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "sharpen_intensity",
        ini_section: "untested",
        section: SettingSection::NoReader,
        group: "SEM EFEITO COMPROVADO",
        label: "Intensidade de nitidez (av.)",
        label_en: "Sharpening strength (adv.)",
        about: "Uma segunda intensidade de nitidez, da parte avançada; não foi encontrado nenhum código que leia esse valor. Nenhum leitor encontrado no código do título (sem efeito comprovado).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "0.25", label: "0.25", number: 0.25 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "0.75", label: "0.75", number: 0.75 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "1.25", label: "1.25", number: 1.25 }, ChoiceDef { value: "1.5", label: "1.5", number: 1.5 }, ChoiceDef { value: "2", label: "2", number: 2.0 }],
        no_reader: true,
    },
    SettingDef {
        key: "ssro_sample_count",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Amostras em espaço de tela",
        label_en: "Screen-space samples",
        about: "Amostras do reflexo e da oclusão em espaço de tela.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "transfer_queues_enabled",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "FILAS, MAPA E GPU",
        label: "Filas de transferência",
        label_en: "Transfer queues",
        about: "Permite que o jogo use suas filas de transferência.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "tree_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade de árvores",
        label_en: "Tree quality",
        about: "Qualidade das árvores.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "tree_tessellation_enabled",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Tesselação de árvores",
        label_en: "Tree tessellation",
        about: "Tesselação de árvores.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "imposter_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Qualidade de impostores",
        label_en: "Imposter quality",
        about: "Qualidade dos impostores (substitutos planos para objetos distantes).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "vehicle_lod_bias",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Viés de detalhe de veículos",
        label_en: "Vehicle detail bias",
        about: "Viés de detalhe de veículos.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "-1", label: "-1", number: -1.0 }, ChoiceDef { value: "-0.5", label: "-0.5", number: -0.5 }, ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "1", label: "1", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "vehicle_texture_limit",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Limite de textura de veículos",
        label_en: "Vehicle texture limit",
        about: "Qualidade máxima de textura de veículos.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "vehicle_hd_count",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "CENÁRIO, VEGETAÇÃO E MODELOS",
        label: "Veículos em alta definição",
        label_en: "High-detail vehicles",
        about: "Veículos em alta definição ao mesmo tempo.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }, ChoiceDef { value: "4", label: "4", number: 4.0 }, ChoiceDef { value: "6", label: "6", number: 6.0 }, ChoiceDef { value: "8", label: "8", number: 8.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "volumetrics_lighting_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade de luz volumétrica",
        label_en: "Volumetric lighting quality",
        about: "Qualidade da iluminação de efeitos volumétricos.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "volumetrics_raymarch_resolution_unclamped",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Volumetria em resolução total",
        label_en: "Volumetric full resolution",
        about: "Ray marching de efeitos volumétricos sem limitação de resolução.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_lighting_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade de iluminação da água",
        label_en: "Water lighting quality",
        about: "Qualidade da iluminação da água.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_reflection_res_x",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Largura do reflexo da água",
        label_en: "Water reflection width",
        about: "Largura do reflexo da água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "256", label: "256", number: 256.0 }, ChoiceDef { value: "512", label: "512", number: 512.0 }, ChoiceDef { value: "1024", label: "1024", number: 1024.0 }, ChoiceDef { value: "2048", label: "2048", number: 2048.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_reflection_res_y",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Altura do reflexo da água",
        label_en: "Water reflection height",
        about: "Altura do reflexo da água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "128", label: "128", number: 128.0 }, ChoiceDef { value: "256", label: "256", number: 256.0 }, ChoiceDef { value: "512", label: "512", number: 512.0 }, ChoiceDef { value: "1024", label: "1024", number: 1024.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_reflection_ssr",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Reflexo da água em tela",
        label_en: "Water screen-space reflection",
        about: "Reflexos em espaço de tela na água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_simulation_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ÁGUA",
        label: "Qualidade da simulação da água",
        label_en: "Water simulation quality",
        about: "Qualidade da simulação da água.",
        when: ApplyWhen::Reset,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_surface_wave_sim_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ÁGUA",
        label: "Simulação de ondas da água",
        label_en: "Water wave simulation",
        about: "Qualidade da simulação de ondas da superfície da água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "water_tessellation_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ÁGUA",
        label: "Tesselação da água",
        label_en: "Water tessellation",
        about: "Tesselação da água.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "weapon_texture_limit",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Limite de textura de armas",
        label_en: "Weapon texture limit",
        about: "Qualidade máxima de textura de armas.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "world_height_shadow_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "SOMBRAS E RAY TRACING",
        label: "Qualidade sombra do relevo",
        label_en: "Height-map shadow quality",
        about: "Qualidade das sombras do mapa de altura do mundo.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "1", label: "1", number: 1.0 }, ChoiceDef { value: "2", label: "2", number: 2.0 }, ChoiceDef { value: "3", label: "3", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "map_msaa",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "FILAS, MAPA E GPU",
        label: "Multiamostragem do mapa",
        label_en: "Map multisampling",
        about: "Multiamostragem do mapa.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "vrs_enabled",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "FILAS, MAPA E GPU",
        label: "Sombreamento de taxa variável",
        label_en: "Variable-rate shading",
        about: "Sombreamento de taxa variável.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Toggle,
        choices: &[ChoiceDef { value: "off", label: "Desativado", number: 0.0 }, ChoiceDef { value: "on", label: "Ativado", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "timecycle_quality",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "ILUMINAÇÃO, REFLEXOS E VOLUMÉTRICOS",
        label: "Qualidade do ciclo de horário",
        label_en: "Time-of-day quality",
        about: "Qualidade dos efeitos de hora do dia.",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Stepper,
        choices: &[ChoiceDef { value: "low", label: "Baixo", number: 0.0 }, ChoiceDef { value: "medium", label: "Médio", number: 1.0 }, ChoiceDef { value: "high", label: "Alto", number: 2.0 }, ChoiceDef { value: "ultra", label: "Ultra", number: 3.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "texture_level_bias",
        ini_section: "untested",
        section: SettingSection::Untested,
        group: "TEXTURAS E STREAMING",
        label: "Viés de nível de textura",
        label_en: "Texture level bias",
        about: "Viés de nível de textura adicionado manualmente (abaixo de 0 mais nítido, acima de 0 mais desfocado).",
        when: ApplyWhen::Now,
        env: None,
        default_label: "Padrão do jogo",
        control: ControlKind::Slider,
        choices: &[ChoiceDef { value: "-2", label: "-2", number: -2.0 }, ChoiceDef { value: "-1", label: "-1", number: -1.0 }, ChoiceDef { value: "-0.5", label: "-0.5", number: -0.5 }, ChoiceDef { value: "0", label: "0", number: 0.0 }, ChoiceDef { value: "0.5", label: "0.5", number: 0.5 }, ChoiceDef { value: "1", label: "1", number: 1.0 }],
        no_reader: false,
    },
    SettingDef {
        key: "pipeline_cache_dir",
        ini_section: "layer",
        section: SettingSection::CacheLayer,
        group: "CACHE DA CAMADA",
        label: "Pasta externa de pipelines",
        label_en: "Pipeline cache directory",
        about: "Redireciona a pasta de cache de pipelines fora da instância padrão. Incompatível com o procedimento padrão de Jogar e Aquecer — mantenha em padrão.",
        when: ApplyWhen::Start("pasta de blobs definida uma vez na inicialização"),
        env: Some("LARP_PIPELINE_CACHE_DIR"),
        default_label: "Cache padrão da instância",
        control: ControlKind::Path,
        choices: &[],
        no_reader: false,
    },
    SettingDef {
        key: "keep_graphics_pipelines",
        ini_section: "layer",
        section: SettingSection::CacheLayer,
        group: "CACHE DA CAMADA",
        label: "Retenção integral de pipelines",
        label_en: "Keep graphics pipelines",
        about: "Mantém todas as pipelines gráficas residentes na memória. Incompatível com o procedimento padrão de Jogar e Aquecer — mantenha desativado.",
        when: ApplyWhen::Start("política de residência decidida na abertura"),
        env: Some("LARP_KEEP_GRAPHICS_PIPELINES"),
        default_label: "Desativado",
        control: ControlKind::Toggle,
        choices: &[
            ChoiceDef { value: "off", label: "Desativado", number: 0.0 },
            ChoiceDef { value: "on", label: "Ativado", number: 1.0 },
        ],
        no_reader: false,
    },
];

// Controles da Next fora do catálogo LARP comum.
pub const NEXT_SETTINGS: &[SettingDef] = &[
    SettingDef {
        key: "frame_warp_reach", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Alcance do Frame Warp", label_en: "Alcance do Frame Warp",
        about: "Limita a rotação por quadro. Acima de 1,9° pode borrar as bordas.", when: ApplyWhen::Now, env: Some("LARP_FRAME_WARP_MAX_DEG"), default_label: "1,9°",
        control: ControlKind::Slider, choices: &[ChoiceDef { value: "1.0", label: "1.0°", number: 1.0 }, ChoiceDef { value: "1.5", label: "1.5°", number: 1.5 }, ChoiceDef { value: "1.9", label: "1.9°", number: 1.9 }, ChoiceDef { value: "2.5", label: "2.5°", number: 2.5 }, ChoiceDef { value: "3.0", label: "3.0°", number: 3.0 }, ChoiceDef { value: "4.0", label: "4.0°", number: 4.0 }], no_reader: false,
    },
    SettingDef {
        key: "rain_fix", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Correção de chuva", label_en: "Correção de chuva",
        about: "Correção experimental de chuva; o efeito depende da versão do jogo.", when: ApplyWhen::Now, env: None, default_label: "Padrão do jogo",
        control: ControlKind::Toggle, choices: NEXT_ON_OFF, no_reader: false,
    },
    SettingDef {
        key: "neural_rendering", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Renderização neural · DLSS 5", label_en: "Renderização neural · DLSS 5",
        about: "Experimental; requer runtime compatível e um upscaler ativo.", when: ApplyWhen::Now, env: None, default_label: "Desativado",
        control: ControlKind::Toggle, choices: NEXT_ON_OFF, no_reader: false,
    },
    SettingDef {
        key: "neural_rendering_scale", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Resolução da renderização neural", label_en: "Resolução da renderização neural",
        about: "Reduzir a resolução do modelo diminui o trabalho da GPU e os detalhes finos.", when: ApplyWhen::Now, env: None, default_label: "100%",
        control: ControlKind::Stepper, choices: &[ChoiceDef { value: "100%", label: "100%", number: 1.0 }, ChoiceDef { value: "75%", label: "75%", number: 0.75 }, ChoiceDef { value: "50%", label: "50%", number: 0.5 }, ChoiceDef { value: "25%", label: "25%", number: 0.25 }], no_reader: false,
    },
    SettingDef {
        key: "first_person_fov", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Campo de visão em primeira pessoa", label_en: "Campo de visão em primeira pessoa",
        about: "Ângulo horizontal base em 16:9; o zoom da câmera continua ativo.", when: ApplyWhen::Now, env: None, default_label: "Padrão do jogo",
        control: ControlKind::Slider, choices: &[
            ChoiceDef { value: "70", label: "70°", number: 70.0 },
            ChoiceDef { value: "71", label: "71°", number: 71.0 },
            ChoiceDef { value: "72", label: "72°", number: 72.0 },
            ChoiceDef { value: "73", label: "73°", number: 73.0 },
            ChoiceDef { value: "74", label: "74°", number: 74.0 },
            ChoiceDef { value: "75", label: "75°", number: 75.0 },
            ChoiceDef { value: "76", label: "76°", number: 76.0 },
            ChoiceDef { value: "77", label: "77°", number: 77.0 },
            ChoiceDef { value: "78", label: "78°", number: 78.0 },
            ChoiceDef { value: "79", label: "79°", number: 79.0 },
            ChoiceDef { value: "80", label: "80°", number: 80.0 },
            ChoiceDef { value: "81", label: "81°", number: 81.0 },
            ChoiceDef { value: "82", label: "82°", number: 82.0 },
            ChoiceDef { value: "83", label: "83°", number: 83.0 },
            ChoiceDef { value: "84", label: "84°", number: 84.0 },
            ChoiceDef { value: "85", label: "85°", number: 85.0 },
            ChoiceDef { value: "86", label: "86°", number: 86.0 },
            ChoiceDef { value: "87", label: "87°", number: 87.0 },
            ChoiceDef { value: "88", label: "88°", number: 88.0 },
            ChoiceDef { value: "89", label: "89°", number: 89.0 },
            ChoiceDef { value: "90", label: "90°", number: 90.0 },
            ChoiceDef { value: "91", label: "91°", number: 91.0 },
            ChoiceDef { value: "92", label: "92°", number: 92.0 },
            ChoiceDef { value: "93", label: "93°", number: 93.0 },
            ChoiceDef { value: "94", label: "94°", number: 94.0 },
            ChoiceDef { value: "95", label: "95°", number: 95.0 },
            ChoiceDef { value: "96", label: "96°", number: 96.0 },
            ChoiceDef { value: "97", label: "97°", number: 97.0 },
            ChoiceDef { value: "98", label: "98°", number: 98.0 },
            ChoiceDef { value: "99", label: "99°", number: 99.0 },
            ChoiceDef { value: "100", label: "100°", number: 100.0 },
            ChoiceDef { value: "101", label: "101°", number: 101.0 },
            ChoiceDef { value: "102", label: "102°", number: 102.0 },
            ChoiceDef { value: "103", label: "103°", number: 103.0 },
            ChoiceDef { value: "104", label: "104°", number: 104.0 },
            ChoiceDef { value: "105", label: "105°", number: 105.0 },
            ChoiceDef { value: "106", label: "106°", number: 106.0 },
            ChoiceDef { value: "107", label: "107°", number: 107.0 },
            ChoiceDef { value: "108", label: "108°", number: 108.0 },
            ChoiceDef { value: "109", label: "109°", number: 109.0 },
            ChoiceDef { value: "110", label: "110°", number: 110.0 },
            ChoiceDef { value: "111", label: "111°", number: 111.0 },
            ChoiceDef { value: "112", label: "112°", number: 112.0 },
            ChoiceDef { value: "113", label: "113°", number: 113.0 },
            ChoiceDef { value: "114", label: "114°", number: 114.0 },
            ChoiceDef { value: "115", label: "115°", number: 115.0 },
            ChoiceDef { value: "116", label: "116°", number: 116.0 },
            ChoiceDef { value: "117", label: "117°", number: 117.0 },
            ChoiceDef { value: "118", label: "118°", number: 118.0 },
            ChoiceDef { value: "119", label: "119°", number: 119.0 },
            ChoiceDef { value: "120", label: "120°", number: 120.0 }
        ], no_reader: false,
    },
    SettingDef {
        key: "depth_of_field", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Profundidade de campo", label_en: "Profundidade de campo",
        about: "Experimental. Desativar remove o desfoque de profundidade; exige reiniciar.", when: ApplyWhen::Start("shaders traduzidos na abertura"), env: Some("LARP_DEPTH_OF_FIELD"), default_label: "Ativado",
        control: ControlKind::Toggle, choices: NEXT_ON_OFF, no_reader: false,
    },

    SettingDef {
        key: "performance_hud", ini_section: "picture", section: SettingSection::Picture,
        group: "INTERFACE, CÂMERA E CAMADA", label: "Indicador de desempenho",
        label_en: "Performance HUD", about: "Exibe o desempenho em modo compacto ou detalhado.",
        when: ApplyWhen::Now, env: None, default_label: "Desativado", control: ControlKind::Stepper,
        choices: &[
            ChoiceDef { value: "off", label: "Desativado", number: 0.0 },
            ChoiceDef { value: "compact", label: "Compacto", number: 1.0 },
            ChoiceDef { value: "detailed", label: "Detalhado", number: 2.0 },
        ], no_reader: false,
    },
    SettingDef {
        key: "frame_warp",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "QUADROS E LATÊNCIA",
        label: "Reflex 2 · Frame Warp (experimental)",
        label_en: "NVIDIA Reflex 2 Frame Warp",
        about: "Funciona sem geração de quadros e, experimentalmente, com DLSS-G 2× a 4×. Com geração FSR ou XeSS, o Frame Warp fica pausado. Use DLSS e Reflex ligado ou Boost. Confira a atividade no F9.",
        when: ApplyWhen::Start("depende do SDK do Reflex 2"),
        env: Some("LARP_FRAME_WARP"),
        default_label: "Desativado",
        control: ControlKind::Toggle,
        choices: NEXT_ON_OFF,
        no_reader: false,
    },
    SettingDef {
        key: "ray_reconstruction",
        ini_section: "picture",
        section: SettingSection::Picture,
        group: "EXIBIÇÃO E UPSCALER",
        label: "DLSS Ray Reconstruction",
        label_en: "DLSS Ray Reconstruction",
        about: "Reconstrói a iluminação por ray tracing com DLSS e requer a DLL de Ray Reconstruction.",
        when: ApplyWhen::Start("depende da inicialização do DLSS"),
        env: Some("LARP_RR"),
        default_label: "Desativado",
        control: ControlKind::Toggle,
        choices: NEXT_ON_OFF,
        no_reader: false,
    },
];

const NEXT_ON_OFF: &[ChoiceDef] = &[
    ChoiceDef { value: "off", label: "Desativado", number: 0.0 },
    ChoiceDef { value: "on", label: "Ativado", number: 1.0 },
];

pub fn find_setting(key: &str) -> Option<&'static SettingDef> {
    let canonical = canonical_key(key);
    SETTINGS.iter().chain(NEXT_SETTINGS).find(|s| s.key == canonical)
}

pub fn canonical_key(key: &str) -> &str {
    RENAMED_KEYS
        .iter()
        .find(|(old, _)| *old == key)
        .map(|(_, new)| *new)
        .unwrap_or(key)
}

pub fn choice_label(def: &SettingDef, value: &str) -> String {
    if value.eq_ignore_ascii_case("default") {
        if def.default_label == "Padrão do jogo" { return def.default_label.to_owned(); }
        return format!("Padrão ({})", def.default_label);
    }
    def.choices
        .iter()
        .find(|c| c.value.eq_ignore_ascii_case(value))
        .map(|c| c.label.to_owned())
        .unwrap_or_else(|| value.to_owned())
}

/// Calcula a resolução interna efetiva de renderização do upscaler (arredondada ao múltiplo de 16 px,
/// conforme `settings.rs`: native 1, ultra quality 0.77, quality 2/3, balanced 0.58, performance 0.5, ultra performance 1/3).
pub fn upscaler_render_size(output_res: &str, upscaler: &str, mode: &str) -> Option<(u32, u32)> {
    let (w_s, h_s) = output_res.split_once('x')?;
    let ow: f64 = w_s.parse().ok()?;
    let oh: f64 = h_s.parse().ok()?;
    let scale = if upscaler.eq_ignore_ascii_case("off") {
        2.0 / 3.0
    } else {
        match mode.to_ascii_lowercase().as_str() {
            "native" => 1.0,
            "ultra quality" => 0.77,
            "quality" => 2.0 / 3.0,
            "balanced" => 0.58,
            "performance" | "default" => 0.5,
            "ultra performance" => 1.0 / 3.0,
            _ => 0.5,
        }
    };
    let round16 = |v: f64| -> u32 { (((v / 16.0).round() as u32).max(1)) * 16 };
    Some((round16(ow * scale), round16(oh * scale)))
}

#[derive(Clone, Copy, Debug)]
enum Encoding {
    Utf8,
    Utf8Bom,
    Utf16Le,
    Utf16Be,
    Bytes,
}

#[derive(Clone, Debug)]
pub struct IniFile {
    pub sha256: String,
    pub values: Values,
    text: String,
    encoding: Encoding,
}

impl IniFile {
    pub fn load(path: &Path) -> Res<Self> {
        check_no_reparse(path)?;
        let bytes = fs::read(path).map_err(|e| e.to_string())?;
        let (text, encoding) = decode(&bytes)?;
        let mut values = Values::new();
        let mut section = "";
        for line in text.lines() {
            let header = line.split([';', '#']).next().unwrap_or("").trim();
            if header.starts_with('[') && header.ends_with(']') {
                section = header[1..header.len() - 1].trim();
                continue;
            }
            if let Some((raw_key, raw_val)) = parse_entry(line) {
                let key = canonical_key(raw_key);
                if key == "performance_hud" && !section.eq_ignore_ascii_case("picture") { continue; }
                if let Some(def) = find_setting(key) {
                    if let Some(norm) = normalize_value(def, raw_val) {
                        values.insert(key.to_owned(), norm);
                    }
                }
            }
        }
        Ok(Self {
            sha256: format!("{:X}", Sha256::digest(&bytes)),
            values,
            text,
            encoding,
        })
    }

    pub fn value_or_default<'a>(&'a self, key: &str) -> &'a str {
        self.values.get(key).map(String::as_str).unwrap_or("default")
    }

    pub fn build_value(&self, canonical: &str, native: &str, options: &[String]) -> Option<String> {
        let value = self.text.lines().rev().find_map(|line| {
            let (key, value) = parse_entry(line)?;
            (key.eq_ignore_ascii_case(native) || canonical_key(key) == canonical).then_some(value)
        })?;
        options.iter().find(|option| option.eq_ignore_ascii_case(value)).cloned()
            .or_else(|| find_setting(canonical).and_then(|def| normalize_value(def, value))
                .filter(|value| value == "default" || options.contains(value)))
    }

    /// Atualiza somente chaves conhecidas preservando BOM, quebras de linha, comentários e linhas estrangeiras.
    #[cfg(test)]
    pub fn apply_changes(&self, changes: &Values) -> Res<Vec<u8>> {
        self.apply_build_changes(changes, None)
    }

    pub fn apply_build_changes(&self, changes: &Values, build: Option<&super::capabilities::BuildCapabilities>) -> Res<Vec<u8>> {
        let newline = if self.text.contains("\r\n") { "\r\n" } else { "\n" };
        let mut lines: Vec<String> = self.text.split_inclusive('\n').map(str::to_owned).collect();
        let mut added: BTreeMap<&str, Vec<String>> = BTreeMap::new();

        for (key, raw_val) in changes {
            let def = find_setting(key).ok_or_else(|| format!("Opção desconhecida: {key}."))?;
            let field = build.and_then(|build| build.fields.get(key));
            let native = field.map_or(def.key, |field| field.key.as_str());
            let value = if field.is_some_and(|field| field.accepts(raw_val)) {
                raw_val.clone()
            } else {
                normalize_value(def, raw_val).ok_or_else(|| format!("Valor inválido para {}: {raw_val}.", def.label))?
            };
            let matching = |line: &str| parse_entry(line).is_some_and(|(old, _)|
                old.eq_ignore_ascii_case(native) || canonical_key(old) == def.key);
            let mut section = String::new();
            let mut matched = None;
            for (i, line) in lines.iter().enumerate() {
                let header = line.split([';', '#']).next().unwrap_or("").trim();
                if header.starts_with('[') && header.ends_with(']') {
                    section = header[1..header.len() - 1].trim().to_owned();
                } else if matching(line) && (key != "performance_hud" || section.eq_ignore_ascii_case(def.ini_section)) {
                    matched = Some(i);
                }
            }
            if let Some(i) = matched {
                let line = &mut lines[i];
                if let Some((old, _)) = parse_entry(line) && old != native && field.is_some() {
                    let start = line.len() - line.trim_start().len();
                    let end = start + old.len();
                    line.replace_range(start..end, native);
                }
                let eq = line.find('=').ok_or("Linha INI inválida.")? + 1;
                let end = eq + line[eq..].find([';', '#', '\r', '\n']).unwrap_or(line.len() - eq);
                let start = eq + line[eq..end].len() - line[eq..end].trim_start().len();
                let stop = eq + line[eq..end].trim_end().len();
                if start <= stop {
                    line.replace_range(start..stop, &value);
                } else {
                    line.insert_str(start, &value);
                }
            } else if value != "default" {
                added
                    .entry(def.ini_section)
                    .or_default()
                    .push(format!("{native} = {value}{newline}"));
            }
        }

        for (section, mut new_lines) in added {
            let header = format!("[{section}]");
            if let Some(i) = lines.iter().rposition(|line| {
                line.split([';', '#']).next().unwrap_or("").trim() == header
            }) {
                if !lines[i].ends_with('\n') {
                    lines[i].push_str(newline);
                }
                lines.splice(i + 1..i + 1, new_lines);
            } else {
                if let Some(last) = lines.last_mut() {
                    if !last.ends_with('\n') {
                        last.push_str(newline);
                    }
                    last.push_str(newline);
                }
                lines.push(format!("{header}{newline}"));
                lines.append(&mut new_lines);
            }
        }

        encode(&lines.concat(), self.encoding)
    }
}

pub fn parse_entry(line: &str) -> Option<(&str, &str)> {
    let line = line.trim();
    if line.starts_with([';', '#', '[']) {
        return None;
    }
    let (key, value) = line.split_once('=')?;
    Some((key.trim(), value.split([';', '#']).next()?.trim()))
}

pub fn normalize_value(def: &SettingDef, value: &str) -> Option<String> {
    let value = value.trim();
    if value.eq_ignore_ascii_case("default") {
        return Some("default".into());
    }
    if def.control == ControlKind::Path {
        return (!value.is_empty() && !value.contains(['\0', '\n', '\r', ';', '#']))
            .then(|| value.to_owned());
    }
    let aliased = match (def.key, value.to_ascii_lowercase().as_str()) {
        ("resolution", "4k" | "2160p") => "3840x2160",
        ("resolution", "1440p") => "2560x1440",
        ("resolution", "1080p") => "1920x1080",
        ("resolution", "936p") => "1664x936",
        ("resolution", "720p") => "1280x720",
        _ => value,
    };
    let num = aliased.parse::<f64>().ok();
    def.choices
        .iter()
        .find(|c| {
            c.value.eq_ignore_ascii_case(aliased)
                || num.is_some_and(|a| (a - c.number).abs() < 0.0001)
        })
        .map(|c| c.value.to_owned())
}

fn decode(bytes: &[u8]) -> Res<(String, Encoding)> {
    if let Some(rest) = bytes.strip_prefix(&[239, 187, 191]) {
        return Ok((
            std::str::from_utf8(rest).map_err(|e| e.to_string())?.into(),
            Encoding::Utf8Bom,
        ));
    }
    if bytes.starts_with(&[255, 254]) || bytes.starts_with(&[254, 255]) {
        let le = bytes[0] == 255;
        if bytes.len() % 2 != 0 {
            return Err("settings.ini inválido em UTF-16.".into());
        }
        let words: Vec<u16> = bytes[2..]
            .chunks_exact(2)
            .map(|w| if le { u16::from_le_bytes([w[0], w[1]]) } else { u16::from_be_bytes([w[0], w[1]]) })
            .collect();
        return Ok((
            String::from_utf16(&words).map_err(|e| e.to_string())?,
            if le { Encoding::Utf16Le } else { Encoding::Utf16Be },
        ));
    }
    Ok(match std::str::from_utf8(bytes) {
        Ok(text) => (text.into(), Encoding::Utf8),
        Err(_) => (bytes.iter().map(|b| char::from(*b)).collect(), Encoding::Bytes),
    })
}

fn encode(text: &str, encoding: Encoding) -> Res<Vec<u8>> {
    let mut out = Vec::new();
    match encoding {
        Encoding::Utf8 => out.extend_from_slice(text.as_bytes()),
        Encoding::Utf8Bom => {
            out.extend_from_slice(&[239, 187, 191]);
            out.extend_from_slice(text.as_bytes());
        }
        Encoding::Utf16Le | Encoding::Utf16Be => {
            let le = matches!(encoding, Encoding::Utf16Le);
            out.extend_from_slice(if le { &[255, 254] } else { &[254, 255] });
            for w in text.encode_utf16() {
                out.extend(if le { w.to_le_bytes() } else { w.to_be_bytes() });
            }
        }
        Encoding::Bytes => {
            for c in text.chars() {
                out.push(u8::try_from(c as u32).map_err(|_| "INI legado incompatível com o caractere.")?);
            }
        }
    }
    Ok(out)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn contains_all_103_larp_settings_plus_2_cache_and_4_no_reader() {
        assert_eq!(SETTINGS.len(), 105);
        let no_readers: Vec<&str> = SETTINGS.iter().filter(|s| s.no_reader).map(|s| s.key).collect();
        assert_eq!(
            no_readers,
            ["desired_fps", "graphics_quality_preset", "texture_quality", "sharpen_intensity"]
        );
        assert!(no_readers.iter().all(|k| find_setting(k).unwrap().section == SettingSection::NoReader));
    }

    #[test]
    fn next_native_options_roundtrip_without_legacy_aliases() {
        let ini = IniFile {
            sha256: String::new(), values: Values::new(), encoding: Encoding::Utf8Bom,
            text: "[picture]\r\nframe_generator = dlss ; motor\r\ncustom = keep\r\n".into(),
        };
        let changes = Values::from([
            ("frame_generator".into(), "xess".into()),
            ("frame_generation".into(), "4x".into()),
            ("upscaler".into(), "dlss".into()),
            ("reflex".into(), "boost".into()),
            ("frame_warp".into(), "off".into()),
            ("ray_reconstruction".into(), "on".into()),
        ]);
        let (text, _) = decode(&ini.apply_changes(&changes).unwrap()).unwrap();
        assert!(text.contains("frame_generator = xess ; motor\r\ncustom = keep\r\n"));
        assert!(!text.contains("xefg"));
        for (key, value) in changes {
            let raw = text.lines().filter_map(parse_entry).find(|(name, _)| *name == key).unwrap().1;
            assert_eq!(normalize_value(find_setting(&key).unwrap(), raw), Some(value));
        }
    }

    #[test]
    fn v075_options_roundtrip_preserves_bom_comments_and_unknown_keys() {
        let ini = IniFile { sha256: String::new(), values: Values::new(), encoding: Encoding::Utf8Bom,
            text: "[picture]\r\nrain_fix = off ; chuva\r\ncustom = keep\r\n".into() };
        let changes = Values::from([
            ("rain_fix".into(), "on".into()), ("frame_warp_reach".into(), "1.9".into()),
            ("neural_rendering".into(), "on".into()), ("neural_rendering_scale".into(), "75%".into()),
            ("first_person_fov".into(), "91".into()), ("depth_of_field".into(), "off".into()),
        ]);
        let bytes = ini.apply_changes(&changes).unwrap();
        assert!(bytes.starts_with(&[239, 187, 191]));
        let (text, _) = decode(&bytes).unwrap();
        assert!(text.contains("rain_fix = on ; chuva\r\ncustom = keep\r\n"));
        assert!(!text.replace("\r\n", "").contains('\n'));
        for (key, value) in changes {
            let raw = text.lines().filter_map(parse_entry).find(|(name, _)| *name == key).unwrap().1;
            assert_eq!(normalize_value(find_setting(&key).unwrap(), raw), Some(value));
        }
        assert!(normalize_value(find_setting("first_person_fov").unwrap(), "121").is_none());
    }

    #[test]
    fn next_hud_is_written_only_in_picture_and_preserves_other_sections() {
        let ini = IniFile { sha256: String::new(), values: Values::new(), encoding: Encoding::Utf8,
            text: "[picture]\nforeign = keep\n[other]\nperformance_hud = external\n".into() };
        let changes = Values::from([("performance_hud".into(), "compact".into())]);
        let (text, _) = decode(&ini.apply_changes(&changes).unwrap()).unwrap();
        assert_eq!(text, "[picture]\nperformance_hud = compact\nforeign = keep\n[other]\nperformance_hud = external\n");
        let ini = IniFile { text, ..ini };
        let (text, _) = decode(&ini.apply_changes(&Values::from([("performance_hud".into(), "detailed".into())])).unwrap()).unwrap();
        assert!(text.contains("performance_hud = detailed\nforeign = keep"));
        assert!(text.contains("[other]\nperformance_hud = external"));
    }

    #[test]
    fn preserves_bom_comments_and_unknown_lines_on_update() {
        let text = "[picture]\r\nresolution = 1080p  ; manter\r\nforeign = value\r\n[untested]\r\nlod_scale = 1\r\n";
        let ini = IniFile {
            sha256: String::new(),
            values: Values::new(),
            text: text.into(),
            encoding: Encoding::Utf8Bom,
        };
        let changes = Values::from([
            ("resolution".into(), "1440p".into()),
            ("object_detail_distance".into(), "0.75".into()),
        ]);
        let bytes = ini.apply_changes(&changes).unwrap();
        assert!(bytes.starts_with(&[239, 187, 191]));
        let (next, _) = decode(&bytes).unwrap();
        assert_eq!(
            next,
            "[picture]\r\nresolution = 2560x1440  ; manter\r\nforeign = value\r\n[untested]\r\nlod_scale = 0.75\r\n"
        );
    }

    #[test]
    fn portable_profile_reports_unsupported_vodka_modes_and_protects_ciclo1() {
        use crate::core::capabilities::{ChoiceRoute, Matrix, PlanStatus, field_support, plan};
        let matrix: Matrix = serde_json::from_value(serde_json::json!({"builds":{
            "vodka":{"fields":{
                "resolution":{"key":"resolution","values":["1920x1080"],"env":"LARP_RESOLUTION"},
                "upscaler_mode":{"key":"upscaler_mode","values":["balanced"]}
            },"backends":{}},
            "ciclo1":{"fields":{
                "resolution":{"key":"resolution","values":["1920x1080"]},
                "upscaler_mode":{"key":"upscaler_mode","values":["native"]}
            },"backends":{}}
        }})).unwrap();
        let ini = IniFile {
            sha256: String::new(),
            values: Values::new(),
            text: "[picture]\nresolution = 1280x720\nupscaler_mode = balanced\n".into(),
            encoding: Encoding::Utf8,
        };
        let profile = Values::from([
            ("resolution".into(), "1920x1080".into()), ("upscaler_mode".into(), "native".into()),
        ]);
        let vodka = matrix.build("vodka");
        let next = plan(vodka, &profile, &ini, &Values::new(), false, |v| Some(v.to_owned()), |k,v| ChoiceRoute::Ini(field_support(vodka,k,v)));
        assert!(!next.edits.contains_key("upscaler_mode"));
        assert!(next.rows.iter().any(|r| r.key == "upscaler_mode" && r.status == PlanStatus::Unavailable));
        assert!(next.rows.iter().any(|row| row.key == "resolution" && row.detail.contains("LARP_RESOLUTION=1920x1080")));
        let ciclo1 = matrix.build("ciclo1");
        let next = plan(ciclo1, &profile, &ini, &Values::new(), true, |_| None, |k,v| ChoiceRoute::Ini(field_support(ciclo1,k,v)));
        assert!(next.edits.is_empty());
        assert!(next.rows.iter().all(|row| row.status != PlanStatus::Applied));
    }

    #[test]
    fn portable_profile_uses_native_key_and_preserves_unrelated_settings() {
        use crate::core::capabilities::BuildCapabilities;
        let ini = IniFile {
            sha256: String::new(),
            values: Values::new(),
            text: "[untested]\ntexture_distance_all = 1  ; manter\nforeign = yes\n".into(),
            encoding: Encoding::Utf8,
        };
        let build: BuildCapabilities = serde_json::from_str(r#"{"fields":{"texture_distance_all":{"key":"tex_lod_scale_global","values":["1","2"],"env":null}},"backends":{}}"#).unwrap();
        let changes = Values::from([("texture_distance_all".into(), "2".into())]);
        let out = ini.apply_build_changes(&changes, Some(&build)).unwrap();
        assert_eq!(String::from_utf8(out).unwrap(), "[untested]\ntex_lod_scale_global = 2  ; manter\nforeign = yes\n");
    }

    #[test]
    fn dlss_quality_1080p_is_1280x720() {
        assert_eq!(upscaler_render_size("1920x1080", "dlss", "quality"), Some((1280, 720)));
        assert_eq!(upscaler_render_size("2560x1440", "dlss", "quality"), Some((1712, 960)));
        assert_eq!(upscaler_render_size("2560x1440", "dlss", "balanced"), Some((1488, 832)));
    }
}

