//! Camada de animações e transições fluidas estilo GTA VI (respeitando movimento reduzido).

use eframe::egui::{Context, Id};
use std::time::Instant;

pub struct MotionState {
    pub reduced: bool,
    pub screen_entered: Instant,
    pub tab_changed: Instant,
    pub row_changed: Instant,
}

#[allow(dead_code)]
impl MotionState {
    pub fn new(reduced: bool) -> Self {
        let now = Instant::now();
        Self {
            reduced,
            screen_entered: now,
            tab_changed: now,
            row_changed: now,
        }
    }

    pub fn on_screen_change(&mut self) {
        self.screen_entered = Instant::now();
        self.tab_changed = self.screen_entered;
        self.row_changed = self.screen_entered;
    }

    pub fn on_tab_change(&mut self) {
        self.tab_changed = Instant::now();
        self.row_changed = self.tab_changed;
    }

    pub fn on_row_change(&mut self) {
        self.row_changed = Instant::now();
    }

    /// Progresso suavizado (ease-out cúbico) de 0.0 -> 1.0 para entrada de tela/aba.
    pub fn screen_fade(&self, ctx: &Context) -> f32 {
        if self.reduced {
            return 1.0;
        }
        let dur = 0.16_f32;
        let t = (self.screen_entered.elapsed().as_secs_f32() / dur).clamp(0.0, 1.0);
        if t < 1.0 {
            ctx.request_repaint();
        }
        1.0 - (1.0 - t).powi(3)
    }

    pub fn tab_fade(&self, ctx: &Context) -> f32 {
        if self.reduced {
            return 1.0;
        }
        let dur = 0.13_f32;
        let t = (self.tab_changed.elapsed().as_secs_f32() / dur).clamp(0.0, 1.0);
        if t < 1.0 {
            ctx.request_repaint();
        }
        1.0 - (1.0 - t).powi(3)
    }

    pub fn detail_fade(&self, ctx: &Context) -> f32 {
        if self.reduced {
            return 1.0;
        }
        let dur = 0.12_f32;
        let t = (self.row_changed.elapsed().as_secs_f32() / dur).clamp(0.0, 1.0);
        if t < 1.0 {
            ctx.request_repaint();
        }
        1.0 - (1.0 - t).powi(2)
    }

    pub fn animate_bool(&self, ctx: &Context, id: Id, value: bool, secs: f32) -> f32 {
        ctx.animate_bool_with_time(id, value, if self.reduced { 0.0 } else { secs })
    }

    pub fn animate_value(&self, ctx: &Context, id: Id, value: f32, secs: f32) -> f32 {
        ctx.animate_value_with_time(id, value, if self.reduced { 0.0 } else { secs })
    }
}
