from pathlib import Path
g=Path('crates/larp-gpu/src')
def edit(name,*replacements):
 p=g/name;s=p.read_text('utf8')
 for x,y in replacements:
  assert s.count(x)==1,(name,x,s.count(x))
  s=s.replace(x,y)
 p.write_bytes(s.encode())
edit('rr.rs',('const GIVE_UP_AFTER: u64 = 30;', '''const FAILURES_BEFORE_PAUSE: u64 = 30;
const RETRY_FRAMES: u64 = 180;'''),('static GIVEN_UP: AtomicBool = AtomicBool::new(false);','static RETRY_AT: AtomicU64 = AtomicU64::new(0);'),
('        release_guides();','''        RETRY_AT.store(0, Relaxed);
        FAILED_IN_A_ROW.store(0, Relaxed);
        release_guides();'''),
('    asked() && crate::dlss::rr_available() && !GIVEN_UP.load(Relaxed)','''    asked() && crate::dlss::rr_available() && !paused()
}

fn paused() -> bool {
    let deadline = RETRY_AT.load(Relaxed);
    deadline != 0 && crate::queue::presented() < deadline
}

fn retry_after(frame: u64, failures: u64, creation: bool) -> Option<u64> {
    (creation || failures >= FAILURES_BEFORE_PAUSE).then(|| frame.saturating_add(RETRY_FRAMES))
}

fn pause_after_failure(creation: bool) {
    let failures = FAILED_IN_A_ROW.fetch_add(1, Relaxed) + 1;
    if let Some(until) = retry_after(crate::queue::presented(), failures, creation) {
        RETRY_AT.fetch_max(until, Relaxed);
        tracing::warn!(until, failures, "Ray Reconstruction: temporarily using SR after an NGX refusal");
    }'''),
('    if GIVEN_UP.load(Relaxed) {\n        return "Fell back to DLSS SR after driver refusals.".to_owned();','    if paused() {\n        return "DLSS SR active after an NGX refusal. RR will retry automatically.".to_owned();'),
('    if used > 0 {','    if used > 0 && LAST_TAKEN.load(Relaxed) == 2 {'),
('    USED.fetch_add(1, Relaxed);','''    let resumed = RETRY_AT.swap(0, Relaxed) != 0;
    if USED.fetch_add(1, Relaxed) == 0 || resumed {
        tracing::info!(resumed, "Ray Reconstruction: NGX evaluation succeeded");
    }'''),
('    let _ = fallback("NGX could not create the Ray Reconstruction feature");','''    pause_after_failure(true);
    let _ = fallback("NGX could not create the Ray Reconstruction feature");'''),
('''    if FAILED_IN_A_ROW.fetch_add(1, Relaxed) + 1 >= GIVE_UP_AFTER && !GIVEN_UP.swap(true, Relaxed) {
        tracing::warn!("Ray Reconstruction: {GIVE_UP_AFTER} consecutive NGX refusals; falling back to DLSS SR for this run");
    }''','    pause_after_failure(false);'),
('    fn built_in_map_matches_default_gbuffer() {','''    fn video_rr_refusals_allow_recovery_without_recreating_each_frame() {
        assert_eq!(retry_after(100, 1, true), Some(280));
        assert_eq!(retry_after(100, 29, false), None);
        assert_eq!(retry_after(100, 30, false), Some(280));
        assert_eq!(retry_after(u64::MAX - 3, 31, false), Some(u64::MAX));
    }

    #[test]
    fn built_in_map_matches_default_gbuffer() {'''))
edit('dlss.rs',('    slot.refused = feature.is_none().then_some(request);','''    // RR schedules a bounded retry after a failed allocation. A permanent
    // refusal here would keep the same request disabled after VRAM recovers.
    slot.refused = (feature.is_none() && request.packed.is_none()).then_some(request);'''))
edit('cardmem.rs',('    crate::rr::ready() || crate::dlssfg::generated_each() > 0','''    // Reserve room before a first allocation and across temporary FG
    // suspensions. XeFG presents through its own swap chain and never
    // increments the DLSS-G generated count.
    crate::rr::asked() || crate::dlssfg::generation_requested() || crate::xefg::presents()
        || crate::dlssfg::generated_each() > 0'''))
edit('dlssfg.rs',('/// What was asked for.\nfn asked()', '''/// Pure atomic read for cardmem, including while the presenter is paused.
pub(crate) fn generation_requested() -> bool {
    ASKED.load(Relaxed) != 0
}

/// What was asked for.
fn asked()'''))
edit('pipeline/manifest.rs',
('let Some(identity) = identity_now(dir)', 'let Some((identity, parent)) = identity_now(dir)'),
('Ok(bytes) => match decode(&bytes, &identity) {','Ok(bytes) => match decode(&bytes, &identity).or_else(|| parent.and_then(|prior| decode(&bytes, &prior))) {'),
('fn identity_now(dir: &Path) -> Option<[u8; IDENTITY]> {','fn identity_now(dir: &Path) -> Option<([u8; IDENTITY], Option<[u8; IDENTITY]>)> {'),
('    Some(video_identity(&parts).unwrap_or_else(|| parts.identity()))','    Some(video_identity(&parts).unwrap_or_else(|| (parts.identity(), None)))'),
('fn video_identity(parts: &Parts) -> Option<[u8; 32]> {','fn video_identity(parts: &Parts) -> Option<([u8; 32], Option<[u8; 32]>)> {'),
('    (candidate == *known.as_bytes()).then_some(candidate)','''    if candidate != *known.as_bytes() { return None; }
    // Write with THIS executable’s identity on the next normal save.
    prior.exe = parts.exe;
    Some((prior.identity(), Some(candidate)))'''),
('if let Some(id) = video_identity(&parts) {','if let Some((current,Some(id))) = video_identity(&parts) {'),
('                        println!("Matched', '''                        assert!(decode(&raw,&current).is_none());
                        assert_eq!(&encode(&current, entries.iter().map(|(k,v)| (*k,*v)).collect())[HEADER..], &raw[HEADER..]);
                        println!("Matched'''),
('assert_eq!(video_identity(&next),Some(id));','assert_eq!(video_identity(&next),Some((current, Some(id))));'))
