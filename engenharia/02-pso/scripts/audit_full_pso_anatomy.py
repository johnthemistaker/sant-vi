import csv
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
SEED = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
OFFLINE = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
RUNS = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
FOUR_KEYS = {
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
}
ANSI = re.compile(r"\x1b\[[0-9;]*m")
STAGES = ["vertex", "pixel", "domain", "hull", "geometry", "compute", "amplification", "mesh"]


def merged(intervals):
    out = []
    for a, b in sorted(intervals):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def union_ms(intervals):
    return sum(b - a for a, b in merged(intervals)) / 1000.0


def load_pairs(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    return {(l.split()[0], int(l.split()[1])) for l in lines if l.strip()}


def main():
    static = load_pairs(AUDIT / "resident.s3")
    prior = load_pairs(AUDIT / "inicial.txt")
    static_bases = {k for k, _ in static}
    prior_bases = {k for k, _ in prior}
    drawn_seed = set((SEED / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads_seed = set((SEED / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())

    with open(AUDIT / "cre.csv", encoding="utf-8-sig") as f:
        cre = list(csv.DictReader(f))
    with open(AUDIT / "ps.csv", encoding="utf-8-sig") as f:
        ps = list(csv.DictReader(f))
    with open(AUDIT / "blocks.csv", encoding="utf-8-sig") as f:
        blocks = list(csv.DictReader(f))
    with open(AUDIT / "blocos.csv", encoding="utf-8-sig") as f:
        blocos = list(csv.DictReader(f))

    # Map primary blocks per run
    primary_spans = defaultdict(list)
    for b in blocos:
        if b["primary"] == "True":
            primary_spans[b["n"]].append((int(b["start"]), int(b["end"])))

    def in_primary(n, t, z):
        return any(a < z and t < b for a, b in primary_spans[n])

    # Build key -> (base, quad) map from ALL cre.csv rows
    key_meta = {}
    for c in cre:
        key_meta[c["key"]] = (c["base"], c["quad"] == "true", c["compute"] == "true")

    print("=== 1. ALL DEMAND S3 CREATE EVENTS IN PRIMARY WINDOW (ALL US >= 20ms, NOT JUST >100ms) ===")
    cat_stats = defaultdict(lambda: [0, 0.0, 0.0, 0.0])  # count, sum_us, sum_cold, sum_trans
    for n in RUNS:
        dem = [
            c for c in cre
            if c["n"] == n and c["ahead"] == "false" and in_primary(n, int(c["z"]) - int(c["us"]), int(c["z"]))
        ]
        # Classify each demand create
        for c in dem:
            k, b, q = c["key"], c["base"], c["quad"] == "true"
            us = int(c["us"]) / 1000.0
            cold = int(c["cold_us"]) / 1000.0
            cached = int(c["cached_us"]) / 1000.0
            trans = max(0.0, us - cold - cached)
            if not q:
                if (b, 0) in static or (b, 0) in prior or b in drawn_seed:
                    cat = "base_KNOWN"
                else:
                    cat = "base_UNSEEN"
            else:
                if (b, 1) in static or (b, 1) in prior or b in quads_seed:
                    cat = "quad_EXACT_KNOWN"
                elif (b, 0) in static or (b, 0) in prior or b in drawn_seed:
                    cat = "quad_BASE_KNOWN"
                else:
                    cat = "quad_BASE_UNSEEN"
            st = cat_stats[cat]
            st[0] += 1
            st[1] += us
            st[2] += cold
            st[3] += trans

    for cat, (cnt, tot, cold, trans) in sorted(cat_stats.items()):
        print(f"  {cat:20s}: count={cnt:3d} total={tot:8.1f}ms cold={cold:8.1f}ms cpu_overhead(us-cold-cached)={trans:7.1f}ms")

    print("\n=== 2. ALL S3 WAIT EVENTS IN PRIMARY WINDOW: UNION vs SUM, BY CATEGORY ===")
    for n in RUNS:
        ws = [
            w for w in ps
            if w["n"] == n and w["key"] and in_primary(n, float(w["t"]), float(w["z"]))
        ]
        all_iv = [(float(w["t"]), float(w["z"])) for w in ws]
        by_cat = defaultdict(list)
        unknown_meta = 0
        for w in ws:
            k = w["key"]
            iv = (float(w["t"]), float(w["z"]))
            if k in key_meta:
                b, q, comp = key_meta[k]
                if not q:
                    if (b, 0) in static or (b, 0) in prior or b in drawn_seed:
                        cat = "base_KNOWN"
                    else:
                        cat = "base_UNSEEN"
                else:
                    if (b, 1) in static or (b, 1) in prior or b in quads_seed:
                        cat = "quad_EXACT_KNOWN"
                    elif (b, 0) in static or (b, 0) in prior or b in drawn_seed:
                        cat = "quad_BASE_KNOWN"
                    else:
                        cat = "quad_BASE_UNSEEN"
            else:
                # Was fast (<20ms create) so didn't log S3 create! Check if key itself is in static/prior/drawn
                unknown_meta += 1
                if (k, 0) in static or (k, 0) in prior or k in drawn_seed:
                    cat = "fast_KNOWN"
                else:
                    cat = "fast_UNSEEN_OR_QUAD"
            by_cat[cat].append(iv)

        sum_ms = sum((b - a) / 1000.0 for a, b in all_iv)
        u_ms = union_ms(all_iv)
        parts = " | ".join(f"{c}:{union_ms(v):.0f}ms({len(v)})" for c, v in sorted(by_cat.items()))
        print(f"  {n:3s}: waits={len(ws):2d} sum={sum_ms:7.1f}ms union={u_ms:7.1f}ms | {parts}")

    print("\n=== 3. CHECK BLOB REJECTIONS & CACHED_US ACROSS ALL 9,726 S3 CREATE LINES ===")
    rej = [c for c in cre if int(c["rejected"]) > 0]
    dem_all = [c for c in cre if c["ahead"] == "false"]
    ahead_all = [c for c in cre if c["ahead"] == "true"]
    print(f"  Total S3 create lines: {len(cre)} (ahead={len(ahead_all)}, demand={len(dem_all)}, rejected={len(rej)})")
    print(f"  Ahead:  cached>0: {sum(1 for c in ahead_all if int(c['cached_us'])>0)}, cold>0: {sum(1 for c in ahead_all if int(c['cold_us'])>0)}")
    print(f"  Demand: cached>0: {sum(1 for c in dem_all if int(c['cached_us'])>0)}, cold>0: {sum(1 for c in dem_all if int(c['cold_us'])>0)}")
    print("  Demand creates WITH cached_us > 0 (had app blob on disk, why weren't they preloaded?):")
    for c in dem_all:
        if int(c["cached_us"]) > 0:
            k, b, q = c["key"], c["base"], int(c["quad"] == "true")
            print(
                f"    {c['n']:3s} f={c['frame']:5s} q={q} us={int(c['us'])/1000:5.1f}ms "
                f"cached={int(c['cached_us'])/1000:5.1f}ms cold={int(c['cold_us'])/1000:5.1f}ms "
                f"key={k[:8]} base={b[:8]} in_plan={(b,q) in static} in_init={(b,q) in prior} b_drawn={b in drawn_seed}"
            )

    print("\n=== 4. CHECK PIN_CACHE & DRIVER CACHE & TRANSLATION OVERHEAD ON DEMAND CREATES ===")
    # Group demand creates by (quad, cold_us > 100ms) and compute overhead = us - cold_us - cached_us
    for q_val in ["false", "true"]:
        rows = [c for c in dem_all if c["quad"] == q_val]
        ov = sorted((int(c["us"]) - int(c["cold_us"]) - int(c["cached_us"])) / 1000.0 for c in rows)
        if ov:
            print(
                f"  quad={q_val:5s}: n={len(ov):3d} overhead(us-cold-cached) "
                f"min={ov[0]:.1f}ms p50={ov[len(ov)//2]:.1f}ms p90={ov[int(len(ov)*0.9)]:.1f}ms max={ov[-1]:.1f}ms"
            )

    print("\n=== 5. CHECK IF ANY OF THE 4 MONSTER KEYS APPEAR IN UI2 JOURNAL OR DRAWN ===")
    c04_dir = Path("C:/Sant-VI-dev/experimentos-32/perfis/04/cache/pipelines")
    if c04_dir.exists():
        d04 = set((c04_dir / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
        q04 = set((c04_dir / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
        for fk in sorted(FOUR_KEYS):
            print(f"  {fk}: in_seed_drawn={fk in drawn_seed}, in_p04_drawn={fk in d04}, in_p04_quads={fk in q04}")

    print("\n=== 6. CHECK ALL 88,588 CATALOG RECORDS COMPOSITION (STAGES & BATCHES) ===")
    data = (SEED / "created-pipelines.bin").read_bytes()
    pos = 8
    stage_combos = Counter()
    mesh_count = 0
    total_recs = 0
    while pos + 4 <= len(data):
        rlen = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if pos + rlen > len(data):
            break
        body = data[pos : pos + rlen]
        pos += rlen
        cnt = body[0]
        off = 1
        sts = []
        for _ in range(cnt):
            sts.append(STAGES[body[off]])
            off += 9
        stage_combos[tuple(sts)] += 1
        if "mesh" in sts:
            mesh_count += 1
        total_recs += 1
    print(f"  Total catalog records: {total_recs}, with mesh stage: {mesh_count}")
    for combo, cnt in stage_combos.most_common():
        print(f"    {' + '.join(combo):35s}: {cnt:6d}")


if __name__ == "__main__":
    main()
