//! Sant-VI never loads the NVIDIA settings API, including during preparation.
/// The launch harness checks the active profile read-only.
pub(crate) fn apply() {
    tracing::info!("Sant-VI 3: driver profile writes unavailable");
}
pub fn command()->i32 {
    eprintln!("Sant-VI 3: driver profile editing is unavailable");
    3
}
