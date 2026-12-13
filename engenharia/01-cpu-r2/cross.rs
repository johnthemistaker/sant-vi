#[path = "../lab/crates/larp-gpu/src/descriptor/host/slots.rs"]
mod slots;
use std::{
    collections::{BTreeSet, HashSet},
    hint::black_box,
    sync::{Barrier, Mutex},
    time::Instant,
};
const COUNT: usize = 606782;
type Batch = [Vec<(usize, usize, usize)>; 3];
fn load(id: &str) -> (Vec<Batch>, [usize; 3]) {
    let mut out = Vec::<Batch>::new();
    let (mut prev, mut frames, mut pos) = (0, 0, [0; 3]);
    for line in std::fs::read_to_string(format!("../01-cpu/evidence/{id}.txt"))
        .unwrap()
        .lines()
    {
        if line.starts_with('#') {
            frames += 1;
            continue;
        }
        let r: Vec<usize> = line
            .split_whitespace()
            .map(|v| v.parse().unwrap())
            .collect();
        if prev != r[0] {
            out.push(Default::default());
            prev = r[0];
        }
        for (lane, n) in [(0, r[3]), (1 + r[1], r[2])] {
            out.last_mut().unwrap()[lane].push((pos[lane], n, r[5] - r[4]));
            pos[lane] += n;
        }
    }
    assert_eq!(frames, 4);
    (out, pos)
}
#[repr(C, align(32))]
#[derive(Clone, Copy)]
struct Slot([u32; 8]);
struct Store {
    single: src::Made,
    folded: lab::Made,
    members: Mutex<BTreeSet<u32>>,
    changed: Mutex<HashSet<u32>>,
    bits: Mutex<slots::Members>,
    marks: Mutex<slots::Changes>,
}
impl Store {
    fn new() -> Self {
        Self {
            single: src::Made::new(COUNT),
            folded: lab::Made::with_mode(COUNT, true, true),
            members: Default::default(),
            changed: Default::default(),
            bits: Mutex::new(slots::Members::new(COUNT as u32, true)),
            marks: Mutex::new(slots::Changes::new(COUNT as u32, true)),
        }
    }
    fn update<const B: bool>(&self, idx: u32, live: bool) {
        if B {
            let mut set = self.bits.lock().unwrap();
            if set.update(idx, live) {
                self.marks.lock().unwrap().insert(idx);
            }
        } else {
            let mut set = self.members.lock().unwrap();
            if if live {
                set.insert(idx);
                true
            } else {
                set.remove(&idx)
            } {
                self.changed.lock().unwrap().insert(idx);
            }
        }
    }
    fn publish<const F: bool, const B: bool>(&self, idx: u32, live: bool) {
        if F {
            let mut g = self.folded.lock(idx);
            self.update::<B>(idx, live);
            let x = g.get();
            g.set(black_box(x.wrapping_add(1)));
        } else {
            let mut g = self.single.lock(idx);
            self.update::<B>(idx, live);
            let x = g.get();
            g.set(black_box(x.wrapping_add(1)));
        }
    }
    fn drain<const B: bool>(&self) -> Vec<u32> {
        let mut v = if B {
            self.marks.lock().unwrap().take().0
        } else {
            let mut s = self.changed.lock().unwrap();
            std::mem::take(&mut *s).into_iter().collect()
        };
        v.sort_unstable();
        v
    }
}
fn idx(lane: usize, ordinal: usize, cards: [usize; 3], stride: usize) -> u32 {
    (lane * 196608 + ordinal % cards[lane] * stride) as u32
}
struct Scene<'a> {
    b: &'a [Batch],
    base: usize,
    workers: usize,
    cards: [usize; 3],
    stride: usize,
    div: [usize; 3],
}
impl Scene<'_> {
    fn trial<const F: bool, const B: bool>(&self, s: &Store) -> (f64, Vec<Vec<u32>>) {
        let gate = Barrier::new(self.workers);
        let task = |t: usize| {
            let mut result = Vec::with_capacity(self.b.len());
            gate.wait();
            let start = Instant::now();
            for batch in self.b {
                for (lane, ops) in batch.iter().enumerate() {
                    if self.workers > 1 && lane != t {
                        continue;
                    }
                    let step = self.div[lane];
                    for &(i, n, us) in ops {
                        let mut v = black_box(i as u64);
                        for _ in 0..us.min(500) * 3 {
                            v = v.wrapping_mul(0x9e3779b97f4a7c15).rotate_left(13)
                        }
                        black_box(v);
                        for k in i..i + n {
                            // Record traffic is invariant across the publication matrix. Only the
                            // producer touches its partition. No readers of concurrently written data.
                            let p = self.base + (lane * 16384 + (k & 16383)) * 32;
                            if lane == 0 {
                                let _guard = record::writing(p as u64);
                                unsafe { (p as *mut Slot).write_volatile(Slot([k as u32; 8])) }
                            } else {
                                assert_eq!(record::read_record::<8>(p as u64), [17; 8]);
                            }
                            if k % step == 0 {
                                let ord = k / step;
                                s.publish::<F, B>(
                                    idx(lane, ord, self.cards, self.stride),
                                    ord % 11 != 0,
                                );
                            }
                        }
                    }
                }
                gate.wait();
                if t == 0 {
                    result.push(s.drain::<B>());
                }
                gate.wait();
            }
            (start.elapsed().as_nanos() as f64 / 4000., result)
        };
        std::thread::scope(|scope| {
            for t in 1..self.workers {
                let f = &task;
                scope.spawn(move || f(t));
            }
            task(0)
        })
    }
}
#[link(name = "kernel32")]
unsafe extern "system" {
    fn GetCurrentProcess() -> isize;
    fn GetPriorityClass(proc: isize) -> u32;
    fn K32GetProcessMemoryInfo(proc: isize, buf: *mut u8, size: u32) -> i32;
}
fn main() {
    assert_eq!(unsafe { GetPriorityClass(GetCurrentProcess()) }, 0x40);
    if let Some(opt) = std::env::args().nth(1) {
        let base = src::Made::new(128);
        let extra = lab::Made::new(128);
        let _lock = base.lock(0);
        let _other = extra.lock(0);
        assert!(base.try_lock(0).is_none() && extra.try_lock(0).is_none());
        assert_eq!(
            base.try_lock(1).is_some(),
            matches!(opt.as_str(), "1" | "on")
        );
        assert!(base.try_lock(64).is_none());
        assert_eq!(extra.try_lock(64).is_some(), opt == "fold64");
        assert_eq!(
            extra.try_lock(1).is_some(),
            matches!(opt.as_str(), "1" | "on" | "fold64")
        );
        println!("flags {opt} ok");
        return;
    }
    let mut mem = vec![Slot([17; 8]); 49152];
    let base = mem.as_mut_ptr() as usize;
    println!(
        "session,workers,stride,unique,ratio,variant,pair,order,updates,distinct_drain,a_us,b_us"
    );
    for id in ["s3-diag", "s3-rua"] {
        let (b, pos) = load(id);
        for workers in [1, 3] {
            for cards in [[32, 8, 8], [1024, 1024, 1024]] {
                for ratio in [32, 128] {
                    for stride in [1, 64] {
                        let div = [ratio / 4, ratio, ratio];
                        let counts: [usize; 3] = std::array::from_fn(|l| pos[l].div_ceil(div[l]));
                        let updates = counts.iter().sum::<usize>();
                        let keys: HashSet<_> = (0..3)
                            .flat_map(|l| (0..counts[l]).map(move |j| idx(l, j, cards, stride)))
                            .collect();
                        let unique = keys.len();
                        assert_eq!(unique, cards.iter().sum::<usize>());
                        assert!(keys.iter().all(|&v| v < COUNT as u32));
                        let scene = Scene {
                            b: &b,
                            base,
                            workers,
                            cards,
                            stride,
                            div,
                        };
                        let a = Store::new();
                        let test = Store::new();
                        // Warm to a fixed-point membership set. Compare every drain, not just the last state.
                        let warm = scene.trial::<false, false>(&a);
                        assert_eq!(warm.1, scene.trial::<false, true>(&test).1);
                        let oracle = scene.trial::<false, false>(&a).1;
                        let distinct: usize = oracle.iter().map(Vec::len).sum();
                        for j in 0..=16 {
                            for ix in 0..4 {
                                let v = (ix + j / 2) % 4;
                                let f = || scene.trial::<false, false>(&a);
                                let g = || match v {
                                    0 => f(),
                                    1 => scene.trial::<false, true>(&test),
                                    2 => scene.trial::<true, false>(&a),
                                    _ => scene.trial::<true, true>(&test),
                                };
                                let order = (j + v) % 2;
                                let (x, y) = if order == 0 {
                                    (f(), g())
                                } else {
                                    let y = g();
                                    (f(), y)
                                };
                                assert_eq!(x.1, oracle);
                                assert_eq!(y.1, oracle);
                                assert!(
                                    test.bits.lock().unwrap().snapshot().into_iter().eq(a
                                        .members
                                        .lock()
                                        .unwrap()
                                        .iter()
                                        .copied())
                                );
                                if j > 0 {
                                    println!(
                                        "{id},{workers},{stride},{unique},{ratio},{},{j},{order},{updates},{distinct},{},{}",
                                        ["AA", "bits", "fold", "both"][v],
                                        x.0,
                                        y.0
                                    );
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    let mut c = [0u64; 10];
    unsafe {
        assert_ne!(
            K32GetProcessMemoryInfo(GetCurrentProcess(), c.as_mut_ptr().cast(), 80),
            0
        );
    }
    eprintln!(
        "peakWorkingSet={} peakPagefile={} private={}",
        c[1], c[8], c[9]
    );
}
