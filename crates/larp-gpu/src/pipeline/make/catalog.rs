//! Sparse catalogue. Offsets are hints into this run's private append-only files.
//! The descriptor digest, title key and *every* container must match before
//! anything is interned. The ordinary builder still derives the actual host key.
use super::{OnceLock, Pending};
use std::{
    collections::HashSet,
    fs::File,
    io::{Read, Seek, SeekFrom},
    path::Path,
};

const LIMIT: usize = 128;
const MAX_FILE: u64 = 128 * 1024;
const MAX_RECORD: usize = 1 << 20;
const MAX_CONTAINER: usize = 8 << 20;
const LOOKUP_BYTES: usize = 64 << 20;

#[derive(Clone)]
pub(super) struct Recipe {
    pub(super) phase: u8,
    pub(super) cost: u32,
    key: String,
    quad: bool,
    offset: u64,
    hash: String,
    parts: Vec<u64>,
}
impl Recipe {
    pub(super) fn identity(&self) -> String {
        if self.quad {
            super::quad_key(&self.key)
        } else {
            self.key.clone()
        }
    }
}
fn parse(s: &str) -> Option<Vec<Recipe>> {
    let (title, rows) = s.split_once('\n')?;
    if title.strip_prefix("SANTCAT1 ")? != blake3::hash(rows.as_bytes()).to_hex().as_str() {
        return None;
    }
    let mut out = Vec::new();
    let mut used = HashSet::new();
    for line in rows.lines() {
        if out.len() >= LIMIT {
            return None;
        }
        let mut f = line.split_ascii_whitespace();
        let phase = f.next()?.parse::<u8>().ok()?;
        let cost = f.next()?.parse::<u32>().ok()?;
        let key = f.next()?;
        let quad = match f.next()? {
            "0" => false,
            "1" => true,
            _ => return None,
        };
        let offset = f.next()?.parse().ok()?;
        let hash = f.next()?;
        let parts = f
            .map(|x| x.parse::<u64>().ok())
            .collect::<Option<Vec<_>>>()?;
        if phase > 3
            || cost == 0
            || key.len() != 32
            || hash.len() != 64
            || !key
                .bytes()
                .chain(hash.bytes())
                .all(|c| c.is_ascii_hexdigit())
            || !(1..=8).contains(&parts.len())
        {
            return None;
        }
        let row = Recipe {
            phase,
            cost,
            key: key.to_owned(),
            quad,
            offset,
            hash: hash.to_owned(),
            parts,
        };
        if !used.insert(row.identity()) {
            return None;
        }
        out.push(row);
    }
    out.sort_by_key(|x| (x.phase, std::cmp::Reverse(x.cost)));
    (!out.is_empty()).then_some(out)
}
pub(super) fn read() -> Vec<Recipe> {
    let Some(path) = std::env::var_os("LARP_PSO_CATALOG") else {
        return vec![];
    };
    let load = || {
        let mut s = String::new();
        File::open(&path)
            .ok()?
            .take(MAX_FILE + 1)
            .read_to_string(&mut s)
            .ok()?;
        if s.len() as u64 > MAX_FILE {
            return None;
        }
        parse(&s)
    };
    let mut selected = load().unwrap_or_else(|| {
        tracing::warn!("PSO catalogue invalid, using live creation policy");
        vec![]
    });
    if super::adaptive::enabled() {
        // Bring expensive late entries forward when a phase has many cheaper
        // records. Weight already includes observed reuse across routes.
        selected
            .sort_by_key(|r| std::cmp::Reverse(u64::from(r.cost) * [5, 4, 3, 2][r.phase as usize]));
    }
    selected
}
struct Index {
    records: File,
    shaders: File,
    remaining: usize,
}
impl Index {
    fn open(dir: &Path) -> Option<Self> {
        let open = |name: &str, tag: &[u8; 8]| {
            let mut f = File::open(dir.join(name)).ok()?;
            let mut magic = [0; 8];
            f.read_exact(&mut magic).ok()?;
            (magic == *tag).then_some(f)
        };
        Some(Self {
            records: open("created-pipelines.bin", b"VICPSOS1")?,
            shaders: open("created-shaders.bin", b"VICPSHD1")?,
            remaining: LOOKUP_BYTES,
        })
    }
    fn record(file: &mut File, at: u64, max: usize, budget: &mut usize) -> Option<Vec<u8>> {
        if at < 8 {
            return None;
        }
        file.seek(SeekFrom::Start(at)).ok()?;
        let mut n = [0; 4];
        file.read_exact(&mut n).ok()?;
        let len = u32::from_le_bytes(n) as usize;
        if len == 0 || len > max {
            return None;
        }
        *budget = budget.checked_sub(len)?;
        let mut bytes = vec![0; len];
        file.read_exact(&mut bytes).ok()?;
        Some(bytes)
    }
    fn resolve(&mut self, row: &Recipe) -> Option<(super::super::created::Listed, Vec<Vec<u8>>)> {
        let body = Self::record(
            &mut self.records,
            row.offset,
            MAX_RECORD,
            &mut self.remaining,
        )?;
        if blake3::hash(&body).to_hex().as_str() != row.hash {
            return None;
        }
        let r = super::super::created::listed(&body)?;
        if r.shaders.len() != row.parts.len()
            || r.key() != row.key
            || (row.quad && r.graphics().is_none())
        {
            return None;
        }
        let mut containers = Vec::new();
        for ((_, expected), &at) in r.shaders.iter().zip(&row.parts) {
            let bytes = Self::record(&mut self.shaders, at, MAX_CONTAINER, &mut self.remaining)?;
            if &blake3::hash(&bytes).to_hex()[..16] != expected {
                return None;
            }
            containers.push(bytes);
        }
        Some((r, containers))
    }
    fn offer(&mut self, row: &Recipe) -> Option<()> {
        let (r, containers) = self.resolve(row)?;
        let shaders = r
            .shaders
            .iter()
            .zip(containers)
            .map(|((stage, _), c)| super::super::shader(stage, &c))
            .collect();
        let base = Pending::new(shaders, r.graphics());
        if base.key() != row.key {
            return None;
        }
        let base = super::shared(base);
        let target = if row.quad {
            super::shared(Pending::quad_of(&base))
        } else {
            base
        };
        if crate::f2::on() {
            crate::f2::emit(
                "catalog",
                format_args!(
                    "key={} phase={} training_ms={}",
                    target.key(),
                    row.phase,
                    row.cost
                ),
            );
        }
        super::ahead::offer(&target);
        Some(())
    }
}

pub(super) fn launch(rows: &'static [Recipe]) {
    if rows.is_empty() {
        return;
    }
    static ONCE: OnceLock<()> = OnceLock::new();
    ONCE.get_or_init(||{
        let result=std::thread::Builder::new().name("sant-pso-index".into()).spawn(move||{
            let Some(dir)=super::super::blobs::dir() else{return};
            // Never initiate device creation or translator setup from the reader.
            while !super::ahead::device_available(){
                if !super::ahead::open(){return}
                std::thread::sleep(std::time::Duration::from_millis(10));
            }
            let began=std::time::Instant::now();
            let Some(mut index)=Index::open(dir) else {tracing::warn!("PSO stores absent, demand remains authoritative");return};
            let mut offered=0;
            for row in rows {
                if !super::ahead::open(){break}
                if index.offer(row).is_some(){offered+=1}else{
                    tracing::warn!(key=%row.key,quad=row.quad,"PSO catalogue stale, skipped recipe");
                }
            }
            tracing::info!(selected=rows.len(),offered,bytes=LOOKUP_BYTES-index.remaining,us=began.elapsed().as_micros() as u64,"PSO sparse catalogue");
        });
        if let Err(e)=result{tracing::warn!(error=%e,"PSO catalogue reader unavailable");}
    });
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn reject_bad_catalogue_and_distinguish_quad() {
        let k = "ca".repeat(16);
        let hash = "ab".repeat(32);
        let body = format!("2 900 {k} 0 8 {hash} 8\n0 123 {k} 1 8 {hash} 8\n");
        let wrap = |s: &str| format!("SANTCAT1 {}\n{s}", blake3::hash(s.as_bytes()).to_hex());
        let data = wrap(&body);
        let rows = parse(&data).unwrap();
        assert!(rows[0].quad && !rows[1].quad);
        assert_ne!(rows[0].identity(), rows[1].identity());
        assert!(parse(&data[..data.len() - 1]).is_none());
        assert!(parse(&wrap(&body.repeat(2))).is_none());
        assert!(parse(&wrap(&body.replace("2 900", "8 900"))).is_none());
    }
    #[test]
    #[ignore = "only validates metadata offsets, no devices, shaders or PSOs"]
    fn validate_index() {
        super::super::super::replay::CATALOG.set(7).unwrap();
        let dir = std::path::PathBuf::from(std::env::var_os("SANT_FIXTURE").unwrap());
        let mut i = Index::open(&dir).unwrap();
        let rows = read();
        assert_eq!(
            rows.len(),
            std::env::var("SANT_EXPECT_RECIPES").map_or(63, |n| n.parse().unwrap())
        );
        for row in &rows {
            assert!(i.resolve(row).is_some(), "{}", row.key);
        }
        let used = LOOKUP_BYTES - i.remaining;
        let mut bad = rows[0].clone();
        bad.parts[0] = u64::MAX;
        assert!(i.resolve(&bad).is_none());
        bad = rows[1].clone();
        bad.offset += 1;
        assert!(i.resolve(&bad).is_none());
        println!(
            "CATALOG_COUNT {} bytes={} quads={}",
            rows.len(),
            used,
            rows.iter().filter(|r| r.quad).count()
        );
    }
}
