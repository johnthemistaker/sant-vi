"""
Sensitivity analysis for Frente 02 offline chronological replay:
  - Blob load cost: 30 ms (nominal, observed UI2 25-37 ms) vs 65 ms (conservative p95)
  - Cold compile time multiplier: 1.0x vs 1.5x (slower CPU/driver)
  - Pre-world menu window cap: real observed window vs 30 s fast-click cap
  - 3.1 Train chronological chain (B1 -> B2 -> CPU)
Outputs: S:/Sant-VI-dev/engenharia/02-pso/evidence/sensitivity.json
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from eval_alternatives import REAL_MAND_MS, REAL_PREWORLD_MS, build_candidates
from replay_sim import (
    AUDIT32,
    DATA,
    OUT_DIR,
    RUNS_32,
    SEED32,
    load_catalog,
    load_s3_plan,
    merged,
    overlap_us,
    simulate_workers,
)

PSO_52_CSV = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813/pso-52.csv")
FASE32_OFFLINE = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")


def run_32_sensitivity(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx):
    known_b0 = plan_b | drawn0 | quads0
    known_q0 = plan_q | quads0
    mand0 = known_b0 | {by_key32[k]["quad_key"] for k in known_q0 if k in by_key32}

    def eval_run(n, res_set, warm_set, blob_us):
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
                niv.append((t, t + min(z - t, blob_us)))
            else:
                niv.append((t, z))
        om, nm = merged(oiv), merged(niv)
        ou = sum(overlap_us(a, b, om) for a, b in p_spans) / 1e6
        nu = sum(overlap_us(a, b, nm) for a, b in p_spans) / 1e6
        g5_o = g5_n = g1_o = g1_n = 0
        max_o = max_n = 0.0
        for h in d["hits"]:
            if h["i"] not in p_idxs:
                continue
            dt_us = h["ms"] * 1000.0
            t0, t1 = h["start"], h["start"] + dt_us
            dt_new = max(0.0, (dt_us - (overlap_us(t0, t1, om) - overlap_us(t0, t1, nm))) / 1000.0)
            max_o = max(max_o, h["ms"])
            max_n = max(max_n, dt_new)
            if h["ms"] > 500:
                g5_o += 1
            if h["ms"] > 1000:
                g1_o += 1
            if dt_new > 500:
                g5_n += 1
            if dt_new > 1000:
                g1_n += 1
        return dict(orig_s=ou, new_s=nu, gt500=(g5_o, g5_n), gt1000=(g1_o, g1_n), max_ms=(max_o, max_n))

    grid = [
        ("nominal_30ms_1.0x_realwin", 30_000.0, 1.0, None),
        ("conservative_blob_65ms_1.0x_realwin", 65_000.0, 1.0, None),
        ("slow_compile_30ms_1.5x_realwin", 30_000.0, 1.5, None),
        ("pessimistic_65ms_1.5x_realwin", 65_000.0, 1.5, None),
        ("fastclick_30s_30ms_1.0x", 30_000.0, 1.0, 30_000.0),
        ("fastclick_30s_65ms_1.5x", 65_000.0, 1.5, 30_000.0),
    ]

    results = {}
    for gname, blob_us, cmul, win_cap in grid:
        results[gname] = {}
        for mode_label, chain in [
            ("MODE_A_ALL8", None),
            ("MODE_B1_CHAIN", ["B", "UI1", "UI2", "UIW", "U", "I"]),
            ("MODE_B2_CHAIN", ["R1", "R2"]),
        ]:
            results[gname][mode_label] = {}
            for sname, rmode, emode, nw in [
                ("C0_FRONTIER0", "C0_NO_FRONTIER", "hold", 6),
                ("C1_CTRL_FRONTIER640", "C1_CTRL_32_FRONTIER640", "ctrl_60s", 6),
                ("PW_4w", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld", 4),
                ("PW_6w", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld", 6),
            ]:
                if chain is None:
                    items = build_candidates(rmode, cat32, by_key32, known_b0, known_q0)
                    durs = [it[3] * cmul for it in items]
                    tot_o = tot_n = 0.0
                    g5_o = g5_n = g1_o = g1_n = 0
                    max_o = max_n = 0.0
                    for n in RUNS_32:
                        if emode == "ctrl_60s":
                            bud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                        elif emode == "preworld":
                            bud = REAL_PREWORLD_MS[n] if win_cap is None else min(REAL_PREWORLD_MS[n], win_cap)
                        else:
                            bud = None
                        _, _, cidx, _ = simulate_workers(durs, workers=nw, time_budget_ms=bud)
                        res_s = set(mand0)
                        warm_s = set()
                        for i in cidx:
                            if items[i][4]:
                                res_s.add(items[i][0])
                            else:
                                warm_s.add(items[i][0])
                        ev = eval_run(n, res_s, warm_s, blob_us)
                        tot_o += ev["orig_s"]
                        tot_n += ev["new_s"]
                        g5_o += ev["gt500"][0]
                        g5_n += ev["gt500"][1]
                        g1_o += ev["gt1000"][0]
                        g1_n += ev["gt1000"][1]
                        max_o = max(max_o, ev["max_ms"][0])
                        max_n = max(max_n, ev["max_ms"][1])
                    results[gname][mode_label][sname] = dict(
                        orig_s=round(tot_o, 3),
                        new_s=round(tot_n, 3),
                        saved_pct=round(100.0 * (tot_o - tot_n) / max(1e-9, tot_o), 2),
                        gt500=[g5_o, g5_n],
                        gt1000=[g1_o, g1_n],
                        max_ms=[round(max_o, 1), round(max_n, 1)],
                    )
                else:
                    drawn = set(drawn0)
                    quads = set(quads0)
                    warm_manifest = set()
                    tot_o = tot_n = 0.0
                    g5_o = g5_n = g1_o = g1_n = 0
                    max_o = max_n = 0.0
                    tot_done = 0
                    for idx, n in enumerate(chain):
                        kb = plan_b | drawn | quads
                        kq = plan_q | quads
                        mand = kb | {by_key32[k]["quad_key"] for k in kq if k in by_key32}
                        items = build_candidates(rmode, cat32, by_key32, kb, kq)
                        durs = []
                        for ek, _, _, cms, is_res in items:
                            if (not is_res) and (ek in warm_manifest):
                                durs.append(0.01)
                            elif is_res and (ek in warm_manifest):
                                durs.append(blob_us / 1000.0)
                            else:
                                base_d = cms if idx == 0 else min(cms, 196.0)
                                durs.append(base_d * cmul)
                        if emode == "ctrl_60s":
                            bud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                        elif emode == "preworld":
                            bud = REAL_PREWORLD_MS[n] if win_cap is None else min(REAL_PREWORLD_MS[n], win_cap)
                        else:
                            bud = None
                        _, _, cidx, _ = simulate_workers(durs, workers=nw, time_budget_ms=bud)
                        res_s = set(mand)
                        warm_s = set(warm_manifest)
                        for i in cidx:
                            ek, _, _, _, is_res = items[i]
                            if ek not in warm_manifest:
                                tot_done += 1
                            warm_manifest.add(ek)
                            if is_res:
                                res_s.add(ek)
                            else:
                                warm_s.add(ek)
                        ev = eval_run(n, res_s, warm_s, blob_us)
                        tot_o += ev["orig_s"]
                        tot_n += ev["new_s"]
                        g5_o += ev["gt500"][0]
                        g5_n += ev["gt500"][1]
                        g1_o += ev["gt1000"][0]
                        g1_n += ev["gt1000"][1]
                        max_o = max(max_o, ev["max_ms"][0])
                        max_n = max(max_n, ev["max_ms"][1])
                        for c in parsed[n]["cre"]:
                            if c["ahead"] == "false":
                                drawn.add(c["base"])
                                if c["quad"] == "true":
                                    quads.add(c["base"])
                                warm_manifest.add(c["key"])
                        for w in parsed[n]["ps"]:
                            k = w["key"]
                            if k:
                                if k in by_qk32:
                                    bk = by_qk32[k]["key"]
                                    drawn.add(bk)
                                    quads.add(bk)
                                else:
                                    drawn.add(k)
                                warm_manifest.add(k)
                    results[gname][mode_label][sname] = dict(
                        orig_s=round(tot_o, 3),
                        new_s=round(tot_n, 3),
                        saved_pct=round(100.0 * (tot_o - tot_n) / max(1e-9, tot_o), 2),
                        gt500=[g5_o, g5_n],
                        gt1000=[g1_o, g1_n],
                        max_ms=[round(max_o, 1), round(max_n, 1)],
                        new_warmed=tot_done,
                    )
    return results


def run_31_train_check():
    cat31, by_key31, _, _ = load_catalog(DATA / "catalog_31.tsv")
    plan_b, plan_q = load_s3_plan(FASE32_OFFLINE / "resident.s3")
    drawn0 = set((FASE32_OFFLINE / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads0 = set((FASE32_OFFLINE / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    kb0 = plan_b | drawn0 | quads0
    kq0 = plan_q | quads0

    rows_52 = []
    with open(PSO_52_CSV, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows_52.append(r)

    out = {}
    for label, rmode in [
        ("C1_CTRL_FRONTIER640", "C1_CTRL_32_FRONTIER640"),
        ("M1B_PREWARM_640", "M1B_BASE_ONLY_640_WARM_FIRST"),
    ]:
        items = build_candidates(rmode, cat31, by_key31, kb0, kq0)
        cand_keys = {it[0] for it in items}
        hits = []
        tot_ms = 0.0
        saved_ms = 0.0
        for r in rows_52:
            k = r.get("key") or r.get("base") or ""
            ms = float(r.get("us", 0)) / 1000.0 if "us" in r else float(r.get("ms", 0))
            tot_ms += ms
            if k in cand_keys:
                hits.append(dict(run=r.get("run", ""), key=k, ms=round(ms, 1)))
                saved_ms += max(0.0, ms - 30.0)
        out[label] = dict(
            candidates=len(items),
            total_events=len(rows_52),
            hits=len(hits),
            total_ms=round(tot_ms, 1),
            est_saved_ms=round(saved_ms, 1),
            hit_details=hits,
        )
    return out


def main():
    cat32, by_key32, by_qk32, _ = load_catalog(DATA / "catalog_seed_88588.tsv")
    plan_b, plan_q = load_s3_plan(AUDIT32 / "resident.s3")
    drawn0 = set((SEED32 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads0 = set((SEED32 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    parsed = json.loads((AUDIT32 / "parsed.json").read_text(encoding="utf-8"))
    with open(AUDIT32 / "blocos.csv", encoding="utf-8-sig") as f:
        blocos = list(csv.DictReader(f))
    primary_spans = defaultdict(list)
    primary_block_idx = defaultdict(set)
    for b in blocos:
        if b["primary"] == "True":
            primary_spans[b["n"]].append((int(b["start"]), int(b["end"])))
            primary_block_idx[b["n"]].add(int(b["i"]))

    sens = run_32_sensitivity(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx)
    train31 = run_31_train_check()
    full = dict(validation_32_sensitivity=sens, train_31_pso52=train31)
    (OUT_DIR / "sensitivity.json").write_text(json.dumps(full, indent=2), encoding="utf-8")

    print("=== VALIDATION 3.2 SENSITIVITY (PW_6w vs C1_CTRL_FRONTIER640) ===")
    for gname, modes in sens.items():
        m_a = modes["MODE_A_ALL8"]
        m_b1 = modes["MODE_B1_CHAIN"]
        m_b2 = modes["MODE_B2_CHAIN"]
        print(
            f"{gname:36s} | A: PW6w={m_a['PW_6w']['saved_pct']:5.1f}% (max {m_a['PW_6w']['max_ms'][1]:4.0f}ms) "
            f"| B1: C1={m_b1['C1_CTRL_FRONTIER640']['saved_pct']:4.1f}% PW6w={m_b1['PW_6w']['saved_pct']:4.1f}% "
            f"| B2: C1={m_b2['C1_CTRL_FRONTIER640']['saved_pct']:4.1f}% PW6w={m_b2['PW_6w']['saved_pct']:4.1f}%"
        )
    print("\n=== TRAIN 3.1 (pso-52.csv) ===")
    print(json.dumps(train31, indent=2))


if __name__ == "__main__":
    main()
