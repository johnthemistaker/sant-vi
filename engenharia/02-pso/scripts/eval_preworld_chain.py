"""
Evaluate Pre-World Non-Blocking Warm-Blob-Only vs Blocking vs Control 3.2 vs FRONTIER=0
on:
  1. Mode A (Cold independent single-session, 30ms & 65ms blob, 1.0x & 1.5x compile time sensitivity)
  2. Mode B1 (Chronological chain: B -> UI1 -> UI2 -> UIW -> U -> I)
  3. Mode B2 (Chronological Reflex chain: R1 -> R2)
  4. 3.1 Train chain (B1 -> B2 -> CPU)
"""

import csv
import json
from collections import defaultdict
from pathlib import Path

from eval_alternatives import REAL_MAND_MS, REAL_PREWORLD_MS, build_candidates
from replay_sim import (
    AUDIT32,
    COLD_2_32,
    DATA,
    OUT_DIR,
    RUNS_32,
    SEED32,
    load_catalog,
    load_journal,
    load_s3_plan,
    merged,
    overlap_us,
    simulate_workers,
)


def main():
    cat32, by_key32, by_qk32, _ = load_catalog(DATA / "catalog_seed_88588.tsv")
    plan_b, plan_q = load_s3_plan(AUDIT32 / "resident.s3")
    drawn0 = set((SEED32 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads0 = set((SEED32 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    known_b0 = plan_b | drawn0 | quads0
    known_q0 = plan_q | quads0
    mand0 = known_b0 | {by_key32[k]["quad_key"] for k in known_q0 if k in by_key32}

    parsed = json.loads((AUDIT32 / "parsed.json").read_text(encoding="utf-8"))
    with open(AUDIT32 / "blocos.csv", encoding="utf-8-sig") as f:
        blocos = list(csv.DictReader(f))
    primary_spans = defaultdict(list)
    primary_block_idx = defaultdict(set)
    for b in blocos:
        if b["primary"] == "True":
            primary_spans[b["n"]].append((int(b["start"]), int(b["end"])))
            primary_block_idx[b["n"]].add(int(b["i"]))

    def eval_run(n, res_set, warm_set, blob_us=30_000.0):
        d = parsed[n]
        p_spans = primary_spans[n]
        p_idxs = primary_block_idx[n]
        ps_rows = [w for w in d["ps"] if w["key"] and overlap_us(w["t"], w["z"], p_spans) > 0]
        oiv, niv = [], []
        dem_k, res_k, warm_k = set(), set(), set()
        for w in ps_rows:
            t, z, k = float(w["t"]), float(w["z"]), w["key"]
            dem_k.add(k)
            oiv.append((t, z))
            if k in res_set:
                res_k.add(k)
            elif k in warm_set:
                warm_k.add(k)
                niv.append((t, t + min(z - t, blob_us)))
            else:
                niv.append((t, z))
        om, nm = merged(oiv), merged(niv)
        ou = sum(overlap_us(a, b, om) for a, b in p_spans) / 1e6
        nu = sum(overlap_us(a, b, nm) for a, b in p_spans) / 1e6
        g100_o = g500_o = g1s_o = g100_n = g500_n = g1s_n = 0
        max_o = max_n = 0.0
        for h in d["hits"]:
            if h["i"] not in p_idxs:
                continue
            dt_us = h["ms"] * 1000.0
            t0, t1 = h["start"], h["start"] + dt_us
            dt_new = max(0.0, (dt_us - (overlap_us(t0, t1, om) - overlap_us(t0, t1, nm))) / 1000.0)
            max_o = max(max_o, h["ms"])
            max_n = max(max_n, dt_new)
            if h["ms"] > 100: g100_o += 1
            if h["ms"] > 500: g500_o += 1
            if h["ms"] > 1000: g1s_o += 1
            if dt_new > 100: g100_n += 1
            if dt_new > 500: g500_n += 1
            if dt_new > 1000: g1s_n += 1
        return dict(
            orig_s=ou, new_s=nu, saved_s=ou - nu,
            dem=len(dem_k), res=len(res_k), warm=len(warm_k),
            gt100=(g100_o, g100_n), gt500=(g500_o, g500_n), gt1000=(g1s_o, g1s_n),
            max_ms=(max_o, max_n),
        )

    scenarios = [
        ("C0: FRONTIER=0 (ablation)", "C0_NO_FRONTIER", "hold", 6, None),
        ("C1: Control 3.2 FRONTIER=640 (60s)", "C1_CTRL_32_FRONTIER640", "ctrl_60s", 6, 60_000.0),
        ("PW-2w: M1B PreWorld 2w (0s hold, 0 RAM)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld", 2, None),
        ("PW-4w: M1B PreWorld 4w (0s hold, 0 RAM)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld", 4, None),
        ("PW-6w: M1B PreWorld 6w (0s hold, 0 RAM)", "M1B_BASE_ONLY_640_WARM_FIRST", "preworld", 6, None),
        ("PW-4w-M3: Unified640 PreWorld 4w (0s/0RAM)", "M3_UNIFIED_640_QW03_FIRST", "preworld", 4, None),
        ("PW-6w-M3: Unified640 PreWorld 6w (0s/0RAM)", "M3_UNIFIED_640_QW03_FIRST", "preworld", 6, None),
        ("FULL-6w: M1B Full Warm 6w (blocking cold)", "M1B_BASE_ONLY_640_WARM_FIRST", "hold", 6, None),
    ]

    out = {}
    for chain_name, chain in [
        ("MODE_A_ALL8_COLD", None),
        ("MODE_B1_CHAIN_0175fa2 (B->UI1->UI2->UIW->U->I)", ["B", "UI1", "UI2", "UIW", "U", "I"]),
        ("MODE_B2_CHAIN_REFLEX (R1->R2)", ["R1", "R2"]),
    ]:
        print(f"\n=== {chain_name} ===")
        print(
            f"{'Scenario':44s} | {'Union(s)':>11s} {'Sav%':>5s} | {'>500':>5s} {'>1s':>5s} | "
            f"{'Max(ms)':>10s} | {'HoldAdd':>7s} {'PreW_done':>9s} {'ExRAM':>5s} {'InWorld':>7s}"
        )
        print("-" * 124)
        out[chain_name] = {}
        for label, rmode, emode, nw, bcap in scenarios:
            if chain is None:
                # Independent cold start per run (all 8)
                items = build_candidates(rmode, cat32, by_key32, known_b0, known_q0)
                durs = [it[3] for it in items]
                tot_o = tot_n = 0.0
                g5_o = g5_n = g1_o = g1_n = 0
                max_o = max_n = 0.0
                hold_add_b = 0.0
                done_b = 0
                ex_ram_b = 0
                for n in RUNS_32:
                    if emode == "ctrl_60s":
                        bud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                    elif emode == "preworld":
                        bud = REAL_PREWORLD_MS[n]
                    else:
                        bud = bcap
                    wms, nd, cidx, _ = simulate_workers(durs, workers=nw, time_budget_ms=bud)
                    res_s = set(mand0)
                    warm_s = set()
                    for i in cidx:
                        if items[i][4]: res_s.add(items[i][0])
                        else: warm_s.add(items[i][0])
                    ev = eval_run(n, res_s, warm_s)
                    tot_o += ev["orig_s"]; tot_n += ev["new_s"]
                    g5_o += ev["gt500"][0]; g5_n += ev["gt500"][1]
                    g1_o += ev["gt1000"][0]; g1_n += ev["gt1000"][1]
                    max_o = max(max_o, ev["max_ms"][0]); max_n = max(max_n, ev["max_ms"][1])
                    if n == "B":
                        hold_add_b = 0.0 if emode == "preworld" else wms / 1000.0
                        done_b = nd
                        ex_ram_b = sum(1 for i in cidx if items[i][4])
                spct = 100.0 * (tot_o - tot_n) / max(1e-9, tot_o)
                out[chain_name][label] = dict(orig=tot_o, new=tot_n, saved_pct=spct, gt500=(g5_o, g5_n), gt1000=(g1_o, g1_n), max_ms=(max_o, max_n), hold_add_b=hold_add_b, done_b=done_b, ex_ram_b=ex_ram_b)
                print(
                    f"{label:44s} | {tot_n:5.2f}/{tot_o:5.2f} {spct:4.1f}% | {g5_n:2d}/{g5_o:2d} {g1_n:2d}/{g1_o:2d} | "
                    f"{max_n:4.0f}/{max_o:4.0f} | {hold_add_b:6.1f}s {done_b:8d}p {ex_ram_b:5d}    0.0s"
                )
            else:
                # Strict chronological chain
                drawn = set(drawn0)
                quads = set(quads0)
                warm_manifest = set()
                tot_o = tot_n = 0.0
                g5_o = g5_n = g1_o = g1_n = 0
                max_o = max_n = 0.0
                sum_hold_add = 0.0
                tot_done = 0
                max_ex_ram = 0
                for idx, n in enumerate(chain):
                    kb = plan_b | drawn | quads
                    kq = plan_q | quads
                    mand = kb | {by_key32[k]["quad_key"] for k in kq if k in by_key32}
                    items = build_candidates(rmode, cat32, by_key32, kb, kq)
                    durs = []
                    for ek, bk, q, cms, is_res in items:
                        if (not is_res) and (ek in warm_manifest):
                            durs.append(0.01)
                        elif is_res and (ek in warm_manifest):
                            durs.append(30.0)
                        else:
                            durs.append(cms if idx == 0 else min(cms, 196.0))
                    if emode == "ctrl_60s":
                        bud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                    elif emode == "preworld":
                        bud = REAL_PREWORLD_MS[n]
                    else:
                        bud = bcap
                    wms, nd, cidx, _ = simulate_workers(durs, workers=nw, time_budget_ms=bud)
                    if emode != "preworld":
                        sum_hold_add += wms / 1000.0
                    res_s = set(mand)
                    warm_s = set(warm_manifest)
                    new_warmed = 0
                    for i in cidx:
                        ek, _, _, _, is_res = items[i]
                        if ek not in warm_manifest:
                            new_warmed += 1
                        warm_manifest.add(ek)
                        if is_res: res_s.add(ek)
                        else: warm_s.add(ek)
                    tot_done += new_warmed
                    max_ex_ram = max(max_ex_ram, sum(1 for i in cidx if items[i][4]))
                    ev = eval_run(n, res_s, warm_s)
                    tot_o += ev["orig_s"]; tot_n += ev["new_s"]
                    g5_o += ev["gt500"][0]; g5_n += ev["gt500"][1]
                    g1_o += ev["gt1000"][0]; g1_n += ev["gt1000"][1]
                    max_o = max(max_o, ev["max_ms"][0]); max_n = max(max_n, ev["max_ms"][1])
                    # Persist demand strictly AFTER evaluating session n
                    for c in parsed[n]["cre"]:
                        if c["ahead"] == "false":
                            drawn.add(c["base"])
                            if c["quad"] == "true": quads.add(c["base"])
                            warm_manifest.add(c["key"])
                    for w in parsed[n]["ps"]:
                        k = w["key"]
                        if k:
                            if k in by_qk32:
                                bk = by_qk32[k]["key"]
                                drawn.add(bk); quads.add(bk)
                            else:
                                drawn.add(k)
                            warm_manifest.add(k)
                spct = 100.0 * (tot_o - tot_n) / max(1e-9, tot_o)
                out[chain_name][label] = dict(orig=tot_o, new=tot_n, saved_pct=spct, gt500=(g5_o, g5_n), gt1000=(g1_o, g1_n), max_ms=(max_o, max_n), sum_hold_add=sum_hold_add, tot_done=tot_done, max_ex_ram=max_ex_ram)
                print(
                    f"{label:44s} | {tot_n:5.2f}/{tot_o:5.2f} {spct:4.1f}% | {g5_n:2d}/{g5_o:2d} {g1_n:2d}/{g1_o:2d} | "
                    f"{max_n:4.0f}/{max_o:4.0f} | {sum_hold_add:6.1f}s {tot_done:8d}p {max_ex_ram:5d}    0.0s"
                )

    (OUT_DIR / "eval_preworld_chain.json").write_text(json.dumps(out, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
