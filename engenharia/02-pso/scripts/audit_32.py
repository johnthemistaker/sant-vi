import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
BACKUP = Path("S:/Sant-VI-dev/variantes-5c6e86d/backup/partida/cache/pipelines")
OFFLINE = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
RUNS = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
FOUR_KEYS = [
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
]


def load_pairs(path: Path):
    lines = path.read_text(encoding="utf-8").splitlines()[1:]
    out = {}
    for idx, line in enumerate(lines):
        if not line.strip():
            continue
        parts = line.split()
        out[(parts[0], int(parts[1]))] = (idx, parts)
    return out


def main():
    print("=== 1. BACKUP PIPELINES INVENTORY ===")
    for p in sorted(BACKUP.iterdir()):
        if p.is_file():
            print(f"  {p.name:48s} {p.stat().st_size:>12d}")
        else:
            cnt = sum(1 for _ in p.iterdir())
            print(f"  {p.name:48s} DIR ({cnt} entries)")

    drawn_bk = set((BACKUP / "drawn-pipelines.txt").read_text().splitlines()) if (BACKUP / "drawn-pipelines.txt").exists() else set()
    quads_bk = set((BACKUP / "quad-pipelines.txt").read_text().splitlines()) if (BACKUP / "quad-pipelines.txt").exists() else set()
    drawn_off = set((OFFLINE / "drawn-pipelines.txt").read_text().splitlines()) if (OFFLINE / "drawn-pipelines.txt").exists() else set()
    quads_off = set((OFFLINE / "quad-pipelines.txt").read_text().splitlines()) if (OFFLINE / "quad-pipelines.txt").exists() else set()
    print(f"backup:  drawn={len(drawn_bk)} quads={len(quads_bk)}")
    print(f"offline: drawn={len(drawn_off)} quads={len(quads_off)}")

    prior = load_pairs(AUDIT / "inicial.txt")
    static = load_pairs(AUDIT / "resident.s3")
    prior_bases = {k for k, _ in prior}
    static_bases = {k for k, _ in static}
    print(f"inicial.txt: {len(prior)} pairs ({len(prior_bases)} unique bases, {sum(1 for _,q in prior if q==1)} quads)")
    print(f"resident.s3: {len(static)} pairs ({len(static_bases)} unique bases, {sum(1 for _,q in static if q==1)} quads)")

    # Check offline-plan frontier selections
    frontier_sel = {}
    for r in [0, 1, 2]:
        p = OFFLINE / f"selected-{r}-640.txt"
        if p.exists():
            frontier_sel[r] = {l.split()[0] for l in p.read_text().splitlines() if l.strip()}

    print("\n=== 2. SLOW-PSOS.CSV (57 ROWS) KEY & MEMBERSHIP AUDIT ===")
    with open(AUDIT / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow = list(csv.DictReader(f))

    c = Counter()
    for r in slow:
        k, b, q = r["key"], r["base"], int(r["quad"] == "true")
        c["total"] += 1
        c["quad"] += q
        c["base_only"] += (1 - q)
        c["in_plan_exact"] += int((b, q) in static)
        c["in_plan_base"] += int(b in static_bases)
        c["in_init_exact"] += int((b, q) in prior)
        c["in_init_base"] += int(b in prior_bases)
        c["key_in_drawn_bk"] += int(k in drawn_bk)
        c["base_in_drawn_bk"] += int(b in drawn_bk)
        c["base_in_quads_bk"] += int(b in quads_bk)
        c["base_in_frontier_r0"] += int(b in frontier_sel.get(0, set()))
        c["base_in_frontier_r1"] += int(b in frontier_sel.get(1, set()))
        c["base_in_frontier_r2"] += int(b in frontier_sel.get(2, set()))
    for k, v in sorted(c.items()):
        print(f"  {k:24s}: {v}")

    print("\n  Detailed slow-psos rows with ANY base/drawn/quad/frontier match:")
    for r in slow:
        k, b, q = r["key"], r["base"], int(r["quad"] == "true")
        flags = []
        if (b, q) in static:
            flags.append("PLAN_EX")
        elif b in static_bases:
            flags.append("PLAN_BASE_ONLY")
        if (b, q) in prior:
            flags.append("INIT_EX")
        elif b in prior_bases:
            flags.append("INIT_BASE_ONLY")
        if k in drawn_bk:
            flags.append("K_DRAWN_BK")
        if b in drawn_bk:
            flags.append("B_DRAWN_BK")
        if b in quads_bk:
            flags.append("B_QUAD_BK")
        for rnd, sset in frontier_sel.items():
            if b in sset:
                flags.append(f"FRONTIER_R{rnd}")
        print(
            f"  {r['n']:3s} f={int(r['frame']):5d} q={q} us={int(r['us'])/1000:7.1f}ms "
            f"cold={int(r['cold_us'])/1000:7.1f}ms key={k[:8]} base={b[:8]} | {' '.join(flags) or 'NONE'}"
        )

    print("\n=== 3. STARTUP & PIPELINE SUMMARY LINES PER SESSION ===")
    patterns = [
        "Sant-VI 3:",
        "S31 ",
        "S32 ",
        "host pipeline workers",
        "pipelines: every queued",
        "pipelines: the title's render phases",
        "pipelines: graphics_no_depth",
        "pipelines: RAM headroom",
        "host pipelines: all made",
        "pipeline cache:",
        "shader cache:",
        "S3: invalid",
        "S3: bounded",
        "warm manifest",
        "DLSS: feature made",
    ]
    for n in RUNS:
        print(f"\n--- {n} ---")
        err = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(err, 1):
            if any(pat in line for pat in patterns):
                print(f"  L{idx:5d}: {line[:220]}")

    print("\n=== 4. FOUR RECURRING KEYS ACROSS ALL 8 SESSIONS ===")
    for n in RUNS:
        err = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        hits = []
        for idx, line in enumerate(err, 1):
            if any(k in line for k in FOUR_KEYS):
                hits.append((idx, line))
        print(f"\n--- {n}: {len(hits)} log lines matching the 4 keys ---")
        for idx, line in hits:
            print(f"  L{idx:5d}: {line[:240]}")

    print("\n=== 5. ALL CREATIONS & WAITS IN R1 (frame 6436) AND B (frame 9839) ===")
    for n, target_frame in [("R1", 6436), ("B", 9839)]:
        print(f"\n--- {n} around frame {target_frame} ---")
        err = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, line in enumerate(err, 1):
            if f"frame={target_frame}" in line or (
                n == "R1" and 3585 <= idx <= 3620
            ) or (
                n == "B" and 3945 <= idx <= 3980
            ):
                print(f"  L{idx:5d}: {line[:240]}")


if __name__ == "__main__":
    main()
