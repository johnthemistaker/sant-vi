pub mod gamepad;

use eframe::egui::{Context, Key};
use gamepad::{GamepadManager, LivePadSnapshot, PadKind};

/// Estilo dos ícones de botões exibidos no rodapé e abas (L1/R1, ✕ ○ □ △ ou Teclado).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PromptStyle {
    PlayStation,
    Xbox,
    Keyboard,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PromptPreference {
    Auto,
    PlayStation,
    Keyboard,
}

impl PromptPreference {
    pub const ALL: [Self; 3] = [Self::Auto, Self::PlayStation, Self::Keyboard];
    pub fn label(self) -> &'static str {
        match self {
            Self::Auto => "Automático",
            Self::PlayStation => "PlayStation",
            Self::Keyboard => "Teclado",
        }
    }
}

/// Ações unificadas de navegação (Teclado + Mouse + DualShock 4 / XInput).
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum NavAction {
    Up,
    Down,
    Left,
    Right,
    Confirm,      // Enter / Space / Cross (✕) / A
    Back,         // Esc / Backspace / Circle (○) / B
    SquareAction, // R / Square (□) / X  (ex.: Restaurar padrão / Aquecer / Modo seco)
    TriangleAction, // S / F5 / Triangle (△) / Y (ex.: Salvar / Restaurar todas / Backup)
    PrevTab,      // Q / [ / L1 / LB
    NextTab,      // E / ] / R1 / RB
    PrevGroup,    // PageUp / L2 / LT
    NextGroup,    // PageDown / R2 / RT
    Options,      // F1 / Options / Start
    Scroll(f32),  // Right stick vertical scroll
}

pub struct InputRouter {
    pub gamepad: GamepadManager,
    pub last_auto_style: PromptStyle,
    pub preference: PromptPreference,
}

impl InputRouter {
    pub fn new() -> Self {
        let gamepad = GamepadManager::start();
        Self {
            gamepad,
            last_auto_style: PromptStyle::PlayStation,
            preference: PromptPreference::Auto,
        }
    }

    pub fn prompt_style(&self) -> PromptStyle {
        match self.preference {
            PromptPreference::Auto => self.last_auto_style,
            PromptPreference::PlayStation => PromptStyle::PlayStation,
            PromptPreference::Keyboard => PromptStyle::Keyboard,
        }
    }

    pub fn pad_snapshot(&self) -> LivePadSnapshot {
        self.gamepad.snapshot()
    }

    /// Coleta ações de teclado e controle quando a janela está focada e nenhum campo de texto
    /// está capturando digitação.
    pub fn poll(&mut self, ctx: &Context, text_editing: bool) -> Vec<NavAction> {
        let mut actions = Vec::new();
        let focused = ctx.input(|i| i.focused);

        // 1. Gamepad (só emite ações se a janela estiver focada para não interferir com o jogo)
        let pad_events = self.gamepad.poll_actions(focused);
        if !pad_events.is_empty() {
            let snap = self.gamepad.snapshot();
            self.last_auto_style = match snap.kind {
                PadKind::DualShock4 | PadKind::DualSense => PromptStyle::PlayStation,
                PadKind::XInput => PromptStyle::Xbox,
                PadKind::None => self.last_auto_style,
            };
            actions.extend(pad_events);
        } else if self.gamepad.snapshot().connected && self.preference == PromptPreference::Auto {
            // Se um DualShock 4 conectou e ainda não houve tecla de teclado nesta frame
            if matches!(
                self.gamepad.snapshot().kind,
                PadKind::DualShock4 | PadKind::DualSense
            ) && self.last_auto_style == PromptStyle::Xbox
            {
                self.last_auto_style = PromptStyle::PlayStation;
            }
        }

        // 2. Teclado (só quando não está digitando num TextEdit)
        let mut kb_used = false;
        if !text_editing {
            ctx.input(|i| {
                if i.key_pressed(Key::ArrowUp) || i.key_pressed(Key::W) {
                    actions.push(NavAction::Up);
                    kb_used = true;
                }
                if i.key_pressed(Key::ArrowDown) || i.key_pressed(Key::S) {
                    actions.push(NavAction::Down);
                    kb_used = true;
                }
                if i.key_pressed(Key::ArrowLeft) || i.key_pressed(Key::A) {
                    actions.push(NavAction::Left);
                    kb_used = true;
                }
                if i.key_pressed(Key::ArrowRight) || i.key_pressed(Key::D) {
                    actions.push(NavAction::Right);
                    kb_used = true;
                }
                if i.key_pressed(Key::Enter) || i.key_pressed(Key::Space) {
                    actions.push(NavAction::Confirm);
                    kb_used = true;
                }
                if i.key_pressed(Key::Escape) || i.key_pressed(Key::Backspace) {
                    actions.push(NavAction::Back);
                    kb_used = true;
                }
                if i.key_pressed(Key::Q) || i.key_pressed(Key::OpenBracket) {
                    actions.push(NavAction::PrevTab);
                    kb_used = true;
                }
                if i.key_pressed(Key::E) || i.key_pressed(Key::CloseBracket) {
                    actions.push(NavAction::NextTab);
                    kb_used = true;
                }
                if i.key_pressed(Key::R) {
                    actions.push(NavAction::SquareAction);
                    kb_used = true;
                }
                if i.key_pressed(Key::F) || i.key_pressed(Key::F5) {
                    actions.push(NavAction::TriangleAction);
                    kb_used = true;
                }
                if i.key_pressed(Key::PageUp) {
                    actions.push(NavAction::PrevGroup);
                    kb_used = true;
                }
                if i.key_pressed(Key::PageDown) {
                    actions.push(NavAction::NextGroup);
                    kb_used = true;
                }
            });
        } else {
            // Mesmo digitando em TextEdit, Escape sai do campo / fecha modal
            ctx.input(|i| {
                if i.key_pressed(Key::Escape) {
                    actions.push(NavAction::Back);
                    kb_used = true;
                }
            });
        }

        if ctx.input(|i| i.key_pressed(Key::F1)) {
            actions.push(NavAction::Options);
            kb_used = true;
        }
        if kb_used {
            self.last_auto_style = PromptStyle::Keyboard;
        }

        actions
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn prompt_preference_cycles_and_respects_override() {
        let mut router = InputRouter::new();
        assert_eq!(router.prompt_style(), PromptStyle::PlayStation);
        router.preference = PromptPreference::Keyboard;
        assert_eq!(router.prompt_style(), PromptStyle::Keyboard);
        router.preference = PromptPreference::PlayStation;
        assert_eq!(router.prompt_style(), PromptStyle::PlayStation);
        router.preference = PromptPreference::Auto;
        router.last_auto_style = PromptStyle::Keyboard;
        assert_eq!(router.prompt_style(), PromptStyle::Keyboard);
    }
}
