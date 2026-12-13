import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path("S:/Sant-VI-dev/engenharia/02-pso/data")
AUDIT32 = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
AUDIT31 = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813")
OFFLINE31 = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
SEED32 = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def load_catalog(path: Path):
    rows, by_key = [], {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            r["idx"] = int(r["idx"])
            r["total_bytes"] = int(r["total_bytes"])
            r["mesh_bytes"] = int(r["mesh_bytes"])
            r["pixel_bytes"] = int(r["pixel_bytes"])
            r["all_present"] = r["all_present"] == "1"
            r["is_compute"] = r["is_compute"] == "1"
            r["is_depth_geom"] = r["is_depth_geom"] == "1"
            r["rts"] = int(r["rts"])
            r["cull_or_bake"] = r["cull_or_bake"] == "1"
            rows.append(r)
            if r["key"] not in by_key:
                by_key[r["key"]] = r
    return rows, by_key


def load_s3_plan(path: Path):
    bases, quads = set(), set()
    for l in path.read_text(encoding="utf-8").splitlines()[1:]:
        if l.strip():
            k, q = l.split()[:2]
            bases.add(k)
            if q == "1":
                quads.add(k)
    return bases, quads


def main():
    # 1. Check here=false in 3.2 S3 wait logs: was it waiting on another title thread or on a background worker?
    print("=== 1. AUDIT OF here=false WAITS IN 3.2 (PRIORITY INVERSION CHECK) ===")
    for n in ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]:
        lines = (AUDIT32 / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        waits_by_key = defaultdict(list)
        cre_by_key = {}
        for l in lines:
            l = ANSI.sub("", l)
            if "S3 wait key=" in l:
                m = re.search(r"key=([0-9a-f]{32}) frame=(\d+) wait_us=(\d+) here=(true|false)", l)
                if m:
                    waits_by_key[m.group(1)].append((int(m.group(2)), int(m.group(3)), m.group(4) == "true"))
            elif "S3 create key=" in l:
                m = re.search(r"key=([0-9a-f]{32}).*ahead=(true|false) us=(\d+)", l)
                if m:
                    cre_by_key[m.group(1)] = (m.group(2) == "true", int(m.group(3)))
        hf_total = 0
        hf_with_ht = 0
        hf_worker = 0
        hf_worker_ms = []
        for k, ws in waits_by_key.items():
            has_ht = any(h for _, _, h in ws)
            for fr, us, h in ws:
                if not h:
                    hf_total += 1
                    if has_ht:
                        hf_with_ht += 1
                    else:
                        hf_worker += 1
                        hf_worker_ms.append((us / 1000.0, k[:8], fr, cre_by_key.get(k)))
        hf_worker_ms.sort(reverse=True)
        print(f"  {n:3s}: here=false tot={hf_total:2d} (waiting_on_title_thread={hf_with_ht:2d}, waiting_on_worker={hf_worker:2d}) top_worker={hf_worker_ms[:3]}")

    # 2. Check the 34 truly new REFILL keys in inicial.txt: what are they?
    print("\n=== 2. INSPECT 34 TRULY NEW HIGH-SCORE ENTRIES IN inicial.txt ===")
    cat32, by_key32 = load_catalog(DATA / "catalog_seed_88588.tsv")
    plan_b, plan_q = load_s3_plan(AUDIT32 / "resident.s3")
    drawn0 = set((SEED32 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads0 = set((SEED32 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    known_b = plan_b | drawn0 | quads0
    known_q = plan_q | quads0

    new_j = []
    for l in (AUDIT32 / "inicial.txt").read_text(encoding="utf-8").splitlines()[1:]:
        if not l.strip():
            continue
        p = l.split()
        k, q = p[0], int(p[1])
        c, d, w, s = int(p[2]), int(p[3]), int(p[4]), int(p[5])
        sc = max(w, d, c) * (4 + min(s, 4))
        if sc >= 200_000:
            if (q == 0 and k not in known_b) or (q == 1 and k not in known_q):
                r = by_key32.get(k)
                new_j.append((sc, k, q, c, d, w, s, r["stages"] if r else "MISSING", r["is_compute"] if r else False))
    new_j.sort(reverse=True)
    print(f"  Count: {len(new_j)}, stages: {Counter(x[7] for x in new_j)}, quads: {sum(x[2] for x in new_j)}")
    for x in new_j[:10]:
        print(f"    sc={x[0]:9d} k={x[1][:8]} q={x[2]} cached={x[3]//1000}ms cold={x[4]//1000}ms wait={x[5]//1000}ms sess={x[6]} {x[7]}")

    # 3. Check rank of ALL 3.2 slow keys AND ALL 3.1 slow keys under pure (active shape, mesh+pixel, bytes) ranking!
    print("\n=== 3. RANK ANALYSIS OF SLOW KEYS UNDER SIMPLE FIRST-PRINCIPLES RANKERS ===")
    # On 3.2 SEED catalog
    shape_tot = Counter()
    shape_kn = Counter()
    for r in by_key32.values():
        if not r["is_compute"] and r["all_present"] and r["shape"] and not r["cull_or_bake"]:
            shape_tot[r["shape"]] += 1
            if r["key"] in known_b:
                shape_kn[r["shape"]] += 1

    # Ranker A: unseen mesh+pixel in active shapes (known >= 10), sorted by (known/(tot+32)) * bytes^2
    # Ranker B: unseen mesh+pixel in active shapes (known/tot >= 0.05), sorted by bytes descending!
    # Ranker C: unseen graphics (all stages) in active shapes (known/tot >= 0.05), sorted by bytes descending!
    # Ranker D: unseen mesh+pixel in rts==6 (or active quad-target-sets), sorted by bytes descending!
    with open(AUDIT32 / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow32 = list(csv.DictReader(f))
    slow32_bases = {}
    for s in slow32:
        if s["quad"] == "false":
            slow32_bases[s["base"]] = max(slow32_bases.get(s["base"], 0), int(s["us"]) / 1000.0)

    def test_ranker(title, fn):
        ranked = []
        for r in by_key32.values():
            if r["is_compute"] or not r["all_present"] or not r["shape"] or r["cull_or_bake"] or r["key"] in known_b:
                continue
            sc = fn(r, shape_kn[r["shape"]], shape_tot[r["shape"]])
            if sc is not None:
                ranked.append((sc, r["key"], r["total_bytes"]))
        ranked.sort(key=lambda x: (-x[0], x[1]))
        pos = {k: i + 1 for i, (_, k, _) in enumerate(ranked)}
        print(f"\n  [{title}] (pool={len(ranked)})")
        for topn in [128, 256, 384, 512, 640, 1024, 1536, 2048]:
            hits = [(b, ms) for b, ms in slow32_bases.items() if pos.get(b, 10**9) <= topn]
            four_hits = sum(1 for fk in ["6d148da28505ba5d4007444557e22a1d", "008852d0ff191fac7c7a39ea36643b34", "b07acae5dab2c900a278a760d474cb36", "81f046d3151d311c3959fc92e64a19b3"] if pos.get(fk, 10**9) <= topn)
            sum_ms = sum(ms for _, ms in hits)
            print(f"    top {topn:4d}: hits={len(hits):2d}/{len(slow32_bases)} (4-monsters={four_hits}/4) sum_max_ms={sum_ms:7.0f}ms")

    test_ranker("A: all graphics, (kn/(tot+32)) * bytes^2", lambda r, kn, tot: (kn / (tot + 32.0)) * (r["total_bytes"] ** 2) if kn > 0 else None)
    test_ranker("B: mesh+pixel, kn/tot >= 0.05, by bytes desc", lambda r, kn, tot: r["total_bytes"] if r["stages"] == "mesh,pixel" and kn * 20 >= tot else None)
    test_ranker("C: mesh+pixel, kn >= 10, (kn/tot)*bytes^2", lambda r, kn, tot: (kn / tot) * (r["total_bytes"] ** 2) if r["stages"] == "mesh,pixel" and kn >= 10 else None)
    test_ranker("D: mesh+pixel, kn >= 10, (kn/(tot+32))*bytes^3", lambda r, kn, tot: (kn / (tot + 32.0)) * (r["total_bytes"] ** 3) if r["stages"] == "mesh,pixel" and kn >= 10 else None)

    # 4. Also inspect the 44 non-PSO hitches > 100ms in 3.2: any thin_wait_ms hint of slow first-bind?
    print("\n=== 4. NON-PSO HITCHES > 100ms IN 3.2 (CHECK FOR POTENTIAL FIRST-BIND) ===")
    with open(AUDIT32 / "pausas.csv", encoding="utf-8-sig") as f:
        pausas = list(csv.DictReader(f))
    non_pso = [p for p in pausas if float(p["pso_ms"]) == 0.0]
    thin_dom = [p for p in non_pso if float(p.get("thin_wait_ms") or 0) > float(p.get("prep_ms") or 0)]
    print(f"  Non-PSO hitches >100ms: {len(non_pso)}, thin_wait > prep: {len(thin_dom)}")
    for p in thin_dom[:10]:
        print(f"    {p['n']:3s} {p['local']} dt={float(p['ms']):6.1f}ms thin={p.get('thin_wait_ms')} prep={p.get('prep_ms')} gpu={p.get('gpu_wait_ms')} pres={p.get('present_ms')}")


if __name__ == "__main__":
    main()
