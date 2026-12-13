import csv
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path("S:/Sant-VI-dev/engenharia/02-pso/data")
AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
AUDIT31 = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813")
SEED = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
FOUR_KEYS = [
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
]


def load_catalog(path: Path):
    rows = []
    with open(path, encoding="utf-8") as f:
        r = csv.DictReader(f, delimiter="\t")
        for row in r:
            row["idx"] = int(row["idx"])
            row["total_bytes"] = int(row["total_bytes"])
            row["mesh_bytes"] = int(row["mesh_bytes"])
            row["pixel_bytes"] = int(row["pixel_bytes"])
            row["all_present"] = row["all_present"] == "1"
            row["is_compute"] = row["is_compute"] == "1"
            row["is_depth_geom"] = row["is_depth_geom"] == "1"
            row["rts"] = int(row["rts"])
            row["cull_or_bake"] = row["cull_or_bake"] == "1"
            rows.append(row)
    return rows


def load_pairs(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    out = {}
    for l in lines:
        if not l.strip():
            continue
        p = l.split()
        out[(p[0], int(p[1]))] = p
    return out


def simulate_frontier_640(rows, known_bases):
    # Exact replica of frontier.rs::select + choose
    seen = set()
    programs = set()
    entries = []
    for row in rows:
        if not row["stages"] or row["is_compute"] or not row["all_present"] or not row["shape"]:
            continue
        k = row["key"]
        if k in seen:
            continue
        seen.add(k)
        prog = (row["stages"], row["hashes"])
        first = prog not in programs
        programs.add(prog)
        entries.append((row["idx"], k, row["shape"], first, k in known_bases, row))

    groups = defaultdict(lambda: [0, 0, 0])  # firsts, total, known
    for idx, k, sh, first, known, _ in entries:
        g = groups[sh]
        g[1] += 1
        g[0] += int(first)
        g[2] += int(known)

    seeds = []
    wide = []
    for idx, k, sh, first, known, row in entries:
        if known or not first:
            continue
        firsts, total, gknown = groups[sh]
        if total == 1:
            seeds.append((k, idx, row))
        elif firsts >= 256 and gknown * 32 < total:
            wide.append((gknown * 4096 // total, -firsts, k, idx, row))
    seeds.sort(key=lambda x: (x[0], x[1]))
    wide.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
    picked = [x[2] for x in seeds[: 640 // 8]] + [x[4] for x in wide]
    return picked[:640], groups


def main():
    cat = load_catalog(DATA / "catalog_seed_88588.tsv")
    by_key = {}
    by_shaders = defaultdict(list)
    by_hash = defaultdict(list)
    for r in cat:
        if r["key"] not in by_key:
            by_key[r["key"]] = r
        by_shaders[(r["stages"], r["hashes"])].append(r)
        for st, h in zip(r["stages"].split(","), r["hashes"].split(",")):
            if st and h:
                by_hash[(st, h)].append(r)

    static = load_pairs(AUDIT / "resident.s3")
    prior = load_pairs(AUDIT / "inicial.txt")
    drawn_seed = set((SEED / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads_seed = set((SEED / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())

    known_bases = {k for k, _ in static} | {k for k, _ in prior} | drawn_seed | quads_seed
    known_quads = {k for k, q in static if q == 1} | {k for k, q in prior if q == 1} | quads_seed
    print(f"Catalog unique keys: {len(by_key)} / {len(cat)} rows")
    print(f"Known bases (plan|init|drawn|quads): {len(known_bases)}, known quads: {len(known_quads)}")

    # 1. Check REFILL math: how many prior (s3-cost) entries are truly NOT in plan AND NOT in native drawn/quads?
    static_bases = {k for k, _ in static}
    static_quads = {k for k, q in static if q == 1}
    prior_not_in_static = [
        (k, q, p) for (k, q), p in prior.items()
        if (q == 0 and k not in static_bases) or (q == 1 and k not in static_quads)
    ]
    prior_not_in_static_or_native = [
        (k, q, p) for (k, q, p) in prior_not_in_static
        if (q == 0 and k not in drawn_seed and k not in quads_seed)
        or (q == 1 and k not in quads_seed)
    ]
    print(
        f"\n=== 1. REFILL / JOURNAL AUDIT ===\n"
        f"  prior total={len(prior)}, not in static={len(prior_not_in_static)}, "
        f"truly new (not in static OR drawn/quads)={len(prior_not_in_static_or_native)}"
    )
    # Check score >= 200_000 in prior_not_in_static_or_native
    def score(p):
        c, d, w, s = int(p[2]), int(p[3]), int(p[4]), int(p[5])
        return max(w, d, c) * (4 + min(s, 4))
    elig_new = [(k, q, score(p)) for k, q, p in prior_not_in_static_or_native if score(p) >= 200_000]
    print(f"  truly new with score >= 200_000: {len(elig_new)}")

    # 2. Simulate exact FRONTIER 640 on SEED 88588 catalog
    f640, groups = simulate_frontier_640(cat, known_bases)
    f640_keys = {r["key"] for r in f640}
    print(f"\n=== 2. EXACT FRONTIER 640 ON SEED 88588 ===")
    print(f"  Selected count: {len(f640)}, stage breakdown: {Counter(r['stages'] for r in f640)}")
    print(f"  RTS breakdown: {Counter(r['rts'] for r in f640)}")

    # Check how many of ALL demand waits / creates across all 8 sessions of 3.2 hit FRONTIER 640!
    with open(AUDIT / "cre.csv", encoding="utf-8-sig") as f:
        cre = list(csv.DictReader(f))
    with open(AUDIT / "ps.csv", encoding="utf-8-sig") as f:
        ps = list(csv.DictReader(f))
    dem_bases_32 = {c["base"] for c in cre if c["ahead"] == "false"}
    dem_keys_32 = {c["key"] for c in cre if c["ahead"] == "false"}
    wait_keys_32 = {w["key"] for w in ps if w["key"]}
    print(f"  FRONTIER 640 hits in 3.2 demand creates (bases): {len(f640_keys & dem_bases_32)} / {len(dem_bases_32)}")
    print(f"  FRONTIER 640 hits in 3.2 ALL S3 wait keys:       {len(f640_keys & wait_keys_32)} / {len(wait_keys_32)}")
    if f640_keys & (dem_bases_32 | wait_keys_32):
        print(f"  Matched keys: {f640_keys & (dem_bases_32 | wait_keys_32)}")

    # 3. Inspect the 4 recurring monster keys & their siblings & shapes & shader sizes!
    print("\n=== 3. FOUR MONSTER KEYS EXACT CATALOG ANATOMY ===")
    for fk in FOUR_KEYS:
        r = by_key.get(fk)
        if not r:
            print(f"  {fk}: NOT FOUND IN CATALOG BY KEY!")
            continue
        sh = r["shape"]
        firsts, total, gknown = groups[sh]
        sibs = by_shaders[(r["stages"], r["hashes"])]
        sib_known = [s["key"] in known_bases for s in sibs]
        print(
            f"  {fk[:8]} idx={r['idx']:5d} bytes={r['total_bytes']:6d} (m={r['mesh_bytes']:5d}, p={r['pixel_bytes']:6d}) "
            f"rts={r['rts']} depth={int(r['is_depth_geom'])} ts={r['target_set'][:8]} "
            f"shape={sh[:8]} (tot={total}, firsts={firsts}, known={gknown} [{100*gknown/max(1,total):.1f}%]) "
            f"sibs={len(sibs)} sib_known={sib_known}"
        )

    # 4. Inspect ALL 34 slow keys (3.2) AND ALL 52 slow keys (3.1): shader byte size percentiles & shape stats!
    with open(AUDIT / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow32 = list(csv.DictReader(f))
    with open(AUDIT31 / "pso-52.csv", encoding="utf-8-sig") as f:
        slow31 = list(csv.DictReader(f))

    # Distribution of total_bytes among ALL unseen mesh+pixel graphics_depth pipelines in SEED
    unseen_mp = [
        r for r in by_key.values()
        if r["stages"] == "mesh,pixel" and r["all_present"] and r["key"] not in known_bases
    ]
    unseen_mp_sizes = sorted(r["total_bytes"] for r in unseen_mp)
    print(f"\n=== 4. UNSEEN MESH+PIXEL CATALOG SIZE DISTRIBUTION (n={len(unseen_mp)}) ===")
    for p in [50, 75, 90, 95, 98, 99, 99.5, 100]:
        idx = min(len(unseen_mp_sizes) - 1, int(len(unseen_mp_sizes) * p / 100))
        print(f"  p{p:4.1f}: {unseen_mp_sizes[idx]:7d} bytes")
    for thresh in [50000, 100000, 150000, 200000, 250000, 300000, 400000]:
        cnt = sum(1 for x in unseen_mp_sizes if x >= thresh)
        print(f"  >= {thresh:6d} bytes: {cnt:5d} unseen mesh+pixel PSOs")

    print("\n=== 5. SLOW 3.2 BASES (UNIQUE) WITH EXACT CATALOG METADATA ===")
    seen32 = {}
    for row in slow32:
        b = row["base"]
        us = int(row["us"])
        q = row["quad"] == "true"
        if (b, q) not in seen32 or us > seen32[(b, q)]:
            seen32[(b, q)] = us
    for (b, q), us in sorted(seen32.items(), key=lambda kv: -kv[1]):
        r = by_key.get(b)
        if not r:
            print(f"  base={b[:8]} q={int(q)} us={us/1000:6.1f}ms NOT_IN_BY_KEY")
            continue
        sh = r["shape"]
        firsts, total, gknown = groups.get(sh, (0, 0, 0))
        m_hash = [h for st, h in zip(r["stages"].split(","), r["hashes"].split(",")) if st == "mesh"]
        p_hash = [h for st, h in zip(r["stages"].split(","), r["hashes"].split(",")) if st == "pixel"]
        m_known = sum(1 for x in by_hash[("mesh", m_hash[0])] if x["key"] in known_bases) if m_hash else 0
        p_known = sum(1 for x in by_hash[("pixel", p_hash[0])] if x["key"] in known_bases) if p_hash else 0
        sibs = by_shaders[(r["stages"], r["hashes"])]
        sib_k = sum(1 for s in sibs if s["key"] in known_bases)
        print(
            f"  base={b[:8]} q={int(q)} {us/1000:6.1f}ms {r['stages']:10s} rts={r['rts']} "
            f"bytes={r['total_bytes']:6d}(m={r['mesh_bytes']:5d},p={r['pixel_bytes']:6d}) "
            f"ts={r['target_set'][:6]} sh={sh[:6]}({gknown}/{total}) "
            f"known_base={int(b in known_bases)} sib_k={sib_k}/{len(sibs)} m_k={m_known} p_k={p_known}"
        )

    print("\n=== 6. QUAD TARGET SETS ANALYSIS (KNOWN BASES WITHOUT QUAD) ===")
    quad_target_sets = Counter()
    for bk in known_quads:
        if bk in by_key:
            quad_target_sets[by_key[bk]["target_set"]] += 1
    print(f"  Target sets of known quads ({len(known_quads)} quads across {len(quad_target_sets)} target sets):")
    for ts, cnt in quad_target_sets.most_common(10):
        known_in_ts = [k for k in known_bases if k in by_key and not by_key[k]["is_compute"] and by_key[k]["target_set"] == ts]
        missing_q = [k for k in known_in_ts if k not in known_quads]
        # How many of 3.2 quad_BASE_KNOWN misses are in this target_set?
        q_hits = [b for (b, q) in seen32 if q and b in known_bases and b in by_key and by_key[b]["target_set"] == ts]
        print(
            f"    ts={ts[:8]}: known_quads={cnt:3d}, known_bases_in_ts={len(known_in_ts):4d}, "
            f"known_bases_missing_quad={len(missing_q):4d}, 3.2_slow_quad_base_known_hits={len(q_hits)}"
        )

    # Also check target_sets of ALL 3.1 slow misses (pso-52.csv) for train comparison!
    print("\n=== 7. SLOW 3.1 (TRAIN SET: B1, B2, CPU) SUMMARY ===")
    cat31 = load_catalog(DATA / "catalog_31.tsv")
    by_key31 = {r["key"]: r for r in cat31}
    sizes31 = []
    q_in_31 = 0
    for row in slow31:
        b = row["base"]
        q = int(row["quad"])
        q_in_31 += q
        r = by_key31.get(b)
        if r:
            sizes31.append((int(row["us"]) / 1000.0, r["total_bytes"], r["stages"], r["rts"], q, row["session"], b[:8]))
    sizes31.sort(reverse=True)
    print(f"  3.1 slow rows matched in catalog_31: {len(sizes31)}/{len(slow31)} (quads={q_in_31})")
    for item in sizes31[:15]:
        print(f"    {item[5]:3s} {item[6]} q={item[4]} {item[0]:6.1f}ms bytes={item[1]:6d} {item[2]:12s} rts={item[3]}")


if __name__ == "__main__":
    main()
