"""
Sant-VI Frente 02 R2 — Corrected Chronological Offline Replay, Calibration Separation,
Rust-vs-Replay Selector Equivalence Audit, and Factual `here=false` Audit.

Addresses every analytical finding from 02-pso/PARECER-COORDENACAO.md:
  1. Strict admission/completion scheduling: ONLY jobs with `end <= budget` count as
     ready before world entry; jobs with `start < budget < end` are tracked as in-flight
     overrun (`in_flight_count`, `overrun_wall_ms`, `overrun_cpu_ms`, `transient_workers`).
  2. Prospective duration calibration strictly from Fase 3.1 (`pso-52.csv` + `catalog_31.tsv`,
     zero 3.2 validation data) compared side-by-side with Retrospective calibration (R1+B,
     explicitly marked retrospective).
  3. Evaluates all four policies: C0 (FRONTIER=0), C1 (FRONTIER=640), PW_EXCL (exclusive
     PREWARM=640, FRONTIER=0 as implemented in R2 resident.rs), and BOTH (FRONTIER=640 +
     PREWARM=640 simultaneous).
  4. Reports deltas against BOTH historical raw union AND simulated Control C1, preserving
     explicit >500ms/>1000ms counts and distinguishing isolated per-session cold starts
     (Mode A) from simulated shared-cache chronological chains (Mode B1/B2).
  5. Verifies exact key-for-key, order-for-order equivalence between Rust `prewarm::select`
     (integer floor score + cull/bake counts) and Python replay on real catalogs (`offline-plan`
     and `seed32`), including float vs integer rounding check.
  6. Factual per-session audit of `here=false` waits without overclaiming OS priority inversion.

Outputs: S:/Sant-VI-dev/engenharia/03a-submissao/evidence/replay_r2.json
"""

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso-r2")
DATA = W / "data"
EVID = Path(__file__).resolve().parent / "evidence"
AUDIT32 = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
FASE32_OFFLINE = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
PSO52_CSV = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813/pso-52.csv")

RUNS_32 = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]

# Observed startup mandatory queue & pre-world menu windows in 3.2 logs (ms)
REAL_MAND_MS = {
    "R1": 84_000.0,
    "R2": 58_000.0,
    "B": 120_000.0,
    "UI1": 18_000.0,
    "UI2": 14_000.0,
    "UIW": 15_000.0,
    "U": 15_000.0,
    "I": 15_000.0,
}
REAL_PREWORLD_MS = {
    "R1": 65_000.0,
    "R2": 65_000.0,
    "B": 125_000.0,
    "UI1": 75_000.0,
    "UI2": 50_000.0,
    "UIW": 55_000.0,
    "U": 50_000.0,
    "I": 50_000.0,
}


def load_catalog(path: Path):
    rows = []
    by_key = {}
    by_qk = {}
    with path.open(encoding="utf-8") as f:
        hdr = f.readline().rstrip("\n").split("\t")
        for line in f:
            parts = line.rstrip("\n").split("\t")
            r = dict(zip(hdr, parts))
            r["index"] = int(r["idx"])
            r["total_bytes"] = int(r["total_bytes"])
            r["all_present"] = r["all_present"] == "1"
            r["is_compute"] = r["is_compute"] == "1"
            r["shape_hash"] = r["shape"]
            r["stage_list"] = [s for s in r["stages"].split(",") if s]
            r["n_shaders"] = len(r["stage_list"])
            r["prog_key"] = (r["stages"], r["hashes"])
            r["is_mesh_pixel"] = len(r["stage_list"]) == 2 and set(r["stage_list"]) == {"mesh", "pixel"}
            rows.append(r)
            if r["key"] not in by_key:
                by_key[r["key"]] = r
            if r.get("quad_key") and r["quad_key"] not in by_qk:
                by_qk[r["quad_key"]] = r
    return rows, by_key, by_qk


def load_s3_plan(path: Path):
    plan_b, plan_q = set(), set()
    lines = path.read_text(encoding="utf-8").splitlines()
    for line in lines[1:]:
        parts = line.split()
        if len(parts) == 2:
            if parts[1] == "0":
                plan_b.add(parts[0])
            elif parts[1] == "1":
                plan_q.add(parts[0])
    return plan_b, plan_q


def load_selection_refill(path: Path):
    refill = set()
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            f = line.split()
            if len(f) >= 2 and f[0] == "refill":
                refill.add(f[1])
    return refill


def merged(intervals):
    if not intervals:
        return []
    s = sorted(intervals)
    out = [s[0]]
    for a, b in s[1:]:
        if a <= out[-1][1]:
            out[-1] = (out[-1][0], max(out[-1][1], b))
        else:
            out.append((a, b))
    return out


def overlap_us(a, b, spans):
    tot = 0.0
    for x, y in spans:
        lo = a if a > x else x
        hi = b if b < y else y
        if hi > lo:
            tot += hi - lo
    return tot


# ---------------------------------------------------------------------------
# 1. Exact Rust-compatible selectors (frontier & prewarm) + equivalence audit
# ---------------------------------------------------------------------------
def select_frontier_py(rows, plan_keys, drawn, quad, limit=640):
    if limit == 0:
        return []
    seen = set()
    programs = set()
    entries = []
    shapes = defaultdict(lambda: [0, 0])  # [total, known]
    for r in rows:
        if r["is_compute"] or r["n_shaders"] == 0 or not r["all_present"] or not r["shape_hash"]:
            continue
        k = r["key"]
        if k in seen:
            continue
        seen.add(k)
        known = (k in plan_keys) or (k in drawn) or (k in quad)
        first = r["prog_key"] not in programs
        programs.add(r["prog_key"])
        sh = r["shape_hash"]
        shapes[sh][0] += 1
        if known:
            shapes[sh][1] += 1
        entries.append((r, known, first))
    picked = []
    for r, known, first in entries:
        if known or not first:
            continue
        tot, kn = shapes[r["shape_hash"]]
        # Frontier rule (frontier.rs): g.known * 32 < g.total
        if kn * 32 >= tot:
            continue
        picked.append((r["key"], r["index"], r))
    picked.sort(key=lambda x: (x[0], x[1]))
    return [x[2] for x in picked[:limit]]


def select_prewarm_py(rows, plan_keys, drawn, quad, limit=640, use_float=False):
    if limit == 0:
        return []
    seen = set()
    programs = set()
    entries = []
    shapes = defaultdict(lambda: [0, 0])
    for r in rows:
        if r["is_compute"] or r["n_shaders"] == 0 or not r["all_present"] or not r["shape_hash"]:
            continue
        k = r["key"]
        if k in seen:
            continue
        seen.add(k)
        known = (k in plan_keys) or (k in drawn) or (k in quad)
        first = r["prog_key"] not in programs
        programs.add(r["prog_key"])
        sh = r["shape_hash"]
        shapes[sh][0] += 1
        if known:
            shapes[sh][1] += 1
        entries.append((r, known, first, r["is_mesh_pixel"]))
    scored = []
    for r, known, first, is_mp in entries:
        if known or not first or not is_mp or r["total_bytes"] == 0:
            continue
        tot, kn = shapes[r["shape_hash"]]
        if kn < 10 or tot == 0:
            continue
        b = r["total_bytes"]
        score = (kn / tot) * (b * b) if use_float else (kn * b * b) // tot
        scored.append((score, r["key"], r["index"], r, kn, tot))
    scored.sort(key=lambda x: (-x[0], x[1], x[2]))
    return scored[:limit]


def verify_rust_equiv(dataset_name, tsv_path: Path, catalog_path: Path, plan_path: Path, drawn_path: Path, quad_path: Path, sel_tsv_path=None):
    rows, _, _ = load_catalog(catalog_path)
    pb, pq = load_s3_plan(plan_path)
    plan_keys = pb | pq
    if sel_tsv_path is not None:
        plan_keys |= load_selection_refill(sel_tsv_path)
    drawn = {l.strip() for l in drawn_path.read_text(encoding="utf-8").splitlines() if l.strip()}
    quad = {l.strip() for l in quad_path.read_text(encoding="utf-8").splitlines() if l.strip()}

    py_int = select_prewarm_py(rows, plan_keys, drawn, quad, limit=640, use_float=False)
    py_flt = select_prewarm_py(rows, plan_keys, drawn, quad, limit=640, use_float=True)

    rust_rows = list(csv.DictReader(tsv_path.open(encoding="utf-8"), delimiter="\t"))
    rust_keys = [r["key"] for r in rust_rows]
    rust_scores = [int(r["score"]) for r in rust_rows]
    cull_hits = sum(int(r["cull"]) for r in rust_rows)
    bake_hits = sum(int(r["bake"]) for r in rust_rows)

    int_keys = [x[1] for x in py_int]
    int_scores = [x[0] for x in py_int]
    flt_keys = [x[1] for x in py_flt]

    exact_rank_matches_int = sum(1 for a, b in zip(rust_keys, int_keys) if a == b)
    exact_score_matches_int = sum(1 for a, b in zip(rust_scores, int_scores) if a == b)
    exact_rank_matches_flt = sum(1 for a, b in zip(rust_keys, flt_keys) if a == b)
    set_overlap_int = len(set(rust_keys) & set(int_keys))
    set_overlap_flt = len(set(rust_keys) & set(flt_keys))

    first_diff_int = next((i for i, (a, b) in enumerate(zip(rust_keys, int_keys)) if a != b), None)
    first_diff_flt = next((i for i, (a, b) in enumerate(zip(rust_keys, flt_keys)) if a != b), None)

    return dict(
        dataset=dataset_name,
        rust_count=len(rust_keys),
        py_int_count=len(int_keys),
        exact_rank_matches_int=exact_rank_matches_int,
        exact_score_matches_int=exact_score_matches_int,
        set_overlap_int=set_overlap_int,
        first_diff_int=first_diff_int,
        exact_rank_matches_flt=exact_rank_matches_flt,
        set_overlap_flt=set_overlap_flt,
        first_diff_flt=first_diff_flt,
        rust_cull_hits_in_top640=cull_hits,
        rust_bake_hits_in_top640=bake_hits,
    )


# ---------------------------------------------------------------------------
# 2. Calibration models: Prospective (3.1 ONLY) vs Retrospective (3.2 R1+B)
# ---------------------------------------------------------------------------
def build_calibrations(by_key31, parsed32, by_key32):
    # A. Prospective (strictly Fase 3.1 pso-52.csv + catalog_31.tsv, ZERO 3.2 data!)
    buckets_31 = defaultdict(list)
    all_31 = []
    with PSO52_CSV.open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r.get("quad") != "0":
                continue
            k = r["base"]
            cold_ms = float(r["cold"]) / 1000.0
            if k in by_key31 and cold_ms > 0:
                tb = by_key31[k]["total_bytes"]
                all_31.append((tb, cold_ms))
                b_idx = min(4, tb // 10_000)
                buckets_31[b_idx].append(cold_ms)

    # Fit simple monotonic bucket model strictly from 3.1 (fallback to linear bytes/ms if upper bucket has <2 samples)
    slope_31 = sum(ms for _, ms in all_31) / max(1.0, sum(tb for tb, _ in all_31))
    prosp_table = {}
    for bi in range(5):
        vals = buckets_31.get(bi, [])
        if len(vals) >= 2:
            prosp_table[bi] = statistics.median(vals)
        else:
            # Linear extrapolation strictly from 3.1 median ms/byte (upper midpoint)
            mid_bytes = bi * 10_000 + 5_000
            prosp_table[bi] = max(prosp_table.get(bi - 1, 150.0), mid_bytes * slope_31)

    # B. Retrospective (Fase 3.2 R1+B cold base creates — explicitly marked retrospective)
    buckets_32 = defaultdict(list)
    for n in ("R1", "B"):
        for c in parsed32[n]["cre"]:
            if c["ahead"] == "false" and c["quad"] == "false" and float(c["cold_us"]) > 0:
                k = c["base"]
                if k in by_key32:
                    tb = by_key32[k]["total_bytes"]
                    buckets_32[min(4, tb // 10_000)].append(float(c["cold_us"]) / 1000.0)
    retro_table = {bi: statistics.median(vals) if vals else 300.0 for bi, vals in buckets_32.items()}
    for bi in range(5):
        retro_table.setdefault(bi, 300.0)

    def make_fn(table):
        def dur_ms(total_bytes):
            return table[min(4, int(total_bytes) // 10_000)]
        return dur_ms

    return (
        dict(
            prospective_31=dict(
                source="Fase 3.1 pso-52.csv + catalog_31.tsv (strictly out-of-sample, 0 data from 3.2)",
                bucket_counts={str(bi): len(buckets_31.get(bi, [])) for bi in range(5)},
                bucket_ms={str(bi): round(prosp_table[bi], 2) for bi in range(5)},
                slope_ms_per_kb=round(slope_31 * 1000.0, 2),
            ),
            retrospective_32=dict(
                source="Fase 3.2 R1+B cold base creates (RETROSPECTIVE on validation set)",
                bucket_counts={str(bi): len(buckets_32.get(bi, [])) for bi in range(5)},
                bucket_ms={str(bi): round(retro_table[bi], 2) for bi in range(5)},
            ),
        ),
        make_fn(prosp_table),
        make_fn(retro_table),
    )


# ---------------------------------------------------------------------------
# 3. Strict admission/completion/overrun worker simulator (Fixing Finding #2)
# ---------------------------------------------------------------------------
def simulate_workers_strict(durations_ms, workers=6, time_budget_ms=None):
    """
    Matches Rust worker pop semantics (`!world_active()` checked before pop):
      - Admits job `i` on earliest free worker `j` iff `free[j] < time_budget_ms`.
      - `start = free[j]`, `end = start + d`.
      - If `time_budget_ms is None` or `end <= time_budget_ms`:
            job `i` completed BEFORE deadline -> `ready_idx`.
      - Else (`start < time_budget_ms < end`):
            job `i` is IN-FLIGHT at deadline (`Create` cannot be preempted) ->
            excluded from `ready_idx` and recorded in `in_flight` with exact
            overrun `end - time_budget_ms`.
    """
    free = [0.0] * workers
    ready_idx = []
    in_flight = []  # (idx, start, end, overrun_ms)
    for i, d in enumerate(durations_ms):
        j = free.index(min(free))
        if time_budget_ms is not None and free[j] >= time_budget_ms:
            break
        start = free[j]
        end = start + d
        free[j] = end
        if time_budget_ms is None or end <= time_budget_ms:
            ready_idx.append(i)
        else:
            in_flight.append((i, start, end, end - time_budget_ms))
    wall_ms = max(free) if free else 0.0
    overrun_wall_ms = max((x[3] for x in in_flight), default=0.0)
    overrun_cpu_ms = sum(x[3] for x in in_flight)
    return dict(
        wall_ms=wall_ms,
        ready_idx=ready_idx,
        in_flight=in_flight,
        in_flight_count=len(in_flight),
        overrun_wall_ms=overrun_wall_ms,
        overrun_cpu_ms=overrun_cpu_ms,
    )


def eval_session_waits(parsed, primary_spans, primary_block_idx, n, res_set, warm_set, blob_us=30_000.0):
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


def run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_fn, blob_us=30_000.0, win_cap_ms=None):
    """
    Policies evaluated:
      - C0: FRONTIER=0, PREWARM=0
      - C1: FRONTIER=640 (60s hold cutoff), PREWARM=0  [Control 3.2]
      - PW_EXCL_4w: FRONTIER=0, PREWARM=640 (4w pre-world, warm-blob-only)
      - PW_EXCL_6w: FRONTIER=0, PREWARM=640 (6w pre-world, warm-blob-only)  [R2 exclusive]
      - BOTH_6w: FRONTIER=640 (60s hold cutoff) + PREWARM=640 (6w pre-world) [simultaneous]
    """
    policies = [
        ("C0_FRONTIER0", False, False, 6),
        ("C1_CTRL_FRONTIER640", True, False, 6),
        ("PW_EXCL_4w", False, True, 4),
        ("PW_EXCL_6w", False, True, 6),
        ("BOTH_FRONTIER640_PREWARM6w", True, True, 6),
    ]

    modes = [
        ("MODE_A_ISOLATED_COLD_ALL8", None, "isolated_per_session_cold_cache"),
        ("MODE_B1_SHARED_CHAIN_0175fa2", ["B", "UI1", "UI2", "UIW", "U", "I"], "simulated_shared_cache_chain"),
        ("MODE_B2_SHARED_CHAIN_REFLEX", ["R1", "R2"], "simulated_shared_cache_chain"),
    ]

    out = {}
    for mname, chain, cache_model in modes:
        out[mname] = {"cache_model": cache_model, "policies": {}}
        for pname, use_frontier, use_prewarm, pw_workers in policies:
            if chain is None:
                # Independent cold start per session
                kb0 = plan_b | drawn0 | quads0
                kq0 = plan_q | quads0
                mand0 = kb0 | {by_key32[k]["quad_key"] for k in kq0 if k in by_key32}
                front_rows = select_frontier_py(cat32, plan_b | plan_q, drawn0, quads0, 640) if use_frontier else []
                pw_rows = [x[3] for x in select_prewarm_py(cat32, plan_b | plan_q, drawn0, quads0, 640)] if use_prewarm else []
                front_durs = [dur_fn(r["total_bytes"]) for r in front_rows]
                pw_durs = [dur_fn(r["total_bytes"]) for r in pw_rows]

                tot_o = tot_n = 0.0
                g5_o = g5_n = g1_o = g1_n = 0
                max_o = max_n = 0.0
                hold_add_sum = 0.0
                max_overrun_wall = 0.0
                sum_overrun_cpu = 0.0
                max_in_flight = 0
                max_ex_ram_psos = 0
                b_ready = 0

                for n in RUNS_32:
                    res_s = set(mand0)
                    warm_s = set()
                    if use_frontier:
                        fbud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                        fsim = simulate_workers_strict(front_durs, workers=6, time_budget_ms=fbud)
                        hold_add_sum += min(fsim["wall_ms"], fbud) / 1000.0
                        for idx in fsim["ready_idx"]:
                            res_s.add(front_rows[idx]["key"])
                        max_ex_ram_psos = max(max_ex_ram_psos, len(fsim["ready_idx"]))
                    if use_prewarm:
                        pbud = REAL_PREWORLD_MS[n] if win_cap_ms is None else min(REAL_PREWORLD_MS[n], win_cap_ms)
                        psim = simulate_workers_strict(pw_durs, workers=pw_workers, time_budget_ms=pbud)
                        for idx in psim["ready_idx"]:
                            warm_s.add(pw_rows[idx]["key"])
                        if n == "B":
                            b_ready = len(psim["ready_idx"])
                        max_in_flight = max(max_in_flight, psim["in_flight_count"])
                        max_overrun_wall = max(max_overrun_wall, psim["overrun_wall_ms"])
                        sum_overrun_cpu += psim["overrun_cpu_ms"]

                    ev = eval_session_waits(parsed, primary_spans, primary_block_idx, n, res_s, warm_s, blob_us)
                    tot_o += ev["orig_s"]
                    tot_n += ev["new_s"]
                    g5_o += ev["gt500"][0]
                    g5_n += ev["gt500"][1]
                    g1_o += ev["gt1000"][0]
                    g1_n += ev["gt1000"][1]
                    max_o = max(max_o, ev["max_ms"][0])
                    max_n = max(max_n, ev["max_ms"][1])

                out[mname]["policies"][pname] = dict(
                    orig_raw_s=round(tot_o, 3),
                    new_s=round(tot_n, 3),
                    saved_vs_raw_pct=round(100.0 * (tot_o - tot_n) / max(1e-9, tot_o), 2),
                    gt500=[g5_o, g5_n],
                    gt1000=[g1_o, g1_n],
                    max_ms=[round(max_o, 1), round(max_n, 1)],
                    hold_add_sum_s=round(hold_add_sum, 2),
                    retained_extra_psos_max=max_ex_ram_psos,
                    transient_prewarm_workers=pw_workers if use_prewarm else 0,
                    b_ready_before_world=b_ready,
                    in_flight_at_world_max=max_in_flight,
                    in_world_overrun_wall_max_ms=round(max_overrun_wall, 1),
                    in_world_overrun_cpu_sum_ms=round(sum_overrun_cpu, 1),
                )
            else:
                # Simulated shared-cache chronological chain
                drawn = set(drawn0)
                quads = set(quads0)
                warm_manifest = set()
                tot_o = tot_n = 0.0
                g5_o = g5_n = g1_o = g1_n = 0
                max_o = max_n = 0.0
                hold_add_sum = 0.0
                max_overrun_wall = 0.0
                sum_overrun_cpu = 0.0
                max_in_flight = 0
                max_ex_ram_psos = 0
                total_newly_warmed = 0

                for sidx, n in enumerate(chain):
                    kb = plan_b | drawn | quads
                    kq = plan_q | quads
                    mand = kb | {by_key32[k]["quad_key"] for k in kq if k in by_key32}
                    res_s = set(mand)
                    warm_s = set(warm_manifest)

                    if use_frontier:
                        frows = select_frontier_py(cat32, plan_b | plan_q, drawn, quads, 640)
                        fdurs = []
                        for r in frows:
                            ek = r["key"]
                            if ek in warm_manifest:
                                fdurs.append(blob_us / 1000.0)
                            else:
                                fdurs.append(dur_fn(r["total_bytes"]) if sidx == 0 else min(dur_fn(r["total_bytes"]), 196.0))
                        fbud = max(0.0, 60_000.0 - REAL_MAND_MS[n])
                        fsim = simulate_workers_strict(fdurs, workers=6, time_budget_ms=fbud)
                        # Frontier runs during hold window; any in-flight finishes before hold ends
                        hold_add_sum += fsim["wall_ms"] / 1000.0
                        for idx in fsim["ready_idx"]:
                            ek = frows[idx]["key"]
                            res_s.add(ek)
                            if ek not in warm_manifest:
                                total_newly_warmed += 1
                            warm_manifest.add(ek)
                        max_ex_ram_psos = max(max_ex_ram_psos, len(fsim["ready_idx"]))

                    if use_prewarm:
                        prows = [x[3] for x in select_prewarm_py(cat32, plan_b | plan_q, drawn, quads, 640)]
                        pdurs = []
                        for r in prows:
                            ek = r["key"]
                            if ek in warm_manifest:
                                pdurs.append(0.01)  # manifest skip undescribed
                            else:
                                pdurs.append(dur_fn(r["total_bytes"]) if sidx == 0 else min(dur_fn(r["total_bytes"]), 196.0))
                        pbud = REAL_PREWORLD_MS[n] if win_cap_ms is None else min(REAL_PREWORLD_MS[n], win_cap_ms)
                        psim = simulate_workers_strict(pdurs, workers=pw_workers, time_budget_ms=pbud)
                        # STRICT: only completed-before-world jobs are ready for session n!
                        for idx in psim["ready_idx"]:
                            ek = prows[idx]["key"]
                            if ek not in warm_manifest:
                                total_newly_warmed += 1
                            warm_s.add(ek)
                            warm_manifest.add(ek)
                        max_in_flight = max(max_in_flight, psim["in_flight_count"])
                        max_overrun_wall = max(max_overrun_wall, psim["overrun_wall_ms"])
                        sum_overrun_cpu += psim["overrun_cpu_ms"]
                        # In-flight jobs finish asynchronously in session n and persist to manifest AFTER session n
                        inflight_after = [prows[x[0]]["key"] for x in psim["in_flight"]]
                    else:
                        inflight_after = []

                    ev = eval_session_waits(parsed, primary_spans, primary_block_idx, n, res_s, warm_s, blob_us)
                    tot_o += ev["orig_s"]
                    tot_n += ev["new_s"]
                    g5_o += ev["gt500"][0]
                    g5_n += ev["gt500"][1]
                    g1_o += ev["gt1000"][0]
                    g1_n += ev["gt1000"][1]
                    max_o = max(max_o, ev["max_ms"][0])
                    max_n = max(max_n, ev["max_ms"][1])

                    # Persist in-flight completions and observed demand strictly AFTER evaluating session n
                    for ek in inflight_after:
                        if ek not in warm_manifest:
                            total_newly_warmed += 1
                        warm_manifest.add(ek)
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

                out[mname]["policies"][pname] = dict(
                    orig_raw_s=round(tot_o, 3),
                    new_s=round(tot_n, 3),
                    saved_vs_raw_pct=round(100.0 * (tot_o - tot_n) / max(1e-9, tot_o), 2),
                    gt500=[g5_o, g5_n],
                    gt1000=[g1_o, g1_n],
                    max_ms=[round(max_o, 1), round(max_n, 1)],
                    hold_add_sum_s=round(hold_add_sum, 2),
                    retained_extra_psos_max=max_ex_ram_psos,
                    transient_prewarm_workers=pw_workers if use_prewarm else 0,
                    newly_warmed_total=total_newly_warmed,
                    in_flight_at_world_max=max_in_flight,
                    in_world_overrun_wall_max_ms=round(max_overrun_wall, 1),
                    in_world_overrun_cpu_sum_ms=round(sum_overrun_cpu, 1),
                )

        # Add explicit differential vs Control C1 for every policy in this mode
        c1_new = out[mname]["policies"]["C1_CTRL_FRONTIER640"]["new_s"]
        for pname, rec in out[mname]["policies"].items():
            diff_s = round(c1_new - rec["new_s"], 3)
            rec["ctrl_c1_s"] = c1_new
            rec["saved_vs_c1_s"] = diff_s
            rec["saved_vs_c1_pct"] = round(100.0 * diff_s / max(1e-9, c1_new), 2)
    return out


# ---------------------------------------------------------------------------
# 4. Factual `here=false` audit (Fixing Finding #1 documentation)
# ---------------------------------------------------------------------------
def audit_here_false(parsed):
    import re
    ansi = re.compile(r"\x1b\[[0-9;]*m")
    wait_re = re.compile(r"S3 wait\s+key=([0-9a-f]+)\s+frame=(\d+)\s+wait_us=(\d+)\s+here=(true|false)")
    out = {}
    any_case_sessions = 0
    gt50_sessions = 0
    for n in RUNS_32:
        err_path = AUDIT32 / n / "play.err"
        durs_ms = []
        if err_path.is_file():
            for raw in err_path.open(encoding="utf-8", errors="replace"):
                if "S3 wait" not in raw:
                    continue
                line = ansi.sub("", raw)
                m = wait_re.search(line)
                if m and m.group(4) == "false":
                    durs_ms.append(int(m.group(3)) / 1000.0)
        durs_ms.sort(reverse=True)
        gt50 = [x for x in durs_ms if x > 50.0]
        if durs_ms:
            any_case_sessions += 1
        if gt50:
            gt50_sessions += 1
        out[n] = dict(
            here_false_count=len(durs_ms),
            gt_50ms_count=len(gt50),
            max_ms=round(durs_ms[0], 1) if durs_ms else 0.0,
            top3_ms=[round(x, 1) for x in durs_ms[:3]],
        )
    return dict(
        note=(
            "Factual count of `S3 wait` lines with `here=false` in play.err. `here=false` means "
            "only that the calling draw thread did not compile the PSO locally; logs do not "
            "identify which thread was compiling or measure OS scheduler priority inversion."
        ),
        sessions_with_any_here_false=any_case_sessions,
        sessions_with_here_false_gt50ms=gt50_sessions,
        per_session=out,
    )


def main():
    cat32, by_key32, by_qk32 = load_catalog(DATA / "catalog_seed_88588.tsv")
    _, by_key31, _ = load_catalog(DATA / "catalog_31.tsv")
    plan_b, plan_q = load_s3_plan(AUDIT32 / "resident.s3")
    drawn0 = {l.strip() for l in (DATA / "seed32-drawn-pipelines.txt").read_text(encoding="utf-8").splitlines() if l.strip()}
    quads0 = {l.strip() for l in (DATA / "seed32-quad-pipelines.txt").read_text(encoding="utf-8").splitlines() if l.strip()}

    parsed = json.loads((AUDIT32 / "parsed.json").read_text(encoding="utf-8"))
    with (AUDIT32 / "blocos.csv").open(encoding="utf-8-sig") as f:
        blocos = list(csv.DictReader(f))
    primary_spans = defaultdict(list)
    primary_block_idx = defaultdict(set)
    for b in blocos:
        if b["primary"] == "True":
            primary_spans[b["n"]].append((int(b["start"]), int(b["end"])))
            primary_block_idx[b["n"]].add(int(b["i"]))

    # 1. Rust vs Python selector equivalence on BOTH real catalogs
    equiv = {
        "offline-plan": verify_rust_equiv(
            "offline-plan",
            EVID / "rust-prewarm-offline-plan.tsv",
            DATA / "catalog_31.tsv",
            FASE32_OFFLINE / "resident.s3",
            FASE32_OFFLINE / "drawn-pipelines.txt",
            FASE32_OFFLINE / "quad-pipelines.txt",
            FASE32_OFFLINE / "selection.tsv",
        ),
        "seed32": verify_rust_equiv(
            "seed32",
            EVID / "rust-prewarm-seed32.tsv",
            DATA / "catalog_seed_88588.tsv",
            AUDIT32 / "resident.s3",
            DATA / "seed32-drawn-pipelines.txt",
            DATA / "seed32-quad-pipelines.txt",
            None,
        ),
    }

    # 2. Calibrations: Prospective (3.1 only) vs Retrospective (3.2 R1+B)
    calib_meta, dur_prosp_31, dur_retro_32 = build_calibrations(by_key31, parsed, by_key32)

    # 3. Run full policy suite under BOTH calibrations + sensitivity (65ms blob, 30s fast-click)
    sim_prosp_31 = run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_prosp_31, blob_us=30_000.0)
    sim_retro_32 = run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_retro_32, blob_us=30_000.0)
    sim_prosp_65ms = run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_prosp_31, blob_us=65_000.0)
    sim_prosp_30s = run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_prosp_31, blob_us=30_000.0, win_cap_ms=30_000.0)
    sim_retro_30s = run_policy_suite(cat32, by_key32, by_qk32, plan_b, plan_q, drawn0, quads0, parsed, primary_spans, primary_block_idx, dur_retro_32, blob_us=30_000.0, win_cap_ms=30_000.0)

    # 4. Factual `here=false` audit
    here_false = audit_here_false(parsed)

    result = dict(
        rust_selector_equivalence=equiv,
        calibrations=calib_meta,
        simulation_prospective_31_nominal=sim_prosp_31,
        simulation_retrospective_32_nominal=sim_retro_32,
        simulation_prospective_31_blob65ms=sim_prosp_65ms,
        simulation_prospective_31_fastclick30s=sim_prosp_30s,
        simulation_retrospective_32_fastclick30s=sim_retro_30s,
        here_false_audit=here_false,
    )
    (EVID / "replay_r2.json").write_text(json.dumps(result, indent=2), encoding="utf-8")

    print("=== 1. RUST vs PYTHON SELECTOR EQUIVALENCE ===")
    for k, v in equiv.items():
        print(
            f"  {k:14s}: rust={v['rust_count']} int_rank_match={v['exact_rank_matches_int']}/{v['rust_count']} "
            f"int_score_match={v['exact_score_matches_int']}/{v['rust_count']} "
            f"flt_rank_match={v['exact_rank_matches_flt']}/{v['rust_count']} "
            f"cull={v['rust_cull_hits_in_top640']} bake={v['rust_bake_hits_in_top640']}"
        )

    print("\n=== 2. CALIBRATION TABLES ===")
    print("  Prospective 3.1 (out-of-sample):", calib_meta["prospective_31"]["bucket_ms"], "counts:", calib_meta["prospective_31"]["bucket_counts"])
    print("  Retrospective 3.2 (R1+B):       ", calib_meta["retrospective_32"]["bucket_ms"], "counts:", calib_meta["retrospective_32"]["bucket_counts"])

    for label, sim in [
        ("PROSPECTIVE 3.1 (out-of-sample)", sim_prosp_31),
        ("RETROSPECTIVE 3.2 (R1+B)", sim_retro_32),
    ]:
        print(f"\n=== 3. REPLAY [{label}] ===")
        for mname, mdata in sim.items():
            print(f"  -- {mname} ({mdata['cache_model']}) --")
            for pname, p in mdata["policies"].items():
                print(
                    f"    {pname:28s}: {p['new_s']:5.2f}s (vsC1 {p['saved_vs_c1_s']:+5.2f}s / {p['saved_vs_c1_pct']:+5.1f}%, vsRaw {p['saved_vs_raw_pct']:4.1f}%) "
                    f"| >500={p['gt500'][1]}/{p['gt500'][0]} max={p['max_ms'][1]:4.0f}ms "
                    f"| hold={p['hold_add_sum_s']:5.1f}s ramPSOs={p['retained_extra_psos_max']:3d} "
                    f"| inflight={p['in_flight_at_world_max']} overrunWall={p['in_world_overrun_wall_max_ms']:6.1f}ms overrunCPU={p['in_world_overrun_cpu_sum_ms']:7.1f}ms"
                )

    print("\n=== 4. FACTUAL `here=false` AUDIT ===")
    print(f"  sessions_with_any={here_false['sessions_with_any_here_false']}/8, sessions_with_gt50ms={here_false['sessions_with_here_false_gt50ms']}/8")
    for n, v in here_false["per_session"].items():
        print(f"    {n:4s}: count={v['here_false_count']:2d} gt50ms={v['gt_50ms_count']:2d} max={v['max_ms']:6.1f}ms")


if __name__ == "__main__":
    main()
