//! Sant-VI 3: replay the subset of actual program identities needed by
//! previous runs, including exact quad masks. The shader and driver cache
//! remain native. No blob or DXIL is ever treated as a usable D3D12 PSO.
use super::*;
use std::cell::Cell;

#[derive(Default, Clone, Copy)]
pub(super) struct Choice {
    pub base: Option<usize>,
    pub quad: Option<usize>,
}
impl Choice {
    pub(super) fn base_rank(self) -> Option<usize> {
        self.base.into_iter().chain(self.quad).min()
    }
}
pub(super) type Plan = HashMap<String, Choice>;
pub(super) fn parse(text: &str) -> Option<Plan> {
    let (head, body) = text.split_once('\n')?;
    if head.strip_prefix("SANT3 ")? != blake3::hash(body.as_bytes()).to_hex().as_str() {
        return None;
    }
    let mut plan = Plan::new();
    for (i, row) in body.lines().enumerate() {
        let (k, q) = row.split_once(' ')?;
        if i >= 6144
            || k.len() != 32
            || !k
                .bytes()
                .all(|c| c.is_ascii_hexdigit() && !c.is_ascii_uppercase())
        {
            return None;
        }
        let choice = plan.entry(k.to_owned()).or_default();
        let slot = match q {
            "0" => &mut choice.base,
            "1" => &mut choice.quad,
            _ => return None,
        };
        if slot.replace(i).is_some() {
            return None;
        }
    }
    (!plan.is_empty()).then_some(plan)
}
pub(super) fn plan() -> Option<&'static Plan> {
    static PLAN: OnceLock<Option<Plan>> = OnceLock::new();
    PLAN.get_or_init(|| {
        let p = std::env::var_os("LARP_S3_PLAN")?;
        let parsed = std::fs::metadata(&p)
            .ok()
            .filter(|m| m.len() <= 256 * 1024)
            .and_then(|_| std::fs::read_to_string(p).ok())
            .and_then(|s| parse(&s));
        if parsed.is_none() {
            tracing::warn!("Sant-VI 3: invalid plan, retaining native lazy policy");
        }
        parsed.map(|mut plan| {
            feedback::restore(&mut plan);
            plan
        })
    })
    .as_ref()
}
pub(super) fn all_compute() -> bool {
    static ALL: OnceLock<bool> = OnceLock::new();
    *ALL.get_or_init(|| std::env::var_os("LARP_S3_COMPUTE").is_some_and(|v| v == "1"))
}

/// When opt-in `LARP_S02_PREWARM` is enabled, `FRONTIER` is suppressed so the two
/// speculative policies are strictly mutually exclusive; when `PREWARM` is off
/// (the default), `FRONTIER` retains its exact baseline limit.
fn effective_frontier_cap(frontier_cap: usize, prewarm_cap: usize) -> usize {
    if prewarm_cap > 0 { 0 } else { frontier_cap }
}

pub(super) fn dispatch(
    plan: &Plan,
    list: &[super::super::created::Listed],
    containers: &mut HashMap<String, super::super::created::StoredShader>,
    quads: &HashSet<String>,
    drawn: &HashSet<String>,
) {
    let t = Instant::now();
    let mut selected = Vec::new();
    let mut matched = 0;
    let families = feedback::has_families();
    let raw_frontier_cap = frontier::limit();
    let prewarm_cap = prewarm::limit();
    let frontier_cap = effective_frontier_cap(raw_frontier_cap, prewarm_cap);
    if prewarm_cap > 0 && raw_frontier_cap > 0 {
        tracing::info!(
            raw_frontier_cap,
            prewarm_cap,
            "S02: LARP_S02_PREWARM active; suppressing FRONTIER for exclusive policy"
        );
    }
    if frontier_cap>0 {frontier::begin(t);}
    let learned_keys = (families || frontier_cap > 0 || prewarm_cap > 0 || feedback::refill_enabled()).then(||
        list.iter().map(|row| row.key()).collect::<Vec<_>>());
    let expanded = learned_keys.as_ref().and_then(|keys| {
        feedback::supplement(plan, list, keys, containers, drawn, quads)
    });
    let plan = expanded.as_ref().unwrap_or(plan);
    let relatives = learned_keys.as_ref().filter(|_| families).map(|keys| feedback::relatives(list, keys, plan, drawn, quads));
    if let Some(extra) = &relatives {
        tracing::info!(siblings = extra.len(), "S3: bounded family preloads");
    }
    for (i, row) in list.iter().enumerate() {
        let fresh;
        let key = if let Some(keys) = &learned_keys {
            &keys[i]
        } else {
            fresh = row.key();
            &fresh
        };
        let compute = matches!(row.shaders.as_slice(), [("compute", _)]);
        let c = plan.get(key).or_else(|| relatives.as_ref()?.get(&i)).copied().unwrap_or_default();
        let base = c.base_rank()
            .or_else(|| (drawn.contains(key) || quads.contains(key) || (compute && all_compute())).then_some(usize::MAX - 1));
        let quad = c
            .quad
            .or_else(|| quads.contains(key).then_some(usize::MAX - 1));
        matched += usize::from(c.base.is_some()) + usize::from(c.quad.is_some());
        if let Some(rank) = base {
            selected.push((rank, i, false));
        }
        if !compute && let Some(rank) = quad {
            selected.push((rank, i, true));
        }
    }
    selected.sort_unstable();
    // Append only after exact, native and existing optional family entries.
    // Stage guesses use the normal identity check and never synthesize quad.
    let exact_len = selected.len();
    if frontier_cap>0 && let Some(keys)=&learned_keys {
        let mut occupied:HashSet<_>=selected.iter().map(|&(_,i,_)|&keys[i]).collect();
        for i in frontier::select(list,keys,plan,drawn,quads,containers,frontier_cap) {
            if occupied.insert(&keys[i]){selected.push((usize::MAX,i,false));}
        }
        tracing::info!(frontier_cap,offered=selected.len()-exact_len,"S32 unseen-state preloads");
    }
    let mut counts = [0usize; 3];
    let mut missing = 0;
    for (ordinal,(rank,i,quad)) in selected.into_iter().enumerate() {
        let row = &list[i];
        if !row.shaders.iter().all(|(_, hash)| containers.contains_key(hash)) {
            missing += 1;
            continue;
        }
        let shaders: Vec<_> = row
            .shaders
            .iter()
            .map(|(stage, hash)| containers.get_mut(hash).expect("checked").resolve(stage))
            .collect();
        // Intrinsic bake and cull priorities are not evidence of use.
        // Let their normal creation path decide retention, never a family guess.
        if rank==usize::MAX && shaders.iter().any(|s|
            s.cull || crate::draw::BAKE_PIXEL_SHADERS.contains(&s.hash.as_str())) {
            continue;
        }
        let base = shared(Pending::new(shaders, row.graphics()));
        let p = if quad {
            shared(Pending::quad_of(&base))
        } else {
            base
        };
        if ordinal >= exact_len {
            let _=p.preload_tier.fetch_update(Ordering::AcqRel,Ordering::Acquire,|t|
                (t!=TIER_DRAWN && t!=TIER_FAMILY).then_some(TIER_FRONTIER));
        } else if rank == usize::MAX {
            p.mark_family();
        } else {
            p.mark_preload_drawn();
        }
        counts[if p.computes() {
            0
        } else if quad {
            2
        } else {
            1
        }] += 1;
        queue(&p);
    }
    if prewarm_cap > 0 && let Some(keys) = &learned_keys {
        let mut queued_prewarm = 0usize;
        for i in prewarm::select(list, keys, plan, drawn, quads, containers, prewarm_cap) {
            let row = &list[i];
            if !row.shaders.iter().all(|(_, h)| containers.contains_key(h)) {
                continue;
            }
            let shaders: Vec<_> = row
                .shaders
                .iter()
                .map(|(stage, hash)| containers.get_mut(hash).expect("checked").resolve(stage))
                .collect();
            if shaders.iter().any(|s| s.cull || crate::draw::BAKE_PIXEL_SHADERS.contains(&s.hash.as_str())) {
                continue;
            }
            let p = shared(Pending::new(shaders, row.graphics()));
            p.mark_prewarm();
            if queue_prewarm(&p) {
                queued_prewarm += 1;
            }
        }
        tracing::info!(prewarm_cap, queued = queued_prewarm, "S02 pre-world warm-blob candidates queued");
    }
    tracing::info!(
        listed = list.len(),
        matched,
        missing,
        compute = counts[0],
        graphics = counts[1],
        quad = counts[2],
        ms = t.elapsed().as_millis() as u64,
        "Sant-VI 3: resident work issued before menu release"
    );
}
#[derive(Clone, Copy, Default)]
struct Costs {
    cached: u64,
    cold: u64,
    rejections: u32,
}
thread_local! {static COST:Cell<Costs>=const{Cell::new(Costs{cached:0,cold:0,rejections:0})};}
pub(in crate::pipeline) fn created_cost(_name: &str, blob: bool, elapsed: Duration, ok: bool) {
    let mut v = COST.get();
    if blob {
        v.cached += elapsed.as_micros() as u64;
    } else {
        v.cold += elapsed.as_micros() as u64;
    }
    if !ok {
        v.rejections += 1;
    }
    COST.set(v);
}
pub(super) struct Creation<'a> {
    start: Instant,
    p: &'a Pending,
    queued: bool,
    previous: Costs,
}
impl<'a> Creation<'a> {
    pub(super) fn begin(p: &'a Pending) -> Self {
        Self {
            start: Instant::now(),
            p,
            queued: p.asked.load(Ordering::Relaxed) == u64::MAX,
            previous: COST.replace(Costs::default()),
        }
    }
}
impl Drop for Creation<'_> {
    fn drop(&mut self) {
        let v = COST.replace(self.previous);
        let us = self.start.elapsed().as_micros() as u64;
        if feedback::enabled() {
            feedback::observe(self.p, v.cached, v.cold, 0);
        }
        if us >= 20000 || v.rejections != 0 || crate::timeline::on() {
            let base = self.p.base.as_deref().unwrap_or(self.p);
            tracing::info!(key=%self.p.key,base=%base.key,quad=self.p.base.is_some(),compute=self.p.computes(),ahead=self.queued,us,cached_us=v.cached,cold_us=v.cold,rejected=v.rejections,ready=self.p.made.get().is_some_and(Option::is_some),frame=crate::frame::current(),"S3 create");
        }
    }
}

#[cfg(test)]
#[test]
fn recipe_identity_limits() {
    let a = "123456789012345678901234567890ab";
    let wrap = |body: &str| format!("SANT3 {}\n{body}", blake3::hash(body.as_bytes()).to_hex());
    let body = format!("{a} 0\n{a} 1\n");
    let plan = parse(&wrap(&body)).unwrap();
    assert_eq!(plan[a].quad, Some(1));
    assert_eq!(plan[a].base, Some(0));
    assert!(parse(&wrap(&body.repeat(2))).is_none());
    assert!(parse(&wrap(&format!("{a} 2\n"))).is_none());
    assert!(parse(&wrap(&body).replace(" 0\n", " 1\n")).is_none());
}

#[cfg(test)]
#[test]
fn s02_prewarm_and_frontier_are_mutually_exclusive() {
    assert_eq!(effective_frontier_cap(640, 0), 640);
    assert_eq!(effective_frontier_cap(0, 0), 0);
    assert_eq!(effective_frontier_cap(640, 640), 0);
    assert_eq!(effective_frontier_cap(640, 1), 0);
}
