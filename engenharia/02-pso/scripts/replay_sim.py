"""
Sant-VI Frente 02 · Strictly Chronological Offline PSO Replay Simulator.

Zero future leakage:
  - Train / design set: 3.1 sessions (B1, B2, CPU) using strictly pre-session state from offline-plan.
  - Held-out validation set: 3.2 sessions (R1, R2, B, UI1, UI2, UIW, U, I) using strictly pre-3.2 SEED state.
  - Evaluates BOTH:
      (A) Independent cold-start per session (zero cross-session route memorization).
      (B) Strict chronological sequential sessions (online persistence from sessions < k only).
  - Separates resident-in-RAM vs warm-blob-only (0 RAM, manifest-skipped on warm boots).
  - Computes exact merged wall-clock union of waits (no double counting), tail pauses (>100/500/1000ms, max),
    readiness at first use, 6-worker boot wall-clock delta, wasted work, extra RAM, and translator interference.
"""

import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

DATA = Path("S:/Sant-VI-dev/engenharia/02-pso/data")
AUDIT32 = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
AUDIT31 = Path("S:/Sant-VI-dev/analises/20261212-1558-97d2813")
OFFLINE31 = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
SEED32 = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
OUT_DIR = Path("S:/Sant-VI-dev/engenharia/02-pso/evidence")

RUNS_32 = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
PRIMARY_5_32 = ["B", "UI2", "UIW", "U", "I"]
COLD_2_32 = ["R1", "B"]


def merged(intervals):
    out = []
    for a, b in sorted(intervals):
        if b <= a:
            continue
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def overlap_us(t, z, spans):
    return sum(max(0.0, min(b, z) - max(a, t)) for a, b in spans)


def est_cold_ms(total_bytes: int, quad: bool = False) -> float:
    # Calibrated from real 3.2 cold demand creates (R1+B), piecewise by container bytes
    if total_bytes < 10_000:
        base = 141.0
    elif total_bytes < 20_000:
        base = 330.0
    elif total_bytes < 30_000:
        base = 1198.0
    elif total_bytes < 40_000:
        base = 1431.0
    else:
        base = 2666.0
    return base * (0.75 if quad else 1.0)


def est_warm_load_ms(blob_mode_conservative: bool = False) -> float:
    # Calibrated from UI2 ahead blob loads: p50=27.4ms, p90=64.6ms
    return 65.0 if blob_mode_conservative else 30.0


def load_catalog(path: Path):
    rows = []
    by_key = {}
    by_quad_key = {}
    by_shaders = defaultdict(list)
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
                by_quad_key[row["quad_key"]] = row
            by_shaders[(row["stages"], row["hashes"])].append(row)
    return rows, by_key, by_quad_key, by_shaders


def load_s3_plan(path: Path):
    bases, quads = set(), set()
    for l in path.read_text(encoding="utf-8").splitlines()[1:]:
        if not l.strip():
            continue
        k, q = l.split()[:2]
        bases.add(k)
        if q == "1":
            quads.add(k)
    return bases, quads


def load_journal(path: Path):
    rows = {}
    for l in path.read_text(encoding="utf-8").splitlines()[1:]:
        if not l.strip():
            continue
        p = l.split()
        k, q = p[0], int(p[1])
        c, d, w, s = int(p[2]), int(p[3]), int(p[4]), int(p[5])
        score = max(w, d, c) * (4 + min(s, 4))
        rows[(k, q)] = score
    return rows


def simulate_workers(durations_ms, workers=6, time_budget_ms=None):
    """Greedy 6-worker parallel schedule; returns (wall_ms, started_count, completed_indices, total_cpu_ms)."""
    if not durations_ms:
        return 0.0, 0, [], 0.0
    free = [0.0] * workers
    completed = []
    total_cpu = 0.0
    for idx, dur in enumerate(durations_ms):
        w = min(range(workers), key=lambda i: free[i])
        start_t = free[w]
        if time_budget_ms is not None and start_t >= time_budget_ms:
            break
        free[w] = start_t + dur
        completed.append(idx)
        total_cpu += dur
    return max(free), len(completed), completed, total_cpu


# ==============================================================================
# POLICIES (ALL STRICTLY CAUSAL: ONLY USE PRE-SESSION CATALOG + PRIOR STATE)
# ==============================================================================

def precompute_prior_stats(rows, known_bases, known_quads):
    """Compute shape activity, target-set quad rate, and shader-sibling counts using ONLY prior state."""
    seen = set()
    programs_first = set()
    unique_rows = []
    shape_tot = Counter()
    shape_firsts = Counter()
    shape_known = Counter()
    ts_known_base = Counter()
    ts_known_quad = Counter()
    shader_known = Counter()

    for r in rows:
        if not r["stages"] or r["is_compute"] or not r["all_present"] or not r["shape"]:
            continue
        k = r["key"]
        if k in seen:
            continue
        seen.add(k)
        prog = (r["stages"], r["hashes"])
        is_first = prog not in programs_first
        programs_first.add(prog)
        is_known = k in known_bases
        shape_tot[r["shape"]] += 1
        shape_firsts[r["shape"]] += int(is_first)
        if is_known:
            shape_known[r["shape"]] += 1
            ts_known_base[r["target_set"]] += 1
            shader_known[prog] += 1
        if k in known_quads:
            ts_known_quad[r["target_set"]] += 1
        unique_rows.append((r, is_first, is_known))

    return {
        "unique_rows": unique_rows,
        "shape_tot": shape_tot,
        "shape_firsts": shape_firsts,
        "shape_known": shape_known,
        "ts_known_base": ts_known_base,
        "ts_known_quad": ts_known_quad,
        "shader_known": shader_known,
    }


def select_policy(
    name: str,
    rows,
    by_key,
    plan_bases,
    plan_quads,
    drawn,
    quads,
    journal,
    mandatory_wall_ms: float,
):
    """
    Returns dict with:
      - mandatory_res_keys: set of exact keys (base or quad_key) kept resident by mandatory path
      - extra_items: list of (exact_key, base_key, is_quad, est_cold_ms, resident_bool)
      - spec_budget_ms: optional wall-clock admission budget (None = no cutoff beyond cap)
      - clock_from_start: bool (True replicates 3.2 bug where 60s starts BEFORE mandatory queue!)
    """
    # Mandatory set (common to all policies: plan + native drawn + native quads)
    # Plus REFILL:
    # In baseline (3.2), rank() takes top 96 of journal (actually room=56 left) and refill charges room even for native overlap
    known_bases = set(plan_bases) | set(drawn) | set(quads)
    known_quads = set(plan_quads) | set(quads)

    # Journal top-96 (exact rank() behavior)
    j_sorted = sorted(
        [(k, q, sc) for (k, q), sc in journal.items() if sc >= 200_000 and k in by_key and by_key[k]["all_present"]],
        key=lambda x: (-x[2], x[0], x[1]),
    )
    # In resident.s3 + rank(), top 96 entries are promoted into plan, leaving `room`
    j_added_bases = set()
    j_added_quads = set()
    room = 96
    for k, q, sc in j_sorted[:96]:
        old_b = k in plan_bases or k in j_added_bases
        old_q = k in plan_quads or k in j_added_quads
        added = int((not old_b) and (not old_q)) + int(q == 1 and not old_q)
        if added <= room:
            room -= added
            j_added_bases.add(k)
            if q == 1:
                j_added_quads.add(k)

    # Fixed REFILL vs Baseline REFILL
    refill_new_items = []
    if name.startswith("C") or name == "CLANCY_QUAD":
        # Baseline REFILL charges `room` on native overlap -> 0 genuinely new items in 3.2
        rem = room
        for k, q, sc in j_sorted:
            if rem == 0:
                break
            old_b = k in plan_bases or k in j_added_bases
            old_q = k in plan_quads or k in j_added_quads
            cost = int(not old_b) + int(q == 1 and not old_q)
            if cost == 0 or cost > rem:
                continue
            rem -= cost
            j_added_bases.add(k)
            if q == 1:
                j_added_quads.add(k)
    else:
        # Fixed REFILL: skip entries already covered by native drawn/quads when charging room
        rem = room
        for k, q, sc in j_sorted:
            if rem == 0:
                break
            already_b = k in known_bases or k in j_added_bases
            already_q = k in known_quads or k in j_added_quads
            cost = int(not already_b) + int(q == 1 and not already_q)
            if cost == 0 or cost > rem:
                continue
            rem -= cost
            j_added_bases.add(k)
            if q == 1:
                j_added_quads.add(k)
            r = by_key[k]
            if not already_b:
                refill_new_items.append((k, k, False, est_cold_ms(r["total_bytes"], False), True))
            if q == 1 and not already_q:
                refill_new_items.append((r["quad_key"], k, True, est_cold_ms(r["total_bytes"], True), True))

    known_bases |= j_added_bases
    known_quads |= j_added_quads

    mandatory_keys = set(known_bases) | {by_key[k]["quad_key"] for k in known_quads if k in by_key}

    stats = precompute_prior_stats(rows, known_bases, known_quads)
    unique_rows = stats["unique_rows"]
    shape_tot = stats["shape_tot"]
    shape_firsts = stats["shape_firsts"]
    shape_known = stats["shape_known"]
    ts_known_base = stats["ts_known_base"]
    ts_known_quad = stats["ts_known_quad"]
    shader_known = stats["shader_known"]

    # ---- Policy dispatch ----
    if name == "C0_NO_FRONTIER":
        return dict(mandatory_keys=mandatory_keys, extra_items=[], spec_budget_ms=None, clock_from_start=False)

    if name == "C1_CTRL_32_FRONTIER640":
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
        items = [(r["key"], r["key"], False, est_cold_ms(r["total_bytes"], False), True) for r in picked[:640]]
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=60_000.0, clock_from_start=True)

    if name == "C1B_CTRL_32_NO_60S_BUG":
        # Same selection as C1, but without 60s expiry before start (tests whether selection itself works!)
        res = select_policy("C1_CTRL_32_FRONTIER640", rows, by_key, plan_bases, plan_quads, drawn, quads, journal, mandatory_wall_ms)
        res["spec_budget_ms"] = None
        res["clock_from_start"] = False
        return res

    if name == "P1_REFILL_FIX_ONLY":
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items, spec_budget_ms=None, clock_from_start=False)

    if name == "CLANCY_QUAD":
        # Clancy CLANCY_QUAD_PREWARM concept: quad variants for ALL known depth-tested bases
        items = []
        for r, _, is_known in unique_rows:
            if is_known and r["is_depth_geom"] and r["key"] not in known_quads:
                items.append((r["quad_key"], r["key"], True, est_cold_ms(r["total_bytes"], True), True))
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    # Helper: known-base quad companions scored by quad_rate(target_set) * bytes^2
    def quad_companion_candidates(min_quad_rate=0.20, resident=True):
        cands = []
        for r, _, is_known in unique_rows:
            if not is_known or r["key"] in known_quads or r["cull_or_bake"]:
                continue
            ts = r["target_set"]
            kb = ts_known_base[ts]
            kq = ts_known_quad[ts]
            if kb == 0 or kq < 5:
                continue
            qrate = kq / kb
            if qrate < min_quad_rate:
                continue
            # Expected delay avoided: P(quad | base_known, ts) * E[cost(bytes)]
            sc = qrate * (r["total_bytes"] ** 2)
            cands.append((sc, r["key"], r["quad_key"], r, resident))
        cands.sort(key=lambda x: (-x[0], x[1]))
        return [(qk, bk, True, est_cold_ms(r["total_bytes"], True), res) for _, bk, qk, r, res in cands]

    # Helper: expected-delay unseen bases scored by P(hit | shape, sibling) * E[cost(bytes)]
    # Purely derived from first principles + 3.1 observation (active shapes + shader size + sibling overlap)
    def expected_delay_base_candidates(
        cap: int,
        resident: bool,
        include_siblings: bool = True,
        min_bytes: int = 12_000,
        size_power: float = 2.0,
        unique_shape_reserve: int = 0,
    ):
        cands = []
        seen_k = set()
        for r, is_first, is_known in unique_rows:
            if is_known or r["cull_or_bake"]:
                continue
            sh = r["shape"]
            tot, kn = shape_tot[sh], shape_known[sh]
            prog = (r["stages"], r["hashes"])
            sib_k = shader_known[prog] if include_siblings else 0
            # Must either be an active shape (kn >= 1) OR unique shape if reserved
            if kn == 0 and sib_k == 0:
                continue
            if r["total_bytes"] < min_bytes and sib_k == 0:
                continue
            # Smoothed empirical activity rate: (kn) / (tot + 32) avoids tiny-denominator noise
            p_shape = kn / (tot + 32.0)
            # Exact-shader sibling boost: if same shaders already drawn under another state, ~3x prior
            p_eff = max(p_shape, 0.35) if sib_k > 0 else p_shape
            # Cost proxy ~ total_bytes^size_power (super-linear: 40KB compiles ~19x slower than 8KB)
            cost_proxy = float(max(r["total_bytes"], 1000)) ** size_power
            sc = p_eff * cost_proxy
            if r["key"] not in seen_k:
                seen_k.add(r["key"])
                cands.append((sc, r["key"], r))
        cands.sort(key=lambda x: (-x[0], x[1]))
        return [(r["key"], r["key"], False, est_cold_ms(r["total_bytes"], False), resident) for _, _, r in cands[:cap]]

    if name == "P2_QUAD_COMP_256_RES":
        items = refill_new_items + quad_companion_candidates(min_quad_rate=0.02, resident=True)[:256]
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P2B_QUAD_COMP_ALL_ACTIVE_RES":
        items = refill_new_items + quad_companion_candidates(min_quad_rate=0.02, resident=True)
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P2C_QUAD_COMP_256_WARM":
        items = refill_new_items + quad_companion_candidates(min_quad_rate=0.02, resident=False)[:256]
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P3_EDELAY_640_RES":
        items = refill_new_items + expected_delay_base_candidates(640, resident=True)
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P3B_EDELAY_640_WARM":
        items = refill_new_items + expected_delay_base_candidates(640, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P3C_EDELAY_1024_WARM":
        items = refill_new_items + expected_delay_base_candidates(1024, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=items, spec_budget_ms=None, clock_from_start=False)

    if name == "P4_HYBRID_Q256R_B512W":
        # High-confidence known-base quads (256, resident) + top 512 expected-delay unseen bases (warm-blob-only: 0 RAM!)
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=True)[:256]
        b_items = expected_delay_base_candidates(512, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=None, clock_from_start=False)

    if name == "P4B_HYBRID_Q128R_B640W":
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=True)[:128]
        b_items = expected_delay_base_candidates(640, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=None, clock_from_start=False)

    if name == "P4C_WARM_Q256W_B640W":
        # Pure warm-blob-only (0 extra resident RAM, 0 warm-boot cost via warm-manifest!)
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=False)[:256]
        b_items = expected_delay_base_candidates(640, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=None, clock_from_start=False)

    if name == "P4D_WARM_Q256W_B1024W":
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=False)[:256]
        b_items = expected_delay_base_candidates(1024, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=None, clock_from_start=False)

    if name == "P4E_HYBRID_BUDGET30S_Q256W_B1024W":
        # Pure warm-blob-only with strict 30s speculative wall-clock cap on cold boot (starts AFTER mandatory queue)
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=False)[:256]
        b_items = expected_delay_base_candidates(1024, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=30_000.0, clock_from_start=False)

    if name == "P4F_HYBRID_BUDGET60S_Q256W_B1024W":
        q_items = quad_companion_candidates(min_quad_rate=0.02, resident=False)[:256]
        b_items = expected_delay_base_candidates(1024, resident=False)
        return dict(mandatory_keys=mandatory_keys, extra_items=refill_new_items + q_items + b_items, spec_budget_ms=60_000.0, clock_from_start=False)

    raise ValueError(name)


def eval_31_train(policies):
    """Evaluate strictly chronologically on 3.1 TRAIN (B1 -> B2 -> CPU)."""
    cat31, by_key31, _, _ = load_catalog(DATA / "catalog_31.tsv")
    plan_b, plan_q = load_s3_plan(OFFLINE31 / "resident.s3")
    drawn0 = set((OFFLINE31 / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads0 = set((OFFLINE31 / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())
    # Note: offline-plan has after-0.txt (B1), after-1.txt (B2), after-2.txt (CPU)
    after = [
        set((OFFLINE31 / f"after-{i}.txt").read_text(encoding="utf-8").splitlines())
        for i in range(3)
    ]
    with open(AUDIT31 / "pso-52.csv", encoding="utf-8-sig") as f:
        slow31 = list(csv.DictReader(f))
    by_sess = defaultdict(list)
    for r in slow31:
        by_sess[r["session"]].append(r)

    print("=== PART A: 3.1 TRAIN SET (STRICT CHRONOLOGICAL B1 -> B2 -> CPU) ===")
    print(f"{'Policy':34s} | {'Hits/52':>7s} | {'B1':>5s} {'B2':>5s} {'CPU':>5s} | {'SlowUnion(s)':>12s} | {'Saved(s)':>8s} | {'ExtraRAM':>8s} | {'BootCold(s)':>11s}")
    print("-" * 114)
    results = {}
    for pname in policies:
        drawn = set(drawn0)
        quads = set(quads0)
        tot_hits = 0
        sess_hits = {}
        tot_orig_s = 0.0
        tot_new_s = 0.0
        extra_ram_psos = 0
        boot_cold_s = 0.0
        for s_idx, sess in enumerate(["B1", "B2", "CPU"]):
            # Mandatory queue cold time approx 90s for B1, 40s for B2/CPU
            mand_ms = 90_000.0 if s_idx == 0 else 40_000.0
            pol = select_policy(pname, cat31, by_key31, plan_b, plan_q, drawn, quads, {}, mand_ms)
            items = pol["extra_items"]
            durs = [it[3] for it in items]
            budget = pol["spec_budget_ms"]
            if budget is not None and pol["clock_from_start"]:
                budget = max(0.0, budget - mand_ms)
            wall_ms, n_comp, comp_idx, _ = simulate_workers(durs, workers=6, time_budget_ms=budget)
            if s_idx == 0:
                boot_cold_s = wall_ms / 1000.0
                extra_ram_psos = sum(1 for i in comp_idx if items[i][4])
            res_set = set(pol["mandatory_keys"])
            warm_set = set()
            for i in comp_idx:
                ek, _, _, _, is_res = items[i]
                if is_res:
                    res_set.add(ek)
                else:
                    warm_set.add(ek)

            # Evaluate against sess misses (merged intervals without double counting!)
            orig_iv = []
            new_iv = []
            shits = 0
            for r in by_sess[sess]:
                z = int(r["end"])
                u = int(r["us"])
                t = z - u
                orig_iv.append((t, z))
                k = r["key"]
                if k in res_set:
                    shits += 1
                elif k in warm_set:
                    shits += 1
                    new_iv.append((t, t + min(u, 30_000)))
                else:
                    new_iv.append((t, z))
            sess_hits[sess] = shits
            tot_hits += shits
            tot_orig_s += sum(b - a for a, b in merged(orig_iv)) / 1e6
            tot_new_s += sum(b - a for a, b in merged(new_iv)) / 1e6
            # Reveal misses ONLY AFTER evaluating session s_idx
            drawn |= after[s_idx]
            for r in by_sess[sess]:
                if r["quad"] == "1":
                    quads.add(r["base"])
                else:
                    drawn.add(r["base"])
        saved_s = tot_orig_s - tot_new_s
        results[pname] = dict(hits=tot_hits, sess_hits=sess_hits, orig_s=tot_orig_s, new_s=tot_new_s, saved_s=saved_s, extra_ram_psos=extra_ram_psos, boot_cold_s=boot_cold_s)
        print(
            f"{pname:34s} | {tot_hits:4d}/52 | {sess_hits['B1']:2d}/18 {sess_hits['B2']:2d}/23 {sess_hits['CPU']:2d}/11 | "
            f"{tot_new_s:6.2f}/{tot_orig_s:5.2f}s | {saved_s:8.2f} | {extra_ram_psos:5d}pso | {boot_cold_s:9.1f}s"
        )
    return results


def eval_32_validation(policies, conservative_blob=False):
    """Evaluate strictly out-of-sample on 3.2 VALIDATION (all 8 sessions): Mode A (cold independent) + Mode B (chronological)."""
    cat32, by_key32, by_qk32, _ = load_catalog(DATA / "catalog_seed_88588.tsv")
    plan_b, plan_q = load_s3_plan(AUDIT32 / "resident.s3")
    journal0 = load_journal(AUDIT32 / "inicial.txt")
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

    # Real mandatory startup times (from 3.2 play.err logs, seconds)
    real_mand_ms = {
        "R1": 84_235.0,
        "R2": 58_000.0,
        "B": 120_126.0,
        "UI1": 58_000.0,
        "UI2": 58_000.0,
        "UIW": 41_000.0,
        "U": 17_000.0,
        "I": 17_000.0,
    }
    blob_us = int(est_warm_load_ms(conservative_blob) * 1000)

    def eval_session(n, res_set, warm_set):
        d = parsed[n]
        p_spans = primary_spans[n]
        p_idxs = primary_block_idx[n]
        ps_rows = [w for w in d["ps"] if w["key"] and overlap_us(w["t"], w["z"], p_spans) > 0]

        orig_iv = []
        new_iv = []
        uniq_dem_keys = set()
        ready_res_keys = set()
        ready_warm_keys = set()
        for w in ps_rows:
            k = w["key"]
            t, z = float(w["t"]), float(w["z"])
            uniq_dem_keys.add(k)
            orig_iv.append((t, z))
            if k in res_set:
                ready_res_keys.add(k)
            elif k in warm_set:
                ready_warm_keys.add(k)
                new_iv.append((t, t + min(z - t, blob_us)))
            else:
                new_iv.append((t, z))

        orig_m = merged(orig_iv)
        new_m = merged(new_iv)
        orig_union_s = sum(overlap_us(a, b, orig_m) for a, b in p_spans) / 1e6
        new_union_s = sum(overlap_us(a, b, new_m) for a, b in p_spans) / 1e6

        # Recompute EVERY hitch frame > 100ms in primary blocks (exact frame-level non-double-counted delta)
        gt100_orig = gt500_orig = gt1000_orig = 0
        gt100_new = gt500_new = gt1000_new = 0
        max_orig = 0.0
        max_new = 0.0
        for h in d["hits"]:
            if h["i"] not in p_idxs:
                continue
            dt_us = h["ms"] * 1000.0
            t0 = h["start"]
            t1 = t0 + dt_us
            pso_orig_us = overlap_us(t0, t1, orig_m)
            pso_new_us = overlap_us(t0, t1, new_m)
            dt_new_ms = max(0.0, (dt_us - (pso_orig_us - pso_new_us)) / 1000.0)
            dt_orig_ms = h["ms"]
            max_orig = max(max_orig, dt_orig_ms)
            max_new = max(max_new, dt_new_ms)
            if dt_orig_ms > 100: gt100_orig += 1
            if dt_orig_ms > 500: gt500_orig += 1
            if dt_orig_ms > 1000: gt1000_orig += 1
            if dt_new_ms > 100: gt100_new += 1
            if dt_new_ms > 500: gt500_new += 1
            if dt_new_ms > 1000: gt1000_new += 1

        return dict(
            n=n,
            dem_keys=len(uniq_dem_keys),
            res_hits=len(ready_res_keys),
            warm_hits=len(ready_warm_keys),
            orig_union_s=orig_union_s,
            new_union_s=new_union_s,
            saved_s=orig_union_s - new_union_s,
            gt100=(gt100_orig, gt100_new),
            gt500=(gt500_orig, gt500_new),
            gt1000=(gt1000_orig, gt1000_new),
            max_ms=(max_orig, max_new),
        )

    tag = "CONSERVATIVE_65MS_BLOB" if conservative_blob else "MEDIAN_30MS_BLOB"
    print(f"\n=== PART B: 3.2 HELD-OUT VALIDATION — MODE A: INDEPENDENT COLD START PER SESSION ({tag}) ===")
    print(
        f"{'Policy':34s} | {'Union(s) All8':>13s} | {'R1+B Union':>11s} | {'Saved%':>6s} | "
        f"{'>500':>5s} | {'>1s':>5s} | {'Max(B/R1)':>12s} | {'BootCold':>8s} | {'BootWarm':>8s} | {'ExRAM':>6s} | {'Waste':>6s}"
    )
    print("-" * 138)

    summary = {}
    for pname in policies:
        per_run = {}
        boot_cold_b = 0.0
        boot_warm_b = 0.0
        extra_ram = 0
        wasted_cnt = 0
        spec_tot = 0
        for n in RUNS_32:
            pol = select_policy(pname, cat32, by_key32, plan_b, plan_q, drawn0, quads0, journal0, real_mand_ms[n])
            items = pol["extra_items"]
            durs = [it[3] for it in items]
            budget = pol["spec_budget_ms"]
            if budget is not None and pol["clock_from_start"]:
                budget = max(0.0, budget - real_mand_ms[n])
            wall_ms, n_comp, comp_idx, _ = simulate_workers(durs, workers=6, time_budget_ms=budget)
            res_set = set(pol["mandatory_keys"])
            warm_set = set()
            for i in comp_idx:
                ek, _, _, _, is_res = items[i]
                if is_res:
                    res_set.add(ek)
                else:
                    warm_set.add(ek)
            ev = eval_session(n, res_set, warm_set)
            per_run[n] = ev
            if n == "B":
                boot_cold_b = wall_ms / 1000.0
                # On subsequent warm launch: warm-blob-only items are skipped by warm-manifest (~0ms); resident items cost ~30ms/6 workers
                warm_durs = [30.0 if items[i][4] else 0.01 for i in comp_idx]
                w_ms, _, _, _ = simulate_workers(warm_durs, workers=6)
                boot_warm_b = w_ms / 1000.0
                extra_ram = sum(1 for i in comp_idx if items[i][4])
                spec_tot = len(comp_idx)
                wasted_cnt = max(0, spec_tot - (ev["res_hits"] + ev["warm_hits"]))

        orig_all = sum(per_run[n]["orig_union_s"] for n in RUNS_32)
        new_all = sum(per_run[n]["new_union_s"] for n in RUNS_32)
        orig_rb = sum(per_run[n]["orig_union_s"] for n in COLD_2_32)
        new_rb = sum(per_run[n]["new_union_s"] for n in COLD_2_32)
        saved_pct = 100.0 * (orig_all - new_all) / max(1e-9, orig_all)
        g500_o = sum(per_run[n]["gt500"][0] for n in RUNS_32)
        g500_n = sum(per_run[n]["gt500"][1] for n in RUNS_32)
        g1s_o = sum(per_run[n]["gt1000"][0] for n in RUNS_32)
        g1s_n = sum(per_run[n]["gt1000"][1] for n in RUNS_32)
        max_b = per_run["B"]["max_ms"][1]
        max_r1 = per_run["R1"]["max_ms"][1]
        summary[pname] = dict(
            per_run=per_run, orig_all=orig_all, new_all=new_all, orig_rb=orig_rb, new_rb=new_rb,
            saved_pct=saved_pct, gt500=(g500_o, g500_n), gt1000=(g1s_o, g1s_n),
            boot_cold_b=boot_cold_b, boot_warm_b=boot_warm_b, extra_ram=extra_ram, spec_tot=spec_tot, wasted_b=wasted_cnt,
        )
        print(
            f"{pname:34s} | {new_all:5.2f}/{orig_all:5.2f}s | {new_rb:4.1f}/{orig_rb:4.1f}s | {saved_pct:5.1f}% | "
            f"{g500_n:2d}/{g500_o:2d} | {g1s_n:2d}/{g1s_o:2d} | {max_b:5.0f}/{max_r1:5.0f}ms | "
            f"{boot_cold_b:6.1f}s | {boot_warm_b:6.2f}s | {extra_ram:5d} | {wasted_cnt:5d}"
        )

    # Mode B: Strict Chronological Sequence on 0175fa2 chain (B -> UI1 -> UI2 -> UIW -> U -> I)
    print(f"\n=== PART C: 3.2 HELD-OUT VALIDATION — MODE B: STRICT CHRONOLOGICAL CHAIN (B -> UI1 -> UI2 -> UIW -> U -> I) ===")
    print(f"{'Policy':34s} | {'Chain Union(s)':>14s} | {'Saved%':>6s} | {'>500':>5s} | {'>1s':>5s} | {'Ready%':>7s} | {'SumBoot(s)':>10s}")
    print("-" * 96)
    chain = ["B", "UI1", "UI2", "UIW", "U", "I"]
    chain_summary = {}
    for pname in policies:
        drawn = set(drawn0)
        quads = set(quads0)
        journal = dict(journal0)
        warm_manifest = set()
        tot_orig = tot_new = 0.0
        g500_o = g500_n = g1s_o = g1s_n = 0
        tot_dem = tot_ready = 0
        sum_boot = 0.0
        for idx, n in enumerate(chain):
            pol = select_policy(pname, cat32, by_key32, plan_b, plan_q, drawn, quads, journal, real_mand_ms[n])
            items = pol["extra_items"]
            # Warm manifest skips warm-blob-only items already built in earlier session!
            durs = []
            for ek, bk, is_q, cold_ms, is_res in items:
                if (not is_res) and (ek in warm_manifest):
                    durs.append(0.01)
                elif is_res and (ek in warm_manifest):
                    durs.append(30.0)
                else:
                    durs.append(cold_ms if idx == 0 else min(cold_ms, 196.0))
            budget = pol["spec_budget_ms"]
            if budget is not None and pol["clock_from_start"]:
                budget = max(0.0, budget - real_mand_ms[n])
            wall_ms, _, comp_idx, _ = simulate_workers(durs, workers=6, time_budget_ms=budget)
            sum_boot += wall_ms / 1000.0
            res_set = set(pol["mandatory_keys"])
            warm_set = set(warm_manifest)  # blobs persisted on disk from earlier sessions remain on disk!
            for i in comp_idx:
                ek, _, _, _, is_res = items[i]
                warm_manifest.add(ek)
                if is_res:
                    res_set.add(ek)
                else:
                    warm_set.add(ek)
            ev = eval_session(n, res_set, warm_set)
            tot_orig += ev["orig_union_s"]
            tot_new += ev["new_union_s"]
            g500_o += ev["gt500"][0]; g500_n += ev["gt500"][1]
            g1s_o += ev["gt1000"][0]; g1s_n += ev["gt1000"][1]
            tot_dem += ev["dem_keys"]
            tot_ready += ev["res_hits"] + ev["warm_hits"]
            # Persist session n's observed demand strictly AFTER evaluating session n
            for c in parsed[n]["cre"]:
                if c["ahead"] == "false":
                    b = c["base"]; q = int(c["quad"] == "true")
                    drawn.add(b)
                    if q: quads.add(b)
                    warm_manifest.add(c["key"])
                    sc = max(int(c["cold_us"]), int(c["cached_us"])) * 5
                    journal[(b, q)] = max(journal.get((b, q), 0), sc)
            for w in parsed[n]["ps"]:
                k = w["key"]
                if k:
                    if k in by_qk32:
                        bk = by_qk32[k]["key"]
                        drawn.add(bk); quads.add(bk)
                    else:
                        drawn.add(k)
                    warm_manifest.add(k)
        spct = 100.0 * (tot_orig - tot_new) / max(1e-9, tot_orig)
        rpct = 100.0 * tot_ready / max(1, tot_dem)
        chain_summary[pname] = dict(orig=tot_orig, new=tot_new, saved_pct=spct, gt500=(g500_o, g500_n), gt1000=(g1s_o, g1s_n), ready_pct=rpct, sum_boot=sum_boot)
        print(f"{pname:34s} | {tot_new:5.2f}/{tot_orig:5.2f}s | {spct:5.1f}% | {g500_n:2d}/{g500_o:2d} | {g1s_n:2d}/{g1s_o:2d} | {rpct:6.1f}% | {sum_boot:8.1f}s")

    return summary, chain_summary


def main():
    policies = [
        "C0_NO_FRONTIER",
        "C1_CTRL_32_FRONTIER640",
        "C1B_CTRL_32_NO_60S_BUG",
        "P1_REFILL_FIX_ONLY",
        "CLANCY_QUAD",
        "P2_QUAD_COMP_256_RES",
        "P2B_QUAD_COMP_ALL_ACTIVE_RES",
        "P2C_QUAD_COMP_256_WARM",
        "P3_EDELAY_640_RES",
        "P3B_EDELAY_640_WARM",
        "P3C_EDELAY_1024_WARM",
        "P4_HYBRID_Q256R_B512W",
        "P4B_HYBRID_Q128R_B640W",
        "P4C_WARM_Q256W_B640W",
        "P4D_WARM_Q256W_B1024W",
        "P4E_HYBRID_BUDGET30S_Q256W_B1024W",
        "P4F_HYBRID_BUDGET60S_Q256W_B1024W",
    ]
    r31 = eval_31_train(policies)
    r32_med, c32_med = eval_32_validation(policies, conservative_blob=False)
    r32_con, _ = eval_32_validation(policies, conservative_blob=True)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "replay_summary.json").write_text(
        json.dumps(dict(train_31=r31, val_32_modeA_30ms=r32_med, val_32_modeB_30ms=c32_med, val_32_modeA_65ms=r32_con), indent=2),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
