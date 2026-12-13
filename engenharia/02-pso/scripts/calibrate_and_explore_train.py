import csv
import math
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path("S:/Sant-VI-dev/engenharia/02-pso/data")
AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
AUDIT31 = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813")
SEED = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")


def load_catalog(path: Path):
    by_key = {}
    rows = []
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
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
            if row["key"] not in by_key:
                by_key[row["key"]] = row
    return rows, by_key


def main():
    cat32, by_key32 = load_catalog(DATA / "catalog_seed_88588.tsv")
    cat31, by_key31 = load_catalog(DATA / "catalog_31.tsv")

    # 1. Calibrate compile/load times from real S3 create logs (B & R1 = cold driver cache; UI2 = warm app blob)
    with open(AUDIT / "cre.csv", encoding="utf-8-sig") as f:
        cre = list(csv.DictReader(f))

    print("=== 1. CALIBRATION OF CREATE TIMES FROM REAL 3.2 LOGS ===")
    # Separate ahead vs demand, cold vs cached, B/R1 (cold driver) vs UI2/UIW/U/I (warm driver)
    for label, pred in [
        ("R1+B ahead (cold driver, cached_us>0 -> blob load)", lambda c: c["n"] in ("R1", "B") and c["ahead"] == "true" and int(c["cached_us"]) > 0),
        ("R1+B ahead (cold driver, cold_us>0 -> cold compile)", lambda c: c["n"] in ("R1", "B") and c["ahead"] == "true" and int(c["cold_us"]) > 0),
        ("UI2 ahead (warm driver, cached_us>0 -> blob load)", lambda c: c["n"] == "UI2" and c["ahead"] == "true" and int(c["cached_us"]) > 0),
        ("UIW+U+I ahead (warm driver, cold_us>0)", lambda c: c["n"] in ("UIW", "U", "I") and c["ahead"] == "true" and int(c["cold_us"]) > 0),
        ("R1+B demand base (cold driver, no blob)", lambda c: c["n"] in ("R1", "B") and c["ahead"] == "false" and c["quad"] == "false" and int(c["cold_us"]) > 0),
        ("R1+B demand quad (cold driver, no blob)", lambda c: c["n"] in ("R1", "B") and c["ahead"] == "false" and c["quad"] == "true" and int(c["cold_us"]) > 0),
        ("R2+UI1+UIW+U+I demand base (warm driver, no blob)", lambda c: c["n"] in ("R2", "UI1", "UIW", "U", "I") and c["ahead"] == "false" and c["quad"] == "false" and int(c["cold_us"]) > 0),
        ("R2+UI1+UIW+U+I demand quad (warm driver, no blob)", lambda c: c["n"] in ("R2", "UI1", "UIW", "U", "I") and c["ahead"] == "false" and c["quad"] == "true" and int(c["cold_us"]) > 0),
    ]:
        vals = [int(c["us"]) / 1000.0 for c in cre if pred(c)]
        if vals:
            vals.sort()
            p50 = vals[len(vals) // 2]
            p90 = vals[int(len(vals) * 0.9)]
            mean = sum(vals) / len(vals)
            print(f"  {label:56s}: n={len(vals):4d} mean={mean:6.1f}ms p50={p50:6.1f}ms p90={p90:6.1f}ms max={vals[-1]:6.1f}ms")

    # 2. Correlation between total_bytes and cold_us on cold demand creates (R1 + B)
    print("\n=== 2. COLD COMPILE TIME vs SHADER BYTES (R1+B DEMAND, NO BLOB) ===")
    buckets = defaultdict(list)
    for c in cre:
        if c["n"] in ("R1", "B") and c["ahead"] == "false" and int(c["cold_us"]) > 0:
            r = by_key32.get(c["base"])
            if not r:
                continue
            kb = r["total_bytes"] // 10000 * 10
            buckets[kb].append((int(c["us"]) / 1000.0, int(c["cold_us"]) / 1000.0, r["total_bytes"]))
    for kb in sorted(buckets):
        vals = [x[0] for x in buckets[kb]]
        print(f"  {kb:2d}-{kb+10:2d} KB: n={len(vals):2d} mean={sum(vals)/len(vals):7.1f}ms p50={st.median(vals):7.1f}ms max={max(vals):7.1f}ms")

    # 3. Explore 3.1 TRAIN SET (B1, B2, CPU) ONLY: what properties distinguish slow misses?
    print("\n=== 3. 3.1 TRAIN SET (B1, B2, CPU) FEATURE ANALYSIS ===")
    drawn31 = set((AUDIT31 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads31 = set((AUDIT31 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    plan31 = {l.split()[0] for l in (AUDIT31 / "resident.s3").read_text(encoding="utf-8").splitlines()[1:] if l.strip()}
    known31 = drawn31 | quads31 | plan31

    # Shape stats on catalog_31
    shape_stats31 = defaultdict(lambda: [0, 0])  # total, known
    for r in by_key31.values():
        if not r["is_compute"] and r["all_present"] and r["shape"]:
            shape_stats31[r["shape"]][0] += 1
            if r["key"] in known31:
                shape_stats31[r["shape"]][1] += 1

    with open(AUDIT31 / "pso-52.csv", encoding="utf-8-sig") as f:
        slow31 = list(csv.DictReader(f))

    print(f"  3.1 known bases={len(known31)}, slow misses={len(slow31)}")
    for sess in ["B1", "B2", "CPU"]:
        rows = [r for r in slow31 if r["session"] == sess]
        print(f"\n  [3.1 TRAIN: {sess}] ({len(rows)} misses)")
        for x in rows:
            b = x["base"]
            q = int(x["quad"])
            ms = int(x["us"]) / 1000.0
            r = by_key31.get(b)
            tot, kn = shape_stats31.get(r["shape"], (0, 0)) if r else (0, 0)
            pct = 100.0 * kn / max(1, tot)
            print(
                f"    {b[:8]} q={q} {ms:6.1f}ms {r['stages']:12s} rts={r['rts']} "
                f"bytes={r['total_bytes']:6d} ts={r['target_set'][:6]} shape_known={kn:3d}/{tot:4d} ({pct:4.1f}%) "
                f"base_known={int(b in known31)}"
            )

    # 4. Check lead time between base demand and quad demand in 3.2 logs (for Mechanism D: runtime quad co-prewarm)
    print("\n=== 4. BASE -> QUAD LEAD TIME IN 3.2 LOGS ===")
    base_times = {}
    quad_events = []
    for c in cre:
        if c["ahead"] == "false":
            t_start = int(c["z"]) - int(c["us"])
            if c["quad"] == "false":
                base_times[(c["n"], c["base"])] = (int(c["frame"]), t_start, int(c["z"]))
            else:
                quad_events.append((c["n"], c["base"], c["key"], int(c["frame"]), t_start, int(c["us"]) / 1000.0))
    same_frame = 0
    later_frame = 0
    base_prior = 0
    for n, b, k, fr, ts, ms in quad_events:
        if (n, b) in base_times:
            b_fr, b_ts, b_z = base_times[(n, b)]
            d_fr = fr - b_fr
            d_ms = (ts - b_z) / 1000.0
            if d_fr == 0:
                same_frame += 1
            else:
                later_frame += 1
            print(f"  {n:3s} base={b[:8]} -> quad={k[:8]} ({ms:6.1f}ms): d_frames={d_fr:4d}, d_wall={d_ms:8.1f}ms")
        else:
            base_prior += 1
    print(f"  Summary: same_frame={same_frame}, later_frame={later_frame}, base_already_known_or_fast={base_prior}")

    # 5. Check how many unseen pipelines exist in active shapes vs bytes thresholds on catalog_seed_88588 (for sizing)
    drawn32 = set((SEED / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads32 = set((SEED / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    plan32 = {l.split()[0] for l in (AUDIT / "resident.s3").read_text(encoding="utf-8").splitlines()[1:] if l.strip()}
    init32 = {l.split()[0] for l in (AUDIT / "inicial.txt").read_text(encoding="utf-8").splitlines()[1:] if l.strip()}
    known32 = drawn32 | quads32 | plan32 | init32

    sh32 = defaultdict(lambda: [0, 0])
    for r in by_key32.values():
        if not r["is_compute"] and r["all_present"] and r["shape"]:
            sh32[r["shape"]][0] += 1
            if r["key"] in known32:
                sh32[r["shape"]][1] += 1

    print("\n=== 5. CATALOG 88,588 ACTIVE-SHAPE x SIZE COUNTS (UNSEEN MESH+PIXEL) ===")
    for min_pct in [0.0, 5.0, 10.0]:
        for min_kb in [15, 20, 25, 30, 35]:
            cnt = 0
            for r in by_key32.values():
                if r["stages"] == "mesh,pixel" and r["all_present"] and r["key"] not in known32 and not r["cull_or_bake"]:
                    tot, kn = sh32[r["shape"]]
                    pct = 100.0 * kn / max(1, tot)
                    if pct >= min_pct and r["total_bytes"] >= min_kb * 1000:
                        cnt += 1
            print(f"  min_shape_known>={min_pct:4.1f}% & bytes>={min_kb:2d}KB: {cnt:5d} unseen mesh+pixel")


if __name__ == "__main__":
    main()
