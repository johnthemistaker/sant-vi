//! Only the catalog reader may spend the remainder. It can prove availability
//! without delaying live creation or changing the order of the existing plan.
use super::super::super::created::{Listed, StoredShader};
use super::*;
pub(super) static ROOM: OnceLock<usize> = OnceLock::new();

pub(in crate::pipeline::make) fn refill_enabled() -> bool {
    ROOM.get().is_some_and(|&n| n != 0)
}

fn fill(
    plan: &mut Plan,
    prior: &Rows,
    mut room: usize,
    eligible: impl Fn(&str, bool) -> bool,
) -> usize {
    let mut order: Vec<_> = prior.iter().filter(|(_, c)| c.score() >= 200_000).collect();
    order.sort_unstable_by_key(|(k, c)| (std::cmp::Reverse(c.score()), *k));
    // Keep the measured prefix and the full original order unchanged.
    let first = plan
        .values()
        .flat_map(|v| [v.base, v.quad])
        .flatten()
        .max()
        .map_or(0, |v| v + 1);
    for (i, ((k, q), _)) in order.into_iter().enumerate() {
        if room == 0 {
            break;
        }
        let old = plan.get(k).copied().unwrap_or_default();
        let base = old.base_rank().is_none();
        let cost = usize::from(base) + usize::from(*q && old.quad.is_none());
        if cost == 0 || cost > room || !eligible(k, *q) {
            continue;
        }
        let slot = plan.entry(k.clone()).or_default();
        if *q {
            slot.quad = Some(first + i);
        } else {
            slot.base = Some(first + i);
        }
        room -= cost;
    }
    room
}

fn expand(
    plan: &Plan,
    rows: &Rows,
    room: usize,
    list: &[Listed],
    keys: &[String],
    containers: &HashMap<String, StoredShader>,
) -> (Plan, usize) {
    let demand: std::collections::HashSet<_> = rows.keys().map(|(k, _)| k.as_str()).collect();
    let mut usable = HashMap::new();
    for (k, r) in keys.iter().zip(list) {
        if demand.contains(k.as_str())
            && !r.shaders.is_empty()
            && r.shaders.iter().all(|(_, h)| containers.contains_key(h))
        {
            usable.insert(
                k.as_str(),
                !matches!(r.shaders.as_slice(), [("compute", _)]),
            );
        }
    }
    let mut copy = plan.clone();
    let left = fill(&mut copy, rows, room, |k, q| {
        usable.get(k).is_some_and(|&graphics| !q || graphics)
    });
    (copy, left)
}

pub(in crate::pipeline::make) fn supplement(
    plan: &Plan,
    list: &[Listed],
    keys: &[String],
    containers: &HashMap<String, StoredShader>,
    drawn: &std::collections::HashSet<String>,
    quads: &std::collections::HashSet<String>,
) -> Option<Plan> {
    let room = *ROOM.get()?;
    if room == 0 {
        return None;
    }
    let prior = &JOURNAL.get()?.as_ref()?.prior;
    let (out, left) = expand(plan, prior, room, list, keys, containers);
    // The cap limits promotion as well as extra work. Count identities,
    // not duplicate catalog records, and report the native overlap separately.
    let mut promoted = 0;
    let mut seen = std::collections::HashSet::new();
    for (key, row) in keys.iter().zip(list) {
        let Some(after) = out.get(key) else { continue };
        let before = plan.get(key).copied().unwrap_or_default();
        let add_base = before.base_rank().is_none() && after.base_rank().is_some();
        let add_quad = before.quad.is_none() && after.quad.is_some();
        if (!add_base && !add_quad) || !seen.insert(key) {
            continue;
        }
        let native = drawn.contains(key)
            || quads.contains(key)
            || (matches!(row.shaders.as_slice(), [("compute", _)])
                && super::super::resident::all_compute());
        promoted += usize::from(add_base && native) + usize::from(add_quad && quads.contains(key));
    }
    tracing::info!(
        room,
        charged = room - left,
        promoted,
        new_objects = room - left - promoted,
        left,
        "S31 supplemental catalog objects"
    );
    Some(out)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;
    fn ids(p: &Plan) -> BTreeSet<Id> {
        p.iter()
            .flat_map(|(k, v)| {
                [(false, v.base_rank()), (true, v.quad)]
                    .into_iter()
                    .filter_map(move |(q, r)| r.map(|_| (k.clone(), q)))
            })
            .collect()
    }
    #[test]
    fn s31_budget() {
        let mut rows = Rows::new();
        for i in 0..256 {
            rows.insert(
                (format!("{i:032x}"), i % 3 != 0),
                Cost {
                    wait: 100_000,
                    sessions: 1,
                    ..Default::default()
                },
            );
        }
        for n in 0..=EXTRA {
            let mut p = Plan::from([(
                format!("{:032x}", 1),
                Choice {
                    base: None,
                    quad: Some(8),
                },
            )]);
            let before = ids(&p);
            let left = fill(&mut p, &rows, n, |k, _| !k.ends_with('2'));
            let got = ids(&p);
            assert!(before.is_subset(&got));
            assert_eq!(got.len() - before.len() + left, n);
            assert_eq!(left, 0);
            assert!(!p.keys().any(|k| k.ends_with('2')));
            assert_eq!(p[&format!("{:032x}", 1)].quad, Some(8));
            if n == 2 {
                assert!(p.contains_key(&format!("{:032x}", 3)));
            }
        }
    }
    #[test]
    fn s31_quad_price() {
        let rows = Rows::from([
            (
                ("a".into(), true),
                Cost {
                    wait: 50000,
                    sessions: 1,
                    ..Default::default()
                },
            ),
            (
                ("b".into(), false),
                Cost {
                    wait: 40000,
                    sessions: 1,
                    ..Default::default()
                },
            ),
        ]);
        let mut p = Plan::new();
        assert_eq!(fill(&mut p, &rows, 1, |_, _| true), 0);
        assert!(!p.contains_key("a") && p.contains_key("b"));
        p.insert(
            "a".into(),
            Choice {
                base: Some(7),
                quad: None,
            },
        );
        assert_eq!(fill(&mut p, &rows, 1, |_, _| true), 0);
        assert_eq!(p["a"].base_rank(), Some(7));
        assert_eq!(p["a"].quad, Some(8));
        assert_eq!(fill(&mut p, &rows, 1, |_, _| true), 1);
    }

    #[test]
    #[ignore = "private CPU fixture"]
    fn s31_catalog() {
        use crate::pipeline::{blobs, created};
        let path = |name: &str| PathBuf::from(std::env::var_os(name).unwrap());
        let dir = path("SANT_S3_FIXTURE");
        assert!(dir.is_absolute() && dir.ends_with("offline-plan"));
        blobs::use_pipeline_cache(dir);
        let list = created::list();
        let containers = created::containers();
        let keys: Vec<_> = list.iter().map(|r| r.key()).collect();
        let read = |name| std::fs::read_to_string(path(name)).unwrap();
        let journal = read("S31_COST");
        let prior = decode(&journal, journal.split_ascii_whitespace().nth(1).unwrap()).unwrap();
        let mut plan = crate::pipeline::make::resident::parse(&read("S31_PLAN")).unwrap();
        let orig = ids(&plan);
        let room = rank(&mut plan, &prior);
        let (expanded, left) = expand(&plan, &prior, room, &list, &keys, &containers);
        for (k, v) in &plan {
            let c = expanded[k];
            if v.base.is_some() {
                assert_eq!(c.base, v.base);
            }
            if v.quad.is_some() {
                assert_eq!(c.quad, v.quad);
            }
        }
        assert_eq!(ids(&expanded).len() - orig.len(), EXTRA - left);
        let mut report = std::fs::File::create(path("S31_SELECTION")).unwrap();
        for (name, p) in [("control", plan), ("refill", expanded)] {
            for (k, q) in ids(&p) {
                let r = p[&k];
                writeln!(
                    report,
                    "{name} {k} {} {}",
                    q as u8,
                    if q {
                        r.quad.unwrap()
                    } else {
                        r.base_rank().unwrap()
                    }
                )
                .unwrap();
            }
        }
        let mut data = std::fs::File::create(path("S31_CATALOG")).unwrap();
        for (k, r) in keys.iter().zip(&list) {
            writeln!(
                data,
                "{k} {} {}",
                r.shaders.iter().all(|(_, h)| containers.contains_key(h)) as u8,
                r.shaders[0].0
            )
            .unwrap();
        }
        println!(
            "S31 catalog={} containers={} prior={} room={} left={}",
            list.len(),
            containers.len(),
            prior.len(),
            room,
            left
        );
        larp_shader::emit::set_host_max_wave(32);
        for k in read("S31_PROGRAMS").split_ascii_whitespace() {
            assert!(hex(k, 16));
            let code = larp_shader::emit::translate(containers[k].as_bytes()).expect("translate");
            std::fs::write(path("S31_DXIL").join(format!("{k}.dxil")), code.dxil).unwrap();
        }
    }
}
