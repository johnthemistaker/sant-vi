"""
Sant-VI Frente 02 · Comprehensive Evaluation of First-Principles Alternatives on
3.1 TRAIN (B1, B2, CPU) and 3.2 HELD-OUT VALIDATION (all 8 sessions, Mode A cold & Mode B chronological).

Also evaluates:
  - Non-blocking pre-world idle warming window (actual [menu_release, DLSS] wall time per session,
    0s added to menu hold, 0s added to render-phase wait, 0 MiB extra resident RAM, 0s in-world translator interference!)
  - Bounded blocking speculative budget vs non-blocking pre-world window vs FRONTIER=0 ablation vs Control 3.2 FRONTIER=640.
"""

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from replay_sim import (
    AUDIT31,
    AUDIT32,
    COLD_2_32,
    DATA,
    OFFLINE31,
    OUT_DIR,
    RUNS_32,
    SEED32,
    est_cold_ms,
    load_catalog,
    load_journal,
    load_s3_plan,
    merged,
    overlap_us,
    precompute_prior_stats,
    simulate_workers,
)

# Real pre-world idle windows from 3.2 logs: [menu_release -> DLSS feature made] (seconds)
# Strictly AFTER HOLD ends, strictly BEFORE 3D gameplay begins.
# Also compute conservative cap (e.g. only 20s or 30s of that window, simulating fast menu click!).
REAL_PREWORLD_MS = {
    "R1": 37_900.0,
    "R2": 55_000.0,
    "B": 113_300.0,
    "UI1": 58_200.0,
    "UI2": 33_900.0,
    "UIW": 201_600.0,
    "U": 759_800.0,
    "I": 92_400.0,
}

REAL_MAND_MS = {
    "R1": 84_235.0,
    "R2": 58_000.0,
    "B": 120_126.0,
    "UI1": 58_000.0,
    "UI2": 58_000.0,
    "UIW": 41_000.0,
    "U": 17_000.0,
    "I": 17_000.0,
}


def build_candidates(mode, rows, by_key, known_bases, known_quads):
    stats = precompute_prior_stats(rows, known_bases, known_quads)
    unique_rows = stats["unique_rows"]
    shape_tot = stats["shape_tot"]
    shape_firsts = stats["shape_firsts"]
    shape_known = stats["shape_known"]
    ts_known_base = stats["ts_known_base"]
    ts_known_quad = stats["ts_known_quad"]
    shader_known = stats["shader_known"]

    if mode == "C0_NO_FRONTIER":
        return []

    if mode == "C1_CTRL_32_FRONTIER640":
        seeds, wide = [], []
        for r, is_first, is_known in unique_rows:
            if is_known or not is_first or r["cull_or_bake"]:
                continue
            sh = r["shape"]
            tot, firsts, kn = shape_tot[sh], shape_firsts[sh], shape_known[sh]
            if tot == 1:
                seeds.append((r["key"], r["idx"], r))
            elif firsts >= 256 and kn * 32 < tot:
                wide.append((kn * 4096 // tot, -firsts, r["key"], r["idx"], r))
        seeds.sort(key=lambda x: (x[0], x[1]))
        wide.sort(key=lambda x: (x[0], x[1], x[2], x[3]))
        picked = [x[2] for x in seeds[:80]] + [x[4] for x in wide]
        return [(r["key"], r["key"], False, est_cold_ms(r["total_bytes"], False), True) for r in picked[:640]]

    # First-principles unified expected-delay ranker:
    # For unseen base (mesh+pixel OR graphics in active shapes):
    #   score_base = (kn / tot) * (bytes^2)   [if kn >= 10 and mesh+pixel]
    # For missing quad of KNOWN base in quad-active target sets:
    #   score_quad = (ts_quad / ts_base) * (bytes^2)   [if ts_quad >= 5]
    # Note: BOTH scores live on the EXACT SAME physical scale: P(used) * cost_proxy(bytes^2)!
    def rank_active_mesh_bases(cap, resident=False, min_kn=10, include_all_graphics=False, first_per_program=True):
        cands = []
        for r, is_first, is_known in unique_rows:
            if is_known or r["cull_or_bake"]:
                continue
            if first_per_program and not is_first:
                continue
            if (not include_all_graphics) and r["stages"] != "mesh,pixel":
                continue
            sh = r["shape"]
            tot, kn = shape_tot[sh], shape_known[sh]
            if kn < min_kn or tot == 0:
                continue
            sc = (kn / tot) * float(r["total_bytes"] ** 2)
            cands.append((sc, r["key"], r))
        cands.sort(key=lambda x: (-x[0], x[1]))
        return [(r["key"], r["key"], False, est_cold_ms(r["total_bytes"], False), resident) for _, _, r in cands[:cap]]

    def rank_known_quads(cap, resident=False, min_qrate=0.05):
        cands = []
        for r, _, is_known in unique_rows:
            if not is_known or r["key"] in known_quads or r["cull_or_bake"]:
                continue
            ts = r["target_set"]
            kb, kq = ts_known_base[ts], ts_known_quad[ts]
            if kb == 0 or kq < 5 or (kq / kb) < min_qrate:
                continue
            sc = (kq / kb) * float(r["total_bytes"] ** 2)
            cands.append((sc, r["key"], r))
        cands.sort(key=lambda x: (-x[0], x[1]))
        return [(r["quad_key"], r["key"], True, est_cold_ms(r["total_bytes"], True), resident) for _, _, r in cands[:cap]]

    def rank_unified(cap, resident=False, min_kn=10, quad_weight=1.0, first_per_program=True):
        cands = []
        # 1. Missing quads of already-known bases
        for r, _, is_known in unique_rows:
            if not is_known or r["key"] in known_quads or r["cull_or_bake"]:
                continue
            ts = r["target_set"]
            kb, kq = ts_known_base[ts], ts_known_quad[ts]
            if kb == 0 or kq < 5 or (kq / kb) < 0.05:
                continue
            sc = quad_weight * (kq / kb) * float(r["total_bytes"] ** 2)
            cands.append((sc, r["quad_key"], r["key"], True, est_cold_ms(r["total_bytes"], True), resident))
        # 2. Unseen mesh+pixel bases in active shapes
        for r, is_first, is_known in unique_rows:
            if is_known or r["cull_or_bake"] or r["stages"] != "mesh,pixel":
                continue
            if first_per_program and not is_first:
                continue
            sh = r["shape"]
            tot, kn = shape_tot[sh], shape_known[sh]
            if kn < min_kn or tot == 0:
                continue
            sc = (kn / tot) * float(r["total_bytes"] ** 2)
            cands.append((sc, r["key"], r["key"], False, est_cold_ms(r["total_bytes"], False), resident))
        cands.sort(key=lambda x: (-x[0], x[1]))
        return [(ek, bk, q, dur, res) for _, ek, bk, q, dur, res in cands[:cap]]

    if mode == "M1_BASE_ONLY_640_WARM_ALL":
        return rank_active_mesh_bases(640, resident=False, first_per_program=False)
    if mode == "M1B_BASE_ONLY_640_WARM_FIRST":
        return rank_active_mesh_bases(640, resident=False, first_per_program=True)
    if mode == "M2_UNIFIED_640_WARM_FIRST":
        return rank_unified(640, resident=False, quad_weight=1.0, first_per_program=True)
    if mode == "M2B_UNIFIED_640_WARM_ALL":
        return rank_unified(640, resident=False, quad_weight=1.0, first_per_program=False)
    if mode == "M3_UNIFIED_640_QW03_FIRST":
        return rank_unified(640, resident=False, quad_weight=0.3, first_per_program=True)
    if mode == "M4_QUAD128_PLUS_BASE512_WARM_FIRST":
        return rank_known_quads(128, resident=False) + rank_active_mesh_bases(512, resident=False, first_per_program=True)
    if mode == "M5_BASE_ONLY_640_ALLGFX_FIRST":
        return rank_active_mesh_bases(640, resident=False, include_all_graphics=True, first_per_program=True)
    raise ValueError(mode)


def run_all():
    cat31, by_key31, _, _ = load_catalog(DATA / "catalog_31.tsv")
    plan_b31, plan_q31 = load_s3_plan(OFFLINE31 / "resident.s3")
    drawn31_0 = set((OFFLINE31 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads31_0 = set((OFFLINE31 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    after31 = [set((OFFLINE31 / f"after-{i}.txt").read_text(encoding="utf-8").splitlines()) for i in range(3)]
    with open(AUDIT31 / "pso-52.csv", encoding="utf-8-sig") as f:
        slow31 = list(csv.DictReader(f))
    by_sess31 = defaultdict(list)
    for r in slow31:
        by_sess31[r["session"]].append(r)

    cat32, by_key32, by_qk32, _ = load_catalog(DATA / "catalog_seed_88588.tsv")
    plan_b32, plan_q32 = load_s3_plan(AUDIT32 / "resident.s3")
    drawn32_0 = set((SEED32 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads32_0 = set((SEED32 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    known_b32_0 = plan_b32 | drawn32_0 | quads32_0
    known_q32_0 = plan_q32 | quads32_0
    mand32_0 = known_b32_0 | {by_key32[k]["quad_key"] for k in known_q32_0 if k in by_key32}

    parsed = json.loads((AUDIT32 / "parsed.json").read_text(encoding="utf-8"))
    with open(AUDIT32 / "blocos.csv", encoding="utf-8-sig") as f:
        blocos = list(csv.DictReader(f))
    primary_spans = defaultdict(list)
    primary_block_idx = defaultdict(set)
    for b in blocos:
        if b["primary"] == "True":
            primary_spans[b["n"]].append((int(b["start"]), int(b["end"])))
            primary_block_idx[b["n"]].add(int(b["i"]))

    # Define scenarios: (label, ranker_mode, exec_mode, workers, budget_ms_or_kind)
    # exec_mode:
    #   "ctrl_60s"        = 3.2 blocking hold with 60s clock starting BEFORE mandatory queue
    #   "hold_unbounded"  = blocking hold until all candidates done
    #   "hold_20s"        = blocking hold capped at 20s AFTER mandatory queue
    #   "preworld_real"   = NON-BLOCKING idle menu/load window [menu_release, DLSS], 0s menu hold, 0s in-world!
    #   "preworld_30s"    = NON-BLOCKING idle menu/load window capped at 30s (fast user click!)
    configs = [
        ("C0: FRONTIER=0 (ablation)", "C0_NO_FRONTIER", "hold_unbounded", 6, None),
        ("C1: Control 3.2 FRONTIER=640 (60s)", "C1_CTRL_32_FRONTIER640", "ctrl_60s", 6, 60_000.0),
        ("M1B: ActiveMesh640 First (PreWorld 2w, real)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld_real", 2, None),
        ("M1B: ActiveMesh640 First (PreWorld 4w, real)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld_real", 4, None),
        ("M1B: ActiveMesh640 First (PreWorld 4w, <=30s)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld_30s", 4, 30_000.0),
        ("M1B: ActiveMesh640 First (PreWorld 6w, <=30s)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld_30s", 6, 30_000.0),
        ("M1B: ActiveMesh640 First (Full warm, 6w)", "M1B_BASE_ONLY_640_WARM_FIRST", "hold_unbounded", 6, None),
        ("M2:  Unified640 First (PreWorld 4w, real)", "M2_UNIFIED_640_WARM_FIRST", "preworld_real", 4, None),
        ("M2:  Unified640 First (PreWorld 4w, <=30s)", "M2_UNIFIED_640_WARM_FIRST", "preworld_30s", 4, 30_000.0),
        ("M2:  Unified640 First (Full warm, 6w)", "M2_UNIFIED_640_WARM_FIRST", "hold_unbounded", 6, None),
        ("M3:  Unified640 qw0.3 (PreWorld 4w, real)", "M3_UNIFIED_640_QW03_FIRST", "preworld_real", 4, None),
        ("M3:  Unified640 qw0.3 (PreWorld 4w, <=30s)", "M3_UNIFIED_640_QW03_FIRST", "preworld_30s", 4, 30_000.0),
        ("M3:  Unified640 qw0.3 (Full warm, 6w)", "M3_UNIFIED_640_QW03_FIRST", "hold_unbounded", 6, None),
        ("M4:  Q128+B512 First (PreWorld 4w, real)", "M4_QUAD128_PLUS_BASE512_WARM_FIRST", "preworld_real", 4, None),
        ("M4:  Q128+B512 First (PreWorld 4w, <=30s)", "M4_QUAD128_PLUS_BASE512_WARM_FIRST", "preworld_30s", 4, 30_000.0),
        ("M5:  AllGfx640 First (PreWorld 4w, real)", "M5_BASE_ONLY_640_ALLGFX_FIRST", "preworld_real", 4, None),
    ]

    print("=== 3.1 TRAIN (B1->B2->CPU) vs 3.2 VALIDATION MODE A (COLD INDEPENDENT, 30ms BLOB) ===")
    print(
        f"{'Configuration':46s} | {'3.1 Hit':>7s} {'3.1Sav':>6s} | "
        f"{'3.2 All8(s)':>11s} {'Sav%':>5s} | {'R1+B(s)':>9s} | {'>500':>5s} {'>1s':>5s} | "
        f"{'Max B/R1':>11s} | {'HoldAdd':>7s} {'PreW_B':>6s} {'ExRAM':>5s}"
    )
    print("-" * 144)

    all_out = {}
    for label, rmode, emode, nw, bcap in configs:
        # --- 3.1 TRAIN ---
        drawn31 = set(drawn31_0)
        quads31 = set(quads31_0)
        hits31 = 0
        orig31_s = new31_s = 0.0
        for s_idx, sess in enumerate(["B1", "B2", "CPU"]):
            kb31 = plan_b31 | drawn31 | quads31
            kq31 = plan_q31 | quads31
            items = build_candidates(rmode, cat31, by_key31, kb31, kq31)
            durs = [it[3] for it in items]
            if emode == "ctrl_60s":
                mand = 90_000.0 if s_idx == 0 else 40_000.0
                bud = max(0.0, 60_000.0 - mand)
            elif emode == "preworld_real":
                bud = 45_000.0  # typical 45s preworld window for 3.1
            elif emode == "preworld_30s":
                bud = 30_000.0
            else:
                bud = bcap
            _, _, comp_idx, _ = simulate_workers(durs, workers=nw, time_budget_ms=bud)
            res_set = kb31 | {by_key31[k]["quad_key"] for k in kq31 if k in by_key31}
            warm_set = set()
            for i in comp_idx:
                if items[i][4]: res_set.add(items[i][0])
                else: warm_set.add(items[i][0])
            oiv, niv = [], []
            for r in by_sess31[sess]:
                z = int(r["end"]); u = int(r["us"]); t = z - u
                oiv.append((t, z))
                if r["key"] in res_set:
                    hits31 += 1
                elif r["key"] in warm_set:
                    hits31 += 1
                    niv.append((t, t + min(u, 30_000)))
                else:
                    niv.append((t, z))
            orig31_s += sum(b - a for a, b in merged(oiv)) / 1e6
            new31_s += sum(b - a for a, b in merged(niv)) / 1e6
            drawn31 |= after31[s_idx]
            for r in by_sess31[sess]:
                if r["quad"] == "1": quads31.add(r["base"])
                else: drawn31.add(r["base"])

        # --- 3.2 VALIDATION MODE A (COLD INDEPENDENT) ---
        items32 = build_candidates(rmode, cat32, by_key32, known_b32_0, known_q32_0)
        durs32 = [it[3] for it in items32]
        orig_all = new_all = orig_rb = new_rb = 0.0
        g500_o = g500_n = g1s_o = g1s_n = 0
        max_b = max_r1 = 0.0
        hold_add_b = 0.0
        prew_done_b = 0
        ex_ram_b = 0
        per_run = {}

        for n in RUNS_32:
            if emode == "ctrl_60s":
                bud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
            elif emode == "preworld_real":
                bud = REAL_PREWORLD_MS[n]
            elif emode == "preworld_30s":
                bud = min(REAL_PREWORLD_MS[n], 30_000.0)
            else:
                bud = bcap
            wall_ms, n_done, comp_idx, _ = simulate_workers(durs32, workers=nw, time_budget_ms=bud)
            if n == "B":
                hold_add_b = 0.0 if emode.startswith("preworld") else wall_ms / 1000.0
                prew_done_b = n_done
                ex_ram_b = sum(1 for i in comp_idx if items32[i][4])
            res_set = set(mand32_0)
            warm_set = set()
            for i in comp_idx:
                if items32[i][4]: res_set.add(items32[i][0])
                else: warm_set.add(items32[i][0])

            d = parsed[n]
            p_spans = primary_spans[n]
            p_idxs = primary_block_idx[n]
            ps_rows = [w for w in d["ps"] if w["key"] and overlap_us(w["t"], w["z"], p_spans) > 0]
            oiv, niv = [], []
            for w in ps_rows:
                t, z, k = float(w["t"]), float(w["z"]), w["key"]
                oiv.append((t, z))
                if k in res_set:
                    pass
                elif k in warm_set:
                    niv.append((t, t + min(z - t, 30_000.0)))
                else:
                    niv.append((t, z))
            om, nm = merged(oiv), merged(niv)
            ou = sum(overlap_us(a, b, om) for a, b in p_spans) / 1e6
            nu = sum(overlap_us(a, b, nm) for a, b in p_spans) / 1e6
            orig_all += ou; new_all += nu
            if n in COLD_2_32:
                orig_rb += ou; new_rb += nu
            m_n = 0.0
            r500_n = r1s_n = 0
            for h in d["hits"]:
                if h["i"] not in p_idxs: continue
                dt_us = h["ms"] * 1000.0
                t0 = h["start"]; t1 = t0 + dt_us
                dt_new = max(0.0, (dt_us - (overlap_us(t0, t1, om) - overlap_us(t0, t1, nm))) / 1000.0)
                m_n = max(m_n, dt_new)
                if h["ms"] > 500: g500_o += 1
                if h["ms"] > 1000: g1s_o += 1
                if dt_new > 500: g500_n += 1; r500_n += 1
                if dt_new > 1000: g1s_n += 1; r1s_n += 1
            if n == "B": max_b = m_n
            if n == "R1": max_r1 = m_n
            per_run[n] = dict(orig_s=ou, new_s=nu, max_ms=m_n, gt500=r500_n, gt1000=r1s_n, done=n_done)

        spct = 100.0 * (orig_all - new_all) / max(1e-9, orig_all)
        all_out[label] = dict(
            train31_hits=hits31, train31_saved_s=orig31_s - new31_s,
            val32_orig_s=orig_all, val32_new_s=new_all, val32_saved_pct=spct,
            rb_orig_s=orig_rb, rb_new_s=new_rb, gt500=(g500_o, g500_n), gt1000=(g1s_o, g1s_n),
            max_b=max_b, max_r1=max_r1, hold_add_b=hold_add_b, prew_done_b=prew_done_b, ex_ram_b=ex_ram_b,
            per_run=per_run,
        )
        print(
            f"{label:46s} | {hits31:3d}/52 {orig31_s-new31_s:5.2f}s | "
            f"{new_all:5.2f}/{orig_all:5.2f} {spct:4.1f}% | {new_rb:4.1f}/{orig_rb:4.1f} | "
            f"{g500_n:2d}/{g500_o:2d} {g1s_n:2d}/{g1s_o:2d} | {max_b:5.0f}/{max_r1:5.0f} | "
            f"{hold_add_b:6.1f}s {prew_done_b:5d}p {ex_ram_b:5d}"
        )

    (OUT_DIR / "eval_alternatives.json").write_text(json.dumps(all_out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    run_all()
