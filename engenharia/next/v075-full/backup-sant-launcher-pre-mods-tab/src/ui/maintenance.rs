use super::*;
use crate::core::{
    model::SessionFolderReport,
    sessions::scan_sessions,
    tools::{self, Admin, Diagnosis, Environment},
};
use std::sync::mpsc::TryRecvError;

#[derive(Clone, Copy, PartialEq)]
enum Operation {
    Stop,
    Prepare,
    Admin,
}

#[derive(Default)]
pub(super) struct Maintenance {
    pub env: Environment,
    checked: Option<Instant>,
    scan: Option<Receiver<(SystemState, Environment)>>,
    history: Option<Receiver<Vec<SessionFolderReport>>>,
    refresh_history: bool,
    preflight: Option<(LaunchMode, Receiver<SystemState>)>,
    task: Option<(Operation, Instant, Receiver<Res<String>>)>,
    pub confirm: Option<Vec<(u32, String)>>,
    pub prepared: Option<Res<String>>,
    pub generation: u64,
}

fn worker<T: Send + 'static>(f: impl FnOnce() -> T + Send + 'static) -> Receiver<T> {
    let (tx, rx) = mpsc::channel();
    std::thread::spawn(move || {
        let _ = tx.send(f());
    });
    rx
}

impl Maintenance {
    pub fn busy(&self) -> bool {
        self.task.is_some() || self.preflight.is_some()
    }
    pub fn preparing(&self) -> Option<u64> {
        self.task
            .as_ref()
            .filter(|t| t.0 == Operation::Prepare)
            .map(|t| t.1.elapsed().as_secs())
    }
    pub fn invalidate(&mut self) {
        self.checked = None;
        self.refresh_history = true;
    }
    pub fn check_launch(&mut self, paths: WorkspacePaths, mode: LaunchMode) {
        self.preflight = Some((mode, worker(move || paths.system_state())));
    }
    fn run(&mut self, kind: Operation, task: impl FnOnce() -> Res<String> + Send + 'static) {
        self.task = Some((kind, Instant::now(), worker(task)));
    }
}

impl LauncherApp {
    pub(super) fn poll_tools(&mut self) {
        let tools = &mut self.tools;
        if let Some(rx) = &tools.scan {
            match rx.try_recv() {
                Ok((system, env)) => {
                    self.system = system;
                    tools.env = env;
                    tools.checked = Some(Instant::now());
                    tools.scan = None;
                }
                Err(TryRecvError::Disconnected) => tools.scan = None,
                _ => {}
            }
        }
        if tools.scan.is_none()
            && tools
                .checked
                .is_none_or(|at| at.elapsed() >= Duration::from_secs(2))
        {
            let paths = self.paths.clone();
            let preparing = tools.preparing().is_some();
            tools.scan = Some(worker(move || {
                (
                    paths.system_state(),
                    Environment::read(&paths.launcher_root, preparing),
                )
            }));
        }
        if let Some(rx) = &tools.history {
            match rx.try_recv() {
                Ok(sessions) => {
                    if self.snap.sessions.is_empty() {
                        self.sessions_row = first_gameplay_boot_row(&sessions);
                    }
                    self.snap.sessions = sessions;
                    tools.history = None;
                }
                Err(TryRecvError::Disconnected) => tools.history = None,
                _ => {}
            }
        }
        if tools.history.is_none() && std::mem::take(&mut tools.refresh_history) {
            let paths = self.paths.clone();
            tools.history = Some(worker(move || {
                scan_sessions(&paths.medicoes_dir, &paths.launcher_sessions_dir)
            }));
        }
        if let Some((kind, _, rx)) = &tools.task {
            let result = match rx.try_recv() {
                Ok(result) => result,
                Err(TryRecvError::Disconnected) => Err("Operação interrompida.".into()),
                Err(TryRecvError::Empty) => return,
            };
            if *kind == Operation::Stop && result.is_ok() {
                self.system.games.clear();
            }
            if *kind == Operation::Prepare {
                tools.generation += 1;
                tools.prepared = Some(result.clone());
            }
            tools.task = None;
            tools.checked = None;
            tools.scan = None;
            self.set_notice(result);
        }
        if let Some((mode, rx)) = &self.tools.preflight {
            let mode = *mode;
            match rx.try_recv() {
                Ok(state) => {
                    self.tools.preflight = None;
                    self.tools.scan = None;
                    self.tools.checked = None;
                    self.system = state;
                    self.dispatch_job(mode);
                }
                Err(TryRecvError::Disconnected) => {
                    self.tools.preflight = None;
                    self.set_notice(Err("Não foi possível conferir o estado do sistema.".into()));
                }
                _ => {}
            }
        }
    }

    pub fn can_stop(&self) -> bool {
        self.capture.is_none()
            && !self.system.games.is_empty()
            && !self.tools.busy()
            && self
                .job
                .as_ref()
                .is_none_or(|job| job.done.is_some() || job.mode == LaunchMode::Play)
    }
    pub fn request_stop(&mut self) {
        if self.can_stop() {
            self.tools.confirm = Some(self.system.games.clone());
        }
    }
    pub(super) fn stop_modal(&mut self, ctx: &Context, actions: &[NavAction]) {
        let Some(games) = self.tools.confirm.as_ref() else {
            return;
        };
        let mut cancel = actions.contains(&NavAction::Back);
        let mut confirm = actions.contains(&NavAction::Confirm);
        egui::Modal::new(egui::Id::new("stop_game")).show(ctx, |ui| {
            ui.set_max_width(460.);
            gta_description_header(ui, "Encerrar jogo", None);
            ui.label("Progresso desde o último save será perdido. Encerrar agora?");
            ui.colored_label(
                TEXT_MUTED,
                games
                    .iter()
                    .map(|(pid, name)| format!("{name} · PID {pid}"))
                    .collect::<Vec<_>>()
                    .join("\n"),
            );
            ui.add_space(8.);
            ui.horizontal(|ui| {
                cancel |= ui.button("Cancelar").clicked();
                confirm |= ui.button("Encerrar jogo").clicked();
            });
        });
        if cancel || !self.can_stop() {
            self.tools.confirm = None;
        } else if confirm {
            let games = self.tools.confirm.take().unwrap();
            if games != self.system.games {
                self.set_notice(Err("O jogo aberto mudou. Confirme novamente.".into()));
                return;
            }
            self.notice = None;
            self.tools.run(Operation::Stop, move || tools::stop(games));
        }
    }
    pub fn environment_warning(&self) -> Option<&'static str> {
        tools::warning(
            self.system.rtss,
            self.frame_multiplier(),
            self.tools.env.saver,
        )
    }
    pub fn can_admin(&self, admin: Admin) -> bool {
        self.capture.is_none()
            && !self.is_busy()
            && !self.system.runtime_running
            && admin.available(self.tools.env.tdr)
    }
    pub fn admin(&mut self, admin: Admin) {
        if !self.can_admin(admin) {
            return;
        }
        self.notice = None;
        self.tools.run(Operation::Admin, move || admin.run());
    }
    pub fn diagnostics(&self, ui: &mut egui::Ui) {
        let env = &self.tools.env;
        let color = match env.diagnosis {
            Diagnosis::Clean => STATE_OK,
            Diagnosis::Unknown | Diagnosis::NoSession => TEXT_SECONDARY,
            _ => STATE_WARN,
        };
        gta_notice_strip(
            ui,
            color,
            "Diagnóstico da última sessão",
            env.diagnosis.message(),
        );
        ui.label(
            egui::RichText::new(format!(
                "Sant-VI Next · {}",
                if env.session.is_empty() {
                    "sem registro"
                } else {
                    &env.session
                }
            ))
            .font(font_body(13.))
            .color(TEXT_MUTED),
        );
        ui.add_space(8.);
        ui.label(
            egui::RichText::new("Tempo-limite da GPU no Windows")
                .font(font_cond_semi(15.))
                .color(TEXT_SECONDARY),
        );
        ui.label(format!("TdrDelay · {}", env.tdr.label()));
        ui.label(
            "Alterar o tempo de espera afeta todo o sistema. Reinicie o Windows para aplicar.",
        );
        ui.add_space(6.);
        ui.label("Shader Heap NVIDIA configura o perfil de SantVi.exe para 2048 MiB. Autorize no UAC e confira a janela da ferramenta.");
        if self.system.runtime_running {
            ui.colored_label(
                STATE_WARN,
                "Feche o jogo para usar as ferramentas de administrador.",
            );
        }
        if self.tools.task.is_some() {
            ui.colored_label(TEXT_SECONDARY, "Aguardando o Windows…");
        }
        if let Some((error, msg)) = &self.notice {
            ui.colored_label(if *error { STATE_ERR } else { STATE_INFO }, msg);
        }
        if let Some(message) = self.environment_warning() {
            gta_notice_strip(ui, STATE_WARN, "AMBIENTE", message);
        }
        ui.add_space(10.);
    }
    pub fn prepare_reason(&self) -> Option<String> {
        if !self.active_version().entry.is_sant_vi_next() {
            return Some("Selecione a Next.".into());
        }
        if !self.active_version().sha_ok {
            return Some("Executável da Next ausente ou divergente.".into());
        }
        if self.system.queue_paused || self.system.archive_locked {
            return Some("Fila pausada ou em arquivamento.".into());
        }
        self.save_block_reason()
    }
    pub fn prepare_shaders(&mut self) {
        if let Some(error) = self.prepare_reason() {
            self.set_notice(Err(error));
            return;
        }
        let paths = self.paths.clone();
        let entry = self.active_version().entry.clone();
        self.notice = None;
        self.tools.prepared = None;
        self.tools.run(Operation::Prepare, move || {
            let state = paths.system_state();
            if state.heavy_locked
                || state.archive_locked
                || state.queue_paused
                || !state.heavy_processes.is_empty()
            {
                return Err("Fila ou processo pesado em andamento.".into());
            }
            tools::prepare(paths.launcher_root, entry)
        });
    }
    pub fn open_prepare_log(&mut self) {
        if self.capture.is_some() {
            return;
        }
        let log = self.paths.launcher_root.join(tools::PREPARE_LOG);
        if let Err(e) = std::process::Command::new("notepad.exe").arg(&log).spawn() {
            self.set_notice(Err(format!("Não foi possível abrir prepare.log · {e}")));
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::core::{launcher::fixture::Workspace, tools::Tdr};
    use egui::{Pos2, RawInput, Rect, Shape, vec2};

    fn draw(app: &mut LauncherApp, size: [f32; 2], actions: &[NavAction]) -> Vec<String> {
        let ctx = Context::default();
        install_theme(&ctx);
        let output = ctx.run(
            RawInput {
                screen_rect: Some(Rect::from_min_size(Pos2::ZERO, vec2(size[0], size[1]))),
                ..Default::default()
            },
            |ctx| {
                egui::CentralPanel::default()
                    .frame(egui::Frame::NONE)
                    .show(ctx, |ui| match app.screen {
                        Screen::Pause => screens::pause_home::render(app, ui, actions),
                        Screen::Diagnostics => help::render(app, ui, actions),
                        Screen::CacheSaves => screens::cache_saves::render(app, ui, actions),
                        Screen::Progress => screens::progress::render(app, ui, actions),
                        _ => unreachable!(),
                    });
            },
        );
        output
            .shapes
            .into_iter()
            .filter_map(|shape| match shape.shape {
                Shape::Text(t)
                    if shape
                        .clip_rect
                        .expand(1.)
                        .contains_rect(Rect::from_min_size(t.pos, t.galley.size())) =>
                {
                    Some(t.galley.job.text.clone())
                }
                _ => None,
            })
            .collect()
    }

    #[test]
    fn next_save_selector_and_restore_confirmation_are_session_local() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        assert_eq!(app.next_save, NextSave::Personal);
        assert!(app.launch_block_reason(LaunchMode::Restore70).is_some());
        for size in [[920., 580.], [1440., 810.]] {
            let labels = draw(&mut app, size, &[NavAction::NextTab]);
            for name in ["Meu save", "Save 70% · isolado", "Restaurar save 70% limpo", "Jogar"] {
                assert!(labels.iter().any(|s| s == name), "{name} {labels:?}");
            }
            assert_eq!(app.next_save, NextSave::Test70);
            assert!(app.selected_save_dir().ends_with(r"forks\sant-vi-next\data-save-70pct"));
            draw(&mut app, size, &[NavAction::SquareAction]);
            assert!(matches!(app.portable.dialog, Some(portable::ProfileDialog::Restore70)));
            assert!(!app.is_busy());
            portable::render(&mut app, &Context::default(), &[NavAction::Back]);
            assert!(app.portable.dialog.is_none() && !app.is_busy());
            app.system.runtime_running = true;
            draw(&mut app, size, &[NavAction::PrevTab]);
            assert_eq!(app.next_save, NextSave::Test70);
            assert!(app.launch_block_reason(LaunchMode::Restore70).is_some());
            app.system.runtime_running = false;
            draw(&mut app, size, &[NavAction::PrevTab]);
            assert_eq!(app.next_save, NextSave::Personal);
        }
        app.next_save = NextSave::Test70;
        assert_eq!(LauncherApp::from_paths(f.paths.clone(), None, true).unwrap().next_save, NextSave::Personal);
    }

    #[test]
    fn home_mods_respond_to_mouse_and_page_keys_at_minimum_size() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        let ctx = Context::default();
        install_theme(&ctx);
        let screen = Rect::from_min_size(Pos2::ZERO, vec2(920., 580.));
        let frame = |app: &mut LauncherApp, events| {
            ctx.run(RawInput { screen_rect: Some(screen), events, ..Default::default() }, |ctx| {
                let actions = app.input.poll(ctx, ctx.wants_keyboard_input());
                egui::CentralPanel::default().frame(egui::Frame::NONE)
                    .show(ctx, |ui| screens::pause_home::render(app, ui, &actions));
            })
        };
        for (key, expected) in [(egui::Key::PageDown, NextMods::Kerosene), (egui::Key::PageUp, NextMods::Disabled)] {
            frame(&mut app, vec![egui::Event::Key {
                key, physical_key: None, pressed: true, repeat: false, modifiers: Default::default(),
            }]);
            assert_eq!(app.next_mods, expected);
        }
        for expected in [NextMods::Kerosene, NextMods::Disabled] {
            let out = frame(&mut app, vec![]);
            let bounds = |name: &str| out.shapes.iter().find_map(|s| match &s.shape {
                Shape::Text(t) if t.galley.job.text == name => {
                    assert_eq!(t.galley.rows.len(), 1, "{name}");
                    let rect = Rect::from_min_size(t.pos, t.galley.size());
                    assert!(screen.contains_rect(rect) && s.clip_rect.expand(1.).contains_rect(rect));
                    Some(rect)
                }
                _ => None,
            }).unwrap_or_else(|| panic!("missing {name}"));
            let pos = bounds(expected.label()).center();
            assert!(bounds("PgUp / PgDn").left() > bounds("Ativado (Kerosene)").right());
            for pressed in [true, false] {
                frame(&mut app, vec![egui::Event::PointerMoved(pos), egui::Event::PointerButton {
                    pos, button: egui::PointerButton::Primary, pressed, modifiers: Default::default(),
                }]);
            }
            assert_eq!((app.next_mods, app.next_save), (expected, NextSave::Personal));
        }
    }

    #[test]
    fn mods_default_and_navigation_are_independent_of_save() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        app.system.env_approved = true;
        assert_eq!(app.next_mods, NextMods::Disabled);
        for (action, save) in [(NavAction::NextTab, NextSave::Test70), (NavAction::PrevTab, NextSave::Personal)] {
            draw(&mut app, [920., 580.], &[action]);
            for (button, mods) in [(NavAction::NextGroup, NextMods::Kerosene), (NavAction::PrevGroup, NextMods::Disabled)] {
                let labels = draw(&mut app, [920., 580.], &[button]);
                for label in ["Mods / Trainer:", "Desativado", "Ativado (Kerosene)", "Jogar"] {
                    assert!(labels.iter().any(|s| s == label), "{label} {labels:?}");
                }
                assert_eq!((app.next_save, app.next_mods), (save, mods));
                assert_eq!(app.launch_block_reason(LaunchMode::Play), None);
                app.request_play();
                assert!(matches!(app.portable.dialog, Some(portable::ProfileDialog::Play)));
                draw(&mut app, [920., 580.], &[NavAction::PrevTab, NavAction::NextGroup]);
                assert_eq!((app.next_save, app.next_mods), (save, mods));
                portable::render(&mut app, &Context::default(), &[NavAction::Back]);
            }
        }
        app.next_mods = NextMods::Kerosene;
        assert_eq!(LauncherApp::from_paths(f.paths.clone(), None, true).unwrap().next_mods, NextMods::Disabled);
    }

    #[test]
    fn trainer_warning_is_informational_and_confirmation_reaches_preflight() {
        let f = Workspace::new();
        for save in [NextSave::Personal, NextSave::Test70] {
            for mods in [NextMods::Disabled, NextMods::Kerosene] {
                let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
                app.system.env_approved = true;
                app.next_save = save;
                app.next_mods = mods;
                app.request_play();
                let ctx = Context::default();
                install_theme(&ctx);
                let mut labels = vec![];
                for _ in 0..3 {
                    let out = ctx.run(RawInput {
                        screen_rect: Some(Rect::from_min_size(Pos2::ZERO, vec2(920., 580.))),
                        ..Default::default()
                    }, |ctx| portable::render(&mut app, ctx, &[]));
                    labels = out.shapes.into_iter().filter_map(|s| match s.shape {
                        Shape::Text(t) => Some(t.galley.job.text.clone()),
                        _ => None,
                    }).collect();
                }
                let status = format!("Mods / Trainer: {}", mods.label());
                assert!(labels.iter().any(|s: &String| s.starts_with(&status) && s.contains("F8")), "{labels:?}");
                assert!(labels.iter().any(|s| s == NextMods::DIR));
                assert_eq!(labels.iter().any(|s| s.contains("Trainer ativo no seu save pessoal")),
                    save == NextSave::Personal && mods == NextMods::Kerosene);
                assert!(labels.iter().any(|s| s == "Confirmar e jogar"));
                // Só chega à leitura do estado do sistema. Sem poll_tools não há despacho.
                let _ = ctx.run(Default::default(), |ctx| portable::render(&mut app, ctx, &[NavAction::Confirm]));
                assert!(app.tools.preflight.is_some() && app.job.is_none(), "{labels:?}");
                let mut job = simulated_fork_job();
                job.next_save = Some(save);
                job.next_mods = Some(mods);
                app.job = Some(job);
                app.next_mods = NextMods::default();
                app.screen = Screen::Progress;
                let progress = draw(&mut app, [920., 580.], &[]);
                assert!(progress.iter().any(|s| s.starts_with(&status) && s.contains("F8")), "{progress:?}");
                assert!(progress.iter().any(|s| s == NextMods::DIR), "{progress:?}");
            }
        }
    }

    #[test]
    fn next_save_badge_in_confirmation_and_progress_uses_dispatched_profile() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        let ctx = Context::default();
        install_theme(&ctx);
        for profile in [NextSave::Personal, NextSave::Test70] {
            app.next_save = profile;
            app.portable.dialog = Some(portable::ProfileDialog::Play);
            let badge = format!("Save: {}", profile.label());
            let mut labels = vec![];
            for _ in 0..3 {
                let out = ctx.run(RawInput {
                    screen_rect: Some(Rect::from_min_size(Pos2::ZERO, vec2(920., 580.))),
                    ..Default::default()
                }, |ctx| portable::render(&mut app, ctx, &[]));
                labels = out.shapes.into_iter().filter_map(|shape| match shape.shape {
                    Shape::Text(t) => Some(t.galley.job.text.clone()),
                    _ => None,
                }).collect();
            }
            assert!(labels.contains(&badge) && labels.iter().any(|s| s == "Confirmar e jogar"), "{labels:?}");
            app.portable.dialog = None;
            let mut job = simulated_fork_job();
            job.next_save = Some(profile);
            app.job = Some(job);
            app.next_save = NextSave::Personal;
            app.screen = Screen::Progress;
            assert!(draw(&mut app, [920., 580.], &[]).contains(&badge));
            app.job = None;
        }
    }

    #[test]
    fn home_and_progress_ask_before_stopping_and_cancel_is_safe() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        app.system.runtime_running = true;
        app.system.games = vec![(0, "santvi.exe".into())];
        let labels = draw(&mut app, [920., 580.], &[NavAction::Confirm]);
        assert!(labels.iter().any(|s| s == "Encerrar jogo"));
        assert!(app.tools.confirm.is_some() && !app.tools.busy());
        let ctx = Context::default();
        install_theme(&ctx);
        let _ = ctx.run(Default::default(), |ctx| {
            app.stop_modal(ctx, &[NavAction::Back])
        });
        assert!(app.tools.confirm.is_none() && !app.tools.busy());
        app.job = Some(simulated_fork_job());
        app.screen = Screen::Progress;
        let labels = draw(&mut app, [1280., 720.], &[NavAction::SquareAction]);
        assert!(labels.iter().any(|s| s == "ENCERRAR JOGO"));
        assert!(app.tools.confirm.is_some() && !app.tools.busy());
        app.system.games[0].0 = 1;
        let _ = ctx.run(Default::default(), |ctx| {
            app.stop_modal(ctx, &[NavAction::Confirm])
        });
        assert!(app.tools.confirm.is_none() && !app.tools.busy());
        assert!(app.notice.unwrap().0);
    }

    #[test]
    fn diagnostics_and_cache_fit_existing_rows() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), None, true).unwrap();
        app.tools.env.tdr = Tdr::Default;
        app.tools.env.diagnosis = Diagnosis::Clean;
        app.tools.env.has_log = true;
        for size in [[920., 580.], [1280., 720.], [1440., 810.]] {
            app.screen = Screen::Diagnostics;
            let labels = draw(&mut app, size, &[]);
            for name in [
                "Diagnóstico da última sessão",
                "TdrDelay · 2 s (padrão do Windows)",
                "OK · A sessão terminou sem erros.",
            ] {
                assert!(
                    labels.iter().any(|s| s == name),
                    "{size:?} {name} {labels:?}"
                );
            }
            if size[0] >= 1280. {
                for name in [
                    "Shader Heap NVIDIA 2048 MiB (Admin)",
                    "Aumentar para 10 s (Admin)",
                    "Restaurar padrão do Windows (Admin)",
                ] {
                    assert!(
                        labels.iter().any(|s| s == name),
                        "{size:?} {name} {labels:?}"
                    );
                }
            }
            app.screen = Screen::CacheSaves;
            let labels = draw(&mut app, size, &[]);
            for name in ["Preparar shaders (VSH5)", "Abrir prepare.log", "Abrir pasta de Mods / Trainer"] {
                assert!(
                    labels.iter().any(|s| s == name),
                    "{size:?} {name} {labels:?}"
                );
            }
        }
    }

    #[test]
    fn maintenance_cannot_dispatch_during_capture_or_other_operations() {
        let f = Workspace::new();
        let mut app = LauncherApp::from_paths(f.paths.clone(), Some(f.root.clone()), true).unwrap();
        app.system.games.push((0, "vodka.exe".into()));
        assert!(!app.can_stop());
        assert!(!app.can_admin(Admin::Heap));
        assert!(app.prepare_reason().is_some());
        app.capture = None;
        let (_tx, rx) = mpsc::channel();
        app.tools.task = Some((Operation::Prepare, Instant::now(), rx));
        assert!(!app.can_stop());
        assert!(!app.can_admin(Admin::Heap));
        assert!(app.launch_block_reason(LaunchMode::Play).is_some());
        assert!(app.save_block_reason().is_some());
    }
}
