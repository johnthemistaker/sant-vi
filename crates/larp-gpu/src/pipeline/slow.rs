//! Keeps a small set of graphics PSOs that caused long first-use waits.
//! A key requests residency only. It never substitutes a pipeline or a blob.

use std::collections::{HashMap, HashSet};
use std::io::{self, Read};
use std::sync::{Mutex, OnceLock};
use std::time::Duration;

const LIMIT: usize = 32;
const MIN_WAIT: Duration = Duration::from_millis(150);
// A selection budget in units of past waits, not a time limit for the
// driver. The boot already makes other PSOs through the same queue.
const SELECTION_MS: u64 = 4000;
const FILE: &str = "slow-graphics-v1.txt";

#[derive(Default)]
struct Slow {
    scores: HashMap<String, u64>,
    dirty: bool,
}

impl Slow {
    fn note(&mut self, key: &str, ms: u64) {
        if self.scores.get(key).is_some_and(|&before| before >= ms) {
            return;
        }
        if self.scores.len() == LIMIT && !self.scores.contains_key(key) {
            let Some((lowest, score)) = self.scores.iter().min_by_key(|(key, score)| (**score, *key)) else { return };
            if *score >= ms {
                return;
            }
            let lowest = lowest.clone();
            self.scores.remove(&lowest);
        }
        self.scores.insert(key.to_owned(), ms);
        self.dirty = true;
    }

    fn parse(text: &str) -> Self {
        let mut state = Self::default();
        for line in text.lines() {
            let Some((key, ms)) = line.split_once(' ') else { continue };
            let Ok(ms) = ms.parse::<u64>() else { continue };
            if key.len() == 32 && key.bytes().all(|b| b.is_ascii_hexdigit()) && ms >= MIN_WAIT.as_millis() as u64 {
                state.note(key, ms);
            }
        }
        state.dirty = false;
        state
    }

    fn format(&self) -> String {
        use std::fmt::Write;
        let mut entries: Vec<_> = self.scores.iter().collect();
        entries.sort_unstable_by(|(a, _), (b, _)| a.cmp(b));
        let mut text = String::new();
        for (key, ms) in entries {
            let _ = writeln!(text, "{key} {ms}");
        }
        text
    }

    fn selected(&self) -> HashSet<String> {
        let mut entries: Vec<_> = self.scores.iter().collect();
        entries.sort_unstable_by(|(a_key, a_ms), (b_key, b_ms)| b_ms.cmp(a_ms).then(a_key.cmp(b_key)));
        let mut remaining = SELECTION_MS;
        let mut selected = HashSet::new();
        for (key, &ms) in entries {
            if let Some(left) = remaining.checked_sub(ms) {
                remaining = left;
                selected.insert(key.clone());
            }
        }
        selected
    }
}

struct History {
    // Fixed for the run. A late first use cannot expand the retained set
    // while the bulk pipeline queue is making and releasing objects.
    selected: HashSet<String>,
    learned: Mutex<Slow>,
}

fn history() -> Option<&'static History> {
    static ON: OnceLock<bool> = OnceLock::new();
    if !*ON.get_or_init(|| std::env::var_os("LARP_PSO_RETAIN_SLOW").is_some_and(|v| v == "1")) {
        return None;
    }
    let dir = super::blobs::dir()?;
    static HISTORY: OnceLock<History> = OnceLock::new();
    Some(HISTORY.get_or_init(|| {
        let mut text = String::new();
        let state = match std::fs::File::open(dir.join(FILE)).and_then(|f| f.take(4096).read_to_string(&mut text)) {
            Ok(_) => Slow::parse(&text),
            Err(e) if e.kind() == io::ErrorKind::NotFound => Slow::default(),
            Err(e) => {
                tracing::warn!(error = %e, "pipeline: slow graphics list not loaded");
                Slow::default()
            }
        };
        let selected = state.selected();
        tracing::info!(count = selected.len(), "pipeline: keep previously slow graphics PSOs");
        History {
            selected,
            learned: Mutex::new(state),
        }
    }))
}

pub(super) fn retain(key: &str) -> bool {
    history().is_some_and(|history| history.selected.contains(key))
}

pub(super) fn note(key: &str, waited: Duration) {
    if waited >= MIN_WAIT && let Some(history) = history() {
        history.learned.lock().unwrap_or_else(|e| e.into_inner()).note(key, waited.as_millis() as u64);
    }
}

pub(super) fn dirty() -> bool {
    history().is_some_and(|h| h.learned.lock().unwrap_or_else(|e| e.into_inner()).dirty)
}

// The existing pipeline writer serializes calls to this function.
pub(super) fn save() -> io::Result<()> {
    let (Some(history), Some(dir)) = (history(), super::blobs::dir()) else { return Ok(()) };
    let text = {
        let mut state = history.learned.lock().unwrap_or_else(|e| e.into_inner());
        if !state.dirty {
            return Ok(());
        }
        state.dirty = false;
        state.format()
    };
    let path = dir.join(FILE);
    let tmp = dir.join(format!("{FILE}.{}.tmp", std::process::id()));
    let result = std::fs::write(&tmp, text).and_then(|()| std::fs::rename(&tmp, path));
    if result.is_err() {
        let _ = std::fs::remove_file(tmp);
        history.learned.lock().unwrap_or_else(|e| e.into_inner()).dirty = true;
    }
    result
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn slow_graphics_round_trip_rejects_invalid_and_keeps_only_the_slowest() {
        let mut text = "bad 9000\n".to_owned();
        for i in 0..40 {
            text.push_str(&format!("{i:032x} {}\n", 140 + i));
        }
        text.push_str(&format!("{:032x} 500\n", 39));
        let loaded = Slow::parse(&text);
        assert!(!loaded.dirty);
        assert_eq!(loaded.scores.len(), 30);
        assert_eq!(loaded.scores[&format!("{:032x}", 39)], 500);
        let mut learned = Slow::parse(&loaded.format());
        learned.note(&format!("{:032x}", 40), 800);
        learned.note(&format!("{:032x}", 41), 700);
        learned.note(&format!("{:032x}", 42), 600);
        assert!(learned.dirty);
        assert_eq!(learned.scores.len(), LIMIT);
        assert!(!learned.scores.contains_key(&format!("{:032x}", 10)));
        let reloaded = Slow::parse(&learned.format());
        assert_eq!(reloaded.scores, learned.scores);
        let selected = reloaded.selected();
        assert!(selected.contains(&format!("{:032x}", 40)));
        assert!(selected.len() < reloaded.scores.len());
        assert!(selected.iter().map(|key| reloaded.scores[key]).sum::<u64>() <= SELECTION_MS);
    }
}
