use super::{LauncherApp, components::gta_description_header, help, theme::*};
use crate::core::{capabilities::{self, ChoiceRoute, PlanRow, PlanStatus, Support}, model::{LaunchMode, NativeFg, NextMods, NextSave, NATIVE_FG_ID, Values}, settings_schema::{choice_label, find_setting}};
use crate::core::next;
use crate::input::NavAction;
use eframe::egui::{self, Color32, Context, Ui};

pub enum ProfileDialog {
    Preview,
    Play,
    Restore70,
    Import(Values),
}

#[derive(Default)]
pub struct PortableProfile {
    pub values: Values,
    pub dialog: Option<ProfileDialog>,
    pub session_start: Option<(String, Values)>,
}

impl LauncherApp {
    pub fn show_profile(&mut self) { self.portable.dialog = Some(ProfileDialog::Preview); }

    pub fn save_profile_from_settings(&mut self) {
        if self.capture.is_some() { return; }
        let version = self.active_version();
        let result = (|| {
            let caps = self.snap.capabilities.build(&version.entry.commit)
                .ok_or("A build ainda não tem matriz de capacidades.")?;
            let ini = self.settings_for(version)?;
            let mut profile = self.portable.values.clone();
            for &key in capabilities::PROFILE_FIELDS {
                let Some(field) = caps.fields.get(key) else { continue; };
                if matches!(key, "frame_generator" | "frame_generation") {
                    continue;
                }
                if key == "upscaler" && self.ini_draft_value(key) == "xess" && self.upscaler_support("xess") == Support::Ready {
                    profile.insert(key.into(), "xess".into());
                } else if let Some(value) = self.ini_drafts.get(key).filter(|value| field.accepts(value)) {
                    profile.insert(key.into(), value.clone());
                } else if key == "upscaler" && profile.get(key).is_some_and(|value| value == "xess") {
                    continue;
                } else if profile.get(key).is_none_or(|value| self.profile_choice_support(key, value) == Support::Ready) {
                    let value = ini.build_value(key, &field.key, &field.values).unwrap_or_else(|| "default".into());
                    profile.insert(key.into(), value);
                }
            }
            if !self.fg_uses_build_ini() {
                profile.extend(self.requested_fg());
            }
            self.paths.save_joao_profile(&profile)?;
            Ok(profile)
        })();
        match result {
            Ok(profile) => { self.portable.values = profile; self.set_notice(Ok("Perfil do João guardado.".into())); }
            Err(error) => self.set_notice(Err(error)),
        }
    }

    pub fn xefg_recipe_verified(&self) -> bool {
        let entry = &self.active_version().entry;
        self.snap.local_xefg.contains(&entry.id)
            || self.snap.capabilities.build(&entry.commit)
                .is_some_and(|build| build.backends.contains_key("xefg-sdk-3.0.2"))
    }

    pub fn xefg_sdk_present(&self) -> bool {
        self.snap.xefg_sdk_valid
    }

    fn requested_upscaler(&self) -> &str {
        if self.active_version().entry.is_sant_vi_next() {
            return self.ini_draft_value("upscaler");
        }
        self.portable.values.get("upscaler").map(String::as_str)
            .unwrap_or_else(|| self.ini_saved_value("upscaler"))
    }

    pub(super) fn intel_xess_enabled(&self) -> bool {
        !self.active_version().entry.is_sant_vi_next() && self.requested_upscaler() == "xess" && self.upscaler_support("xess") == Support::Ready
    }

    pub fn intel_xefg_factor(&self) -> Option<u8> {
        if self.active_version().entry.is_sant_vi_next() { return None; }
        let factor = match self.frame_generator_choice() {
            "xefg2" => 2,
            "xefg3" => 3,
            "xefg4" => 4,
            _ => return None,
        };
        (self.generator_support(self.frame_generator_choice()) == Support::Ready).then_some(factor)
    }

    pub fn set_profile_generator(&mut self, generator: &str, factor: Option<u8>) {
        let mut changes = Values::from([("frame_generator".into(), generator.into())]);
        if let Some(factor) = factor {
            changes.insert("frame_generation".into(), format!("{factor}x"));
        }
        self.store_fg_preference(changes);
    }

    pub fn select_frame_multiplier(&mut self, value: &str) {
        if self.is_busy() { return; }
        if let Some(reason) = self.multiplier_support(value).reason() {
            self.set_notice(Err(reason.into()));
            return;
        }
        self.store_fg_preference(Values::from([("frame_generation".into(), value.into())]));
    }

    fn store_fg_preference(&mut self, changes: Values) {
        if self.capture.is_some() { return; }
        if self.active_version().entry.is_sant_vi_next() {
            for (key, value) in changes { self.set_ini_draft(&key, value); }
            return;
        }
        if !self.fg_uses_build_ini() {
            let mut profile = self.portable.values.clone();
            profile.extend(changes);
            self.store_portable_profile(profile);
            return;
        }
        let result = (|| {
            let version = self.active_version();
            let id = version.entry.id.clone();
            let sha = &self.settings_for(version)?.sha256;
            self.paths.save_changes(version, Some((&changes, sha)), None, None, &self.snap.catalog_sha)?;
            self.reload_all(Some(&id), false)?;
            Ok("Geração de quadros guardada nesta versão.".into())
        })();
        self.set_notice(result);
    }

    pub(super) fn requested_fg(&self) -> Values {
        let choice = self.frame_generator_choice();
        Values::from([
            ("frame_generator".into(), if choice.starts_with("xefg") { "xefg" } else { choice }.into()),
            ("frame_generation".into(), self.frame_multiplier().into()),
        ])
    }

    pub(super) fn fg_launch_issue(&self, plan: &capabilities::LaunchPlan) -> Option<String> {
        let entry = &self.active_version().entry;
        if entry.is_sant_vi_next() {
            let values = plan.rows.iter().map(|row| (row.key.clone(), row.requested.clone())).collect();
            return next::validate(self.snap.capabilities.build(&entry.commit), &entry.exe, &values).err();
        }
        if self.intel_xess_enabled() && self.launch_fg_mode(LaunchMode::Play) == Some(NativeFg::Anr) {
            return Some("Para usar XeSS-SR, escolha Intel XeSS-FG, DLSS-G ou desative a geração.".into());
        }
        if self.intel_xefg_factor().is_some() && plan.rows.iter().any(|row|
            row.key == "upscaler" && row.value.as_deref() == Some("off"))
        {
            return Some("Intel XeSS-FG precisa de um upscaler ativo. Escolha XeSS, DLSS ou FSR.".into());
        }
        let off = matches!(self.frame_multiplier(), "off" | "default");
        plan.rows.iter()
            .find(|row| row.status != PlanStatus::Applied &&
                (row.key == "frame_generation" || (row.key == "frame_generator" && !off)))
            .map(|row| format!("Geração de quadros · {} · {}", label(&row.key, &row.requested), row.detail))
    }

    fn store_portable_profile(&mut self, profile: Values) {
        if self.capture.is_some() { return; }
        match self.paths.save_joao_profile(&profile) {
            Ok(()) => {
                self.portable.values = profile;
                self.set_notice(Ok("Preferência guardada no perfil geral.".into()));
            }
            Err(error) => self.set_notice(Err(error)),
        }
    }

    pub fn launch_fg_mode(&self, mode: LaunchMode) -> Option<NativeFg> {
        let version = self.active_version();
        if version.entry.is_sant_vi_next() { return None; }
        let current = self.current_runtime_draft().fg_nativo;
        if mode == LaunchMode::Backup || self.capture.is_some() {
            return current;
        }
        let choice = self.frame_generator_choice();
        if choice == "anr" && self.frame_multiplier() == "2x"
            && self.generator_support("anr") == Support::Ready {
            return Some(NativeFg::Anr);
        }
        if version.entry.id == NATIVE_FG_ID {
            // This script requires a native mode even when the INI chooses FSR or MVFG.
            return Some(NativeFg::Uniforme);
        }
        None
    }

    pub fn xefg_download_ui(&mut self, ui: &mut Ui) {
        if self.active_version().entry.is_sant_vi_next() { return; }
        if !self.xefg_recipe_verified() || (self.xefg_sdk_present() && self.snap.xess_sdk_valid) { return; }
        let available = self.capture.is_none() && !self.management.checking_release()
            && self.save_block_reason().is_none() && !self.system.queue_paused;
        let sdk = ui.add_enabled(available, egui::Button::new("Baixar SDK oficial Intel XeSS · 73 MB"));
        if sdk.clicked() {
            let id = self.active_version().entry.id.clone();
            self.management.prepare_xefg_sdk(&self.paths.launcher_root, &id);
        }
        help::tooltip(sdk, "Intel XeFG");
        if let Some(notice) = self.management.notice() { ui.label(notice); }
    }

    fn profile_choice_support(&self, key: &str, value: &str) -> Support {
        match key {
            "upscaler" => self.upscaler_support(value),
            "frame_generator" if value == "xefg" => self.generator_support(self.frame_generator_choice()),
            "frame_generator" => self.generator_support(value),
            "frame_generation" if self.frame_generator_choice().starts_with("xefg")
                && !matches!(value, "off" | "default") =>
                self.generator_support(self.frame_generator_choice()),
            "frame_generation" => self.multiplier_support(value),
            _ => self.selected_field_support(key, value),
        }
    }

    pub fn profile_plan(&self) -> Result<capabilities::LaunchPlan, String> {
        let version = self.active_version();
        let caps = self.snap.capabilities.build(&version.entry.commit);
        let fork = version.entry.forks.as_ref();
        // A instância de fork monta seu próprio ambiente no script.
        let empty_boot = Values::new();
        let boot = if fork.is_some() { &empty_boot } else { &version.effective_env };
        let ini = self.settings_for(version)?;
        if version.entry.is_sant_vi_next() {
            // O catálogo descreve a base. O script lê os valores do INI privado no boot.
            let mut requested = capabilities::values(caps, ini);
            requested.extend(self.ini_drafts.clone());
            for &(key, _) in next::CONTROLS {
                requested.insert(key.into(), self.ini_draft_value(key).into());
            }
            return Ok(capabilities::plan(caps, &requested, ini, &empty_boot, false, |_| None,
                |key, value| ChoiceRoute::Ini(match key {
                    "frame_generation" => self.multiplier_support(value),
                    "frame_generator" if self.frame_multiplier() == "off" => self.selected_field_support(key, value),
                    _ => self.next_support(key, value),
                })));
        }
        let mut requested = self.portable.values.clone();
        requested.entry("upscaler".into()).or_insert_with(|| self.requested_upscaler().into());
        requested.extend(self.requested_fg());
        let local_recipe = crate::core::launcher::has_separate_anr_recipe(&version.entry.id)
            && self.launch_fg_mode(LaunchMode::Play) == Some(NativeFg::Anr);
        let xefg_detail = self.intel_xefg_factor().map(|factor|
            format!("XeFG {factor}× pelo SDK Intel. Geração de quadros do título desativada no boot."));
        Ok(capabilities::plan(
            caps, &requested, ini, boot,
            self.paths.settings_path(version)? == self.paths.ini_path,
            |value| fork.and_then(|fork| fork.boot_resolution(value)).map(str::to_owned),
            |key, value| match self.profile_choice_support(key, value) {
                Support::Ready => match (key, value) {
                    ("upscaler", "xess") => ChoiceRoute::Backend {
                        ini_value: None, detail: "Intel XeSS-SR aplicado na abertura desta versão.",
                    },
                    ("frame_generator", "anr") | ("frame_generation", "2x") if local_recipe =>
                        ChoiceRoute::Backend {
                            ini_value: None,
                            detail: if self.is_vodka() {
                                "ANR 2× no executável local. Se a Apex falhar, serão apresentados os quadros originais."
                            } else {
                                "ANR 2× no executável local. O runtime pode recorrer ao NGX."
                            },
                        },
                    ("frame_generator", "anr") => ChoiceRoute::Backend {
                        ini_value: Some("dlss"),
                        detail: if fork.is_some() {
                            "ANR solicitado à variante local desta build. O runtime pode recorrer ao DLSS-G."
                        } else {
                            "ANR solicitado à build FG nativo. O runtime pode recorrer ao DLSS-G."
                        },
                    },
                    ("frame_generator", "uniforme") => ChoiceRoute::Backend {
                        ini_value: Some("dlss"), detail: "DLSS-G com cadência uniforme.",
                    },
                    ("frame_generator", "dlss") if version.entry.id == NATIVE_FG_ID =>
                        ChoiceRoute::Backend { ini_value: Some("dlss"), detail: "DLSS-G pela rota NGX com cadência uniforme." },
                    ("frame_generator", "streamline") => ChoiceRoute::Backend {
                        ini_value: Some("dlss"), detail: "DLSS-G com Streamline configurado nesta build.",
                    },
                    ("frame_generator", "xefg") | ("frame_generation", _) if xefg_detail.is_some() =>
                        ChoiceRoute::Backend { ini_value: None, detail: xefg_detail.as_deref().unwrap() },
                    _ => ChoiceRoute::Ini(Support::Ready),
                },
                other => ChoiceRoute::Ini(other),
            },
        ))
    }

    pub(super) fn apply_for_play(&mut self) -> Result<(), String> {
        let plan = self.profile_plan()?;
        if let Some(reason) = self.fg_launch_issue(&plan) {
            return Err(reason);
        }
        // Na Next as alterações só são gravadas pelo comando Salvar.
        if self.active_version().entry.is_sant_vi_next() {
            if !self.ini_drafts.is_empty() { return Err("Salve o INI da Next antes de jogar.".into()); }
            return Ok(());
        }
        if !plan.edits.is_empty() {
            let version = self.active_version();
            let id = version.entry.id.clone();
            let sha = &self.settings_for(version)?.sha256;
            self.paths.save_changes(version, Some((&plan.edits, sha)), None, None, &self.snap.catalog_sha)?;
            self.reload_all(Some(&id), false)?;
        }
        Ok(())
    }

    pub fn record_session_profile(&mut self) {
        let version = self.active_version();
        if version.entry.is_sant_vi_next() {
            self.portable.session_start = None;
            return;
        }
        self.portable.session_start = self.settings_for(version).ok().map(|ini| (
            version.entry.id.clone(),
            capabilities::values(self.snap.capabilities.build(&version.entry.commit), ini),
        ));
    }

    pub fn check_session_profile(&mut self) {
        let Some((id, at_start)) = self.portable.session_start.take() else { return; };
        let Some(version) = self.snap.versions.iter().find(|version| version.entry.id == id) else { return; };
        let Ok(ini) = self.settings_for(version) else { return; };
        let caps = self.snap.capabilities.build(&version.entry.commit);
        let fg_per_version = version.entry.forks.as_ref().is_some_and(|fork| fork.fg_per_version);
        let mut after = capabilities::values(caps, ini);
        for key in at_start.keys() { after.entry(key.clone()).or_insert_with(|| "default".into()); }
        after.retain(|key, value| {
            if fg_per_version && matches!(key.as_str(), "frame_generator" | "frame_generation") {
                return false;
            }
            let special_generator = self.portable.values.get("frame_generator").map(String::as_str);
            !(key == "frame_generator" && matches!(special_generator, Some("anr" | "xefg" | "uniforme" | "streamline")))
                && !(key == "frame_generation" && special_generator == Some("xefg"))
                && at_start.get(key).map(String::as_str).unwrap_or("default") != value.as_str()
                && self.portable.values.get(key) != Some(value)
                && caps.and_then(|build| build.fields.get(key))
                    .is_some_and(|field| !version.effective_env.contains_key(field.env.as_deref().unwrap_or("")))
        });
        if !after.is_empty() { self.portable.dialog = Some(ProfileDialog::Import(after)); }
    }
}

fn label(key: &str, value: &str) -> String {
    format!("{} · {}", field_name(key), field_value(key, value))
}

fn field_name(key: &str) -> &str {
    match key {
        "frame_generation" => "Multiplicador",
        _ => find_setting(key).map_or(key, |setting| setting.label),
    }
}

fn field_value(key: &str, value: &str) -> String {
    if key == "frame_generation" && let Some(factor) = value.strip_suffix('x') {
        return format!("{factor}×");
    }
    if key == "frame_generator" {
        let backend = match value {
            "xefg" => "Intel XeSS-FG",
            "xess" => "Intel XeFG nativo",
            "anr" => "ANR da Apex",
            "uniforme" => NativeFg::Uniforme.label(),
            "streamline" => "DLSS-G via Streamline",
            _ => "",
        };
        if !backend.is_empty() { return backend.into(); }
    }
    find_setting(key).map_or_else(|| value.to_owned(), |setting| choice_label(setting, value))
}

pub fn show_capabilities(ui: &mut Ui, capabilities: Option<&capabilities::BuildCapabilities>, local_xefg: bool, local_xess: bool) {
    let Some(build) = capabilities else {
        ui.label("Compatibilidade desconhecida · fonte desta build ainda sem verificação.");
        return;
    };
    if let Some(upscaler) = build.fields.get("upscaler") {
        let choices = upscaler.values.iter().map(|value| match value.as_str() {
            "off" => "do título", "dlss" => "DLSS", "fsr" => "FSR", "dittosr" => "DittoSR",
            "xess" => "XeSS", other => other,
        }).collect::<Vec<_>>();
        ui.label(format!("Upscalers · {}", choices.join(", ")));
        if local_xess { ui.label("Intel XeSS-SR · variante local"); }
        else if !upscaler.accepts("xess") { ui.label("XeSS-SR indisponível nesta build."); }
    }
    if let Some(generator) = build.fields.get("frame_generator") {
        ui.label(format!("Geradores · {}", generator.values.join(", ")));
    }
    if let Some(modes) = build.fields.get("frame_generation") {
        ui.label(format!("Modos de FG · {}", modes.values.join(", ")));
    }
    if let Some(limit) = build.fg_limits.get("xess") {
        ui.label(format!("Intel XeFG nativo · até {limit}× conforme o SDK e o adaptador"));
    } else if local_xefg || build.backends.contains_key("xefg-sdk-3.0.2") {
        ui.label("Intel XeFG · 2× neste adaptador · SDK Intel XeSS 3.0.2");
    } else if build.backends.contains_key("xefg") {
        ui.label("Intel XeFG · SDK ainda sem verificação para esta revisão.");
    }
    for (key, label) in [
        ("streamline", "NVIDIA Streamline"), ("uniform", "Cadência uniforme"),
        ("anr", "ANR"), ("optiscaler", "OptiScaler externo"),
    ] {
        if let Some(boot) = build.backends.get(key) { ui.label(format!("{label} · {}", boot.join(", "))); }
    }
}

pub fn render(app: &mut LauncherApp, ctx: &Context, actions: &[NavAction]) {
    let Some(dialog) = app.portable.dialog.take() else { return; };
    if actions.contains(&NavAction::Back) { return; }
    if matches!(dialog, ProfileDialog::Play | ProfileDialog::Preview) {
        if render_plan(app, ctx, actions, matches!(dialog, ProfileDialog::Play)) {
            app.portable.dialog = Some(dialog);
        }
        return;
    }
    let mut keep = true;
    egui::Modal::new(egui::Id::new("perfil_do_joao")).show(ctx, |ui| {
        ui.set_width(585.);
        match &dialog {
            ProfileDialog::Restore70 => {
                gta_description_header(ui, "Restaurar save 70% limpo?", None);
                ui.label("O progresso e a galeria de teste serão arquivados e substituídos pelo modelo de 70%. Seu save pessoal permanece intacto.");
                let reason = app.launch_block_reason(LaunchMode::Restore70);
                if let Some(message) = &reason { ui.colored_label(STATE_WARN, message); }
                ui.horizontal(|ui| {
                    if ui.button("Cancelar").clicked() { keep = false; }
                    let restore = ui.add_enabled(reason.is_none(), egui::Button::new("Confirmar restauração"));
                    if keep && reason.is_none() && (restore.clicked() || actions.contains(&NavAction::Confirm)) {
                        keep = false;
                        app.start_job(LaunchMode::Restore70);
                    }
                });
            }
            ProfileDialog::Import(changes) => {
                help::focus(ctx, "Importar ajustes da partida");
                gta_description_header(ui, "Levar esta mudança para as outras versões?", None);
                egui::ScrollArea::vertical().max_height(290.).show(ui, |ui| {
                    for (key, value) in changes { ui.label(label(key, value)); }
                });
                let accept = ui.button("Levar para o perfil do João");
                help::tooltip(accept.clone(), "Importar ajustes da partida");
                if accept.clicked() || actions.contains(&NavAction::Confirm) {
                    let mut updated = app.portable.values.clone();
                    updated.extend(changes.clone());
                    match app.paths.save_joao_profile(&updated) {
                        Ok(()) => { app.portable.values = updated; keep = false; }
                        Err(error) => app.set_notice(Err(error)),
                    }
                }
                if ui.button("Manter só nesta versão").clicked() { keep = false; }
            }
            _ => unreachable!(),
        }
        if let Some((true, notice)) = &app.notice { ui.colored_label(STATE_ERR, notice); }
    });
    if keep {
        app.portable.dialog = Some(dialog);
    }
}

const SUMMARY_FIELDS: [&str; 6] = [
    "resolution", "upscaler", "upscaler_mode", "frame_generator", "frame_generation", "reflex",
];

fn plan_button(ui: &mut Ui, text: &str, enabled: bool, primary: bool) -> egui::Response {
    ui.scope(|ui| {
        let widgets = &mut ui.visuals_mut().widgets;
        if primary && enabled {
            widgets.inactive.weak_bg_fill = TEXT_PRIMARY;
            widgets.hovered.weak_bg_fill = Color32::WHITE;
            widgets.active.weak_bg_fill = TEXT_SECONDARY;
        } else {
            widgets.inactive.weak_bg_fill = PREVIEW_BOX_BG;
            widgets.hovered.weak_bg_fill = PLUM_BOT_MID;
        }
        let color = if primary && enabled { TEXT_DARK } else { TEXT_PRIMARY };
        ui.add_enabled(enabled, egui::Button::new(
            egui::RichText::new(text).font(font_cond_semi(17.0)).color(color),
        ).min_size(egui::vec2(96.0, 38.0)))
    }).inner
}

fn profile_summary(ui: &mut Ui, rows: &[PlanRow]) {
    let available = ui.available_width();
    let cols = if available >= 500.0 { 3 } else if available >= 305.0 { 2 } else { 1 };
    let mut fields = SUMMARY_FIELDS.to_vec();
    fields.extend(["frame_warp", "ray_reconstruction"].into_iter()
        .filter(|key| rows.iter().any(|row| row.key == *key)));
    for group in fields.chunks(cols) {
        ui.columns(cols, |columns| {
            for (column, &key) in columns.iter_mut().zip(group) {
                let row = rows.iter().find(|row| row.key == key);
                let value = row.and_then(|row| row.value.as_deref()).map(|value| field_value(key, value));
                egui::Frame::new().fill(PREVIEW_BOX_BG).inner_margin(12).show(column, |ui| {
                    ui.set_min_width(ui.available_width());
                    ui.set_min_height(47.0);
                    ui.label(egui::RichText::new(field_name(key)).font(font_body(14.5)).color(TEXT_SECONDARY));
                    ui.label(egui::RichText::new(value.as_deref().unwrap_or("—"))
                        .font(font_body_semi(20.0)).color(if key == "frame_generation" { VICE_PINK } else { TEXT_PRIMARY }));
                });
            }
        });
    }
}

fn plan_body(ui: &mut Ui, rows: &[PlanRow], details: bool) {
    if rows.is_empty() {
        ui.label("Guarde os ajustes de uma build em Configurações para preencher o perfil.");
        return;
    }

    let mut exceptions = rows.iter().filter(|row| row.status != PlanStatus::Applied).peekable();
    if exceptions.peek().is_some() {
        egui::Frame::new().fill(PREVIEW_BOX_BG).inner_margin(12).show(ui, |ui| {
            ui.set_min_width(ui.available_width());
            ui.label(egui::RichText::new("AJUSTES QUE EXIGEM ATENÇÃO").font(font_cond_bold(17.0)).color(STATE_WARN));
            for row in exceptions {
                let status = match row.status {
                    PlanStatus::Unavailable => "Indisponível",
                    PlanStatus::Unknown => "Compatibilidade desconhecida",
                    PlanStatus::Overridden => "Substituído pela versão",
                    PlanStatus::Applied => unreachable!(),
                };
                ui.label(egui::RichText::new(format!("{status} · {}", label(&row.key, &row.requested)))
                    .color(STATE_WARN).font(font_body_semi(16.0)));
                if let Some(value) = &row.value {
                    ui.label(format!("Valor da build · {}", field_value(&row.key, value)));
                }
                ui.label(egui::RichText::new(row.detail.replace(" → ", " · ")).color(TEXT_SECONDARY));
            }
        });
    }

    profile_summary(ui, rows);
    let generator_note = rows.iter().find(|row| row.status == PlanStatus::Applied
        && row.key == "frame_generator" && !row.detail.starts_with("INI")
        && !row.detail.starts_with("Variável de boot"))
        .map(|row| row.detail.as_str());
    if let Some(note) = generator_note {
        ui.label(egui::RichText::new(note).color(TEXT_SECONDARY));
    }

    if details {
        ui.add_space(5.0);
        ui.label(egui::RichText::new("DEMAIS AJUSTES E INI").font(font_cond_bold(18.0)));
        for row in rows.iter().filter(|row| row.status == PlanStatus::Applied) {
            let technical = Some(row.detail.as_str()) != generator_note;
            if !technical && SUMMARY_FIELDS.contains(&row.key.as_str()) {
                continue;
            }
            ui.separator();
            ui.label(egui::RichText::new(label(&row.key, &row.requested)).font(font_body_semi(16.0)));
            if technical {
                ui.label(egui::RichText::new(row.detail.replace(" → ", " · ")).color(TEXT_SECONDARY));
            }
        }
    }
}

fn next_controls(app: &mut LauncherApp, ui: &mut Ui) {
    ui.label("A Next guarda as opções de imagem no INI e o console e o pool no Sant Launcher. Salve antes de jogar.");
    ui.add_enabled_ui(app.capture.is_none() && !app.is_busy(), |ui| {
        if app.frame_generator_choice() == "xess" && app.frame_multiplier() != "off" {
            ui.colored_label(TEXT_SECONDARY, "XeFG 2× usa XeLL no lugar do Reflex nesta RTX.");
        } else if app.frame_multiplier() != "off" && app.ini_draft_value("reflex") == "off" {
            ui.colored_label(TEXT_SECONDARY, "O DLSS-G ativa o Reflex durante a geração de quadros.");
        }
        for &(key, _) in next::CONTROLS {
            let Some(def) = find_setting(key) else { continue; };
            ui.label(def.label);
            ui.horizontal_wrapped(|ui| {
                for choice in def.choices {
                    let value = choice.value;
                    if matches!(key, "frame_generator" | "upscaler") && !matches!(value, "dlss" | "xess" | "off")
                        || key == "frame_generation" && matches!(value, "5x" | "6x") { continue; }
                    let support = if key == "frame_generation" {
                        app.multiplier_support(value)
                    } else {
                        app.next_support(key, value)
                    };
                    let picked = app.ini_draft_value(key) == value;
                    if plan_button(ui, &field_value(key, value), support == Support::Ready, picked)
                        .on_disabled_hover_text(support.reason().unwrap_or_default()).clicked() {
                        app.set_ini_draft(key, value.into());
                    }
                }
            });
            if key == "frame_warp" || key == "ray_reconstruction" {
                ui.colored_label(TEXT_SECONDARY, app.next_support(key, "on").reason().unwrap_or(def.about));
            }
        }
        ui.horizontal_wrapped(|ui| {
            if plan_button(ui, "Usar ajustes compatíveis do perfil geral", !app.portable.values.is_empty(), false).clicked() {
                let mut profile = app.portable.values.clone();
                if profile.get("frame_generator").is_some_and(|value| value == "xefg") {
                    profile.insert("frame_generator".into(), "xess".into());
                }
                for &key in capabilities::PROFILE_FIELDS {
                    let Some(value) = profile.get(key).filter(|v| *v != "default") else { continue; };
                    let support = if key == "frame_generation" {
                        if profile.get("frame_generator").is_some_and(|g| g != app.frame_generator_choice()) { continue; }
                        app.multiplier_support(value)
                    } else { app.next_support(key, value) };
                    if support == Support::Ready { app.set_ini_draft(key, value.clone()); }
                }
            }
            if plan_button(ui, "Salvar na Next", app.has_unsaved_changes() && app.save_block_reason().is_none(), true).clicked() {
                app.commit_unsaved(!app.ini_drafts.is_empty(), app.has_runtime_changes());
            }
        });
    });
}

fn preview_controls(app: &mut LauncherApp, ui: &mut Ui) {
    ui.separator();
    if app.active_version().entry.is_sant_vi_next() {
        next_controls(app, ui);
        return;
    }
    ui.label(egui::RichText::new("PREFERÊNCIAS DO PERFIL").font(font_cond_bold(18.0)));
    ui.add_enabled_ui(app.capture.is_none() && !app.is_busy(), |ui| {
        ui.label(if app.fg_uses_build_ini() { "Gerador desta versão" } else { "Gerador preferido" });
        ui.horizontal_wrapped(|ui| {
            let choices: Vec<_> = super::screens::settings::profile_generators(app).collect();
            for (choice, name, _) in choices {
                let picked = app.frame_generator_choice() == choice;
                let reason = app.generator_support(choice).reason();
                let name = super::screens::settings::generator_name(app, choice, name);
                if plan_button(ui, name, reason.is_none(), picked)
                    .on_disabled_hover_text(reason.unwrap_or_default()).clicked()
                {
                    app.select_frame_generator(choice);
                }
            }
        });
        ui.label("Upscaler preferido");
        ui.horizontal_wrapped(|ui| {
            for (value, name) in [("default", "Automático"), ("dlss", "DLSS"), ("xess", "XeSS-SR")] {
                let picked = app.portable.values.get("upscaler").is_some_and(|stored| stored == value);
                if plan_button(ui, name, true, picked)
                    .on_hover_text(app.upscaler_support(value).reason().unwrap_or("Disponível na versão selecionada")).clicked()
                {
                    let mut profile = app.portable.values.clone();
                    profile.insert("upscaler".into(), value.into());
                    app.store_portable_profile(profile);
                }
            }
        });
    });
    app.xefg_download_ui(ui);
    let save = plan_button(ui, "Guardar ajustes atuais no perfil do João", app.capture.is_none(), false);
    if save.clicked() { app.save_profile_from_settings(); }
    help::tooltip(save, "Perfil do João");
}

fn render_plan(app: &mut LauncherApp, ctx: &Context, actions: &[NavAction], play: bool) -> bool {
    help::focus(ctx, "Prévia da próxima partida");
    let plan = app.profile_plan();
    let issue = plan.as_ref().ok().and_then(|plan| app.fg_launch_issue(plan));
    let block = app.launch_block_reason(LaunchMode::Play);
    let ready = play && app.capture.is_none() && plan.is_ok() && issue.is_none() && block.is_none();
    let confirm = ready && actions.contains(&NavAction::Confirm);
    let mut clicked_confirm = false;
    let mut close = false;
    let details_id = egui::Id::new(("perfil_do_joao_detalhes", play));
    let mut details = ctx.data_mut(|data| data.get_temp::<bool>(details_id).unwrap_or(false));

    let focused = ctx.wants_keyboard_input();
    let keyboard_shortcut = focused && ctx.input(|i| i.key_pressed(egui::Key::R));
    details ^= actions.contains(&NavAction::SquareAction) || keyboard_shortcut;

    let screen = ctx.screen_rect();
    let next = app.active_version().entry.is_sant_vi_next();
    let max_height = if play && !details { if next { 490.0 } else { 352.0 } } else { 552.0 };
    let size = egui::vec2((screen.width() - 56.0).min(720.0), (screen.height() - 68.0).min(max_height));
    let details_hint = match app.prompt_style() {
        crate::input::PromptStyle::Keyboard => "R",
        crate::input::PromptStyle::PlayStation => "□",
        crate::input::PromptStyle::Xbox => "X",
    };
    let toggle = if details { "Ocultar detalhes" } else { "Ver ajustes e INI" };
    let footer = egui::Id::new(("perfil_do_joao_rodape", play));
    let frame = egui::Frame::popup(&ctx.style())
        .fill(egui::Color32::from_rgb(43, 26, 53))
        .stroke(egui::Stroke::new(1.0_f32, DIVIDER_STRONG))
        .corner_radius(4).inner_margin(20);

    let id = egui::Id::new(("perfil_do_joao_resumo", play));
    egui::Modal::new(id).area(egui::Modal::default_area(id).default_size(size)).frame(frame).show(ctx, |ui| {
        ui.set_width(size.x);
        ui.set_height(size.y);
        ui.style_mut().text_styles.insert(egui::TextStyle::Body, font_body(16.0));
        ui.spacing_mut().scroll = egui::style::ScrollStyle {
            bar_width: 9.0,
            bar_inner_margin: 12.0,
            foreground_color: true,
            ..egui::style::ScrollStyle::solid()
        };

        let rect = ui.available_rect_before_wrap();
        let mut footer_ui = ui.new_child(
            egui::UiBuilder::new().id_salt(footer).max_rect(rect)
                .layout(egui::Layout::bottom_up(egui::Align::Min)),
        );
        footer_ui.spacing_mut().interact_size.y = 38.0;
        if play && !next && app.private_save {
            footer_ui.label(if app.private_save_70 { "Partida isolada · cópia do save de 70%" }
                else { "Partida isolada · cópia do meu save" });
        }
        footer_ui.horizontal_wrapped(|ui| {
            if plan_button(ui, "Voltar", true, !ready).clicked() { close = true; }
            if plan_button(ui, &format!("{toggle}  ·  {details_hint}"), plan.is_ok(), false).clicked() {
                details = !details;
            }
            if play && plan_button(ui, "Confirmar e jogar", ready, true).clicked() {
                clicked_confirm = true;
            }
        });
        if let Some((error, notice)) = &app.notice
            && Some(notice) != block.as_ref() && Some(notice) != issue.as_ref() && Some(notice) != plan.as_ref().err()
            && (*error || !play)
        {
            footer_ui.label(egui::RichText::new(notice).color(if *error { STATE_ERR } else { STATE_OK }));
        }
        if let Some(reason) = block.as_ref().or(issue.as_ref()).or(plan.as_ref().err()) {
            footer_ui.label(egui::RichText::new(format!("Partida bloqueada · {reason}"))
                .font(font_body_semi(16.0)).color(STATE_WARN));
        }
        footer_ui.separator();
        let body_rect = egui::Rect::from_min_max(rect.min, egui::pos2(rect.right(), footer_ui.min_rect().top() - 8.0));
        let mut body_ui = ui.new_child(egui::UiBuilder::new().max_rect(body_rect));
        let ui = &mut body_ui;

        ui.label(egui::RichText::new(if next { "PERFIL DA SANT-VI NEXT" } else { "PERFIL DO JOÃO NA PRÓXIMA PARTIDA" }).font(font_cond_bold(29.0)));
        if play && next {
            super::components::save_badge(ui, app.next_save);
            super::components::mods_status(ui, app.next_mods);
            if app.next_save == NextSave::Personal && app.next_mods == NextMods::Kerosene {
                ui.label(egui::RichText::new("Trainer ativo no seu save pessoal. Evite salvar alterações feitas com o trainer.")
                    .font(font_body(14.0)).color(STATE_WARN));
            }
        }
        ui.horizontal_wrapped(|ui| {
            ui.label(egui::RichText::new(&app.active_version().entry.nome).font(font_body_semi(17.0)).color(VICE_PINK));
            if let Ok(plan) = &plan && !plan.rows.is_empty() {
                let applied = plan.rows.iter().filter(|row| row.status == PlanStatus::Applied).count();
                ui.label(egui::RichText::new(format!("·  {applied} de {} ajustes aplicáveis", plan.rows.len())).color(TEXT_SECONDARY));
            }
        });
        ui.separator();

        let body_height = ui.available_height().max(1.0);
        let scroll = egui::ScrollArea::vertical().id_salt("ajustes")
            .auto_shrink([false, false]).max_height(body_height).show(ui, |ui| {
                if let Ok(plan) = &plan {
                    plan_body(ui, &plan.rows, details);
                }
                if !play {
                    preview_controls(app, ui);
                }
            });
        let delta = actions.iter().map(|action| match action {
            NavAction::Down => 36.0,
            NavAction::Up => -36.0,
            NavAction::NextGroup => body_height * 0.9,
            NavAction::PrevGroup => -body_height * 0.9,
            NavAction::Scroll(delta) => *delta,
            _ => 0.0,
        }).sum::<f32>();
        let focused_page_scroll = if focused {
            ctx.input(|input| {
                let down = f32::from(input.key_pressed(egui::Key::PageDown));
                let up = f32::from(input.key_pressed(egui::Key::PageUp));
                (down - up) * body_height * 0.9
            })
        } else {
            0.0
        };
        let delta = delta + focused_page_scroll;
        if delta != 0.0 {
            let mut state = scroll.state;
            state.offset.y = (state.offset.y + delta).clamp(0.0, (scroll.content_size.y - scroll.inner_rect.height()).max(0.0));
            state.store(ctx, scroll.id);
            ctx.request_repaint();
        }
    });
    ctx.data_mut(|data| data.insert_temp(details_id, details));
    if !close && (clicked_confirm || confirm) {
        match app.apply_for_play() {
            Ok(()) => {
                app.run_job(LaunchMode::Play);
                close = true;
            }
            Err(error) => app.set_notice(Err(error)),
        }
    }
    !close
}
