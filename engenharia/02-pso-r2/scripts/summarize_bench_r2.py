import csv
import json
import statistics
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso-r2")


def pf(v):
    return float(str(v).strip().replace(",", "."))


def stats(vals):
    s = sorted(vals)
    n = len(s)
    med = statistics.median(s)
    q1 = s[n // 4]
    q3 = s[(3 * n) // 4]
    return dict(
        n=n,
        min=round(s[0], 3),
        q1=round(q1, 3),
        median=round(med, 3),
        q3=round(q3, 3),
        iqr=round(q3 - q1, 3),
        max=round(s[-1], 3),
        mean=round(statistics.mean(s), 3),
    )


def summarize_abba():
    rows = list(csv.DictReader((W / "evidence/catalog-abba.csv").open(encoding="utf-8-sig")))
    aa1 = [r for r in rows if r["arm"] == "A1"]
    aa2 = [r for r in rows if r["arm"] == "A2"]
    a = [r for r in rows if r["arm"] == "A_ctrl_ed6e329"]
    b = [r for r in rows if r["arm"] == "B_cand_r2"]

    metrics = ["wall_ms", "select_sum_ms", "select_mean_ms", "select_0_640_ms", "startup_read_est_ms", "peak_ws_mib", "peak_commit_mib"]
    out = dict(
        pairs=len(a),
        aa_pairs=len(aa1),
        wins={m: sum(pf(x[m]) > pf(y[m]) for x, y in zip(a, b)) for m in metrics},
        aa_noise_pct={
            m: [round(100.0 * (pf(y[m]) - pf(x[m])) / max(1e-9, pf(x[m])), 2) for x, y in zip(aa1, aa2)]
            for m in ("wall_ms", "select_sum_ms", "select_0_640_ms", "startup_read_est_ms")
        },
        A_ctrl_ed6e329={m: stats([pf(r[m]) for r in a]) for m in metrics},
        B_cand_r2={m: stats([pf(r[m]) for r in b]) for m in metrics},
        delta_median={},
    )
    for m in metrics:
        am = out["A_ctrl_ed6e329"][m]["median"]
        bm = out["B_cand_r2"][m]["median"]
        out["delta_median"][m] = dict(
            ctrl=am,
            cand=bm,
            saved=round(am - bm, 3),
            pct_change=round(100.0 * (bm - am) / max(1e-9, am), 2),
            speedup=round(am / max(1e-9, bm), 3),
        )
    (W / "evidence/catalog-abba-summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("=== AB/BA SUMMARY ===")
    for m in ("wall_ms", "select_sum_ms", "select_0_640_ms", "startup_read_est_ms", "peak_ws_mib", "peak_commit_mib"):
        d = out["delta_median"][m]
        print(f"{m:20s}: ctrl={d['ctrl']:9.3f} -> cand={d['cand']:9.3f} ({d['pct_change']:+6.2f}%, {d['speedup']:.3f}x, wins={out['wins'][m]}/{len(a)})")


def summarize_startup():
    rows = list(csv.DictReader((W / "evidence/startup-breakdown.csv").open(encoding="utf-8-sig")))
    out = {}
    for ds in sorted({r["dataset"] for r in rows}):
        sub = [r for r in rows if r["dataset"] == ds]
        out[ds] = dict(
            runs=len(sub),
            rows=int(sub[0]["rows"]),
            containers=int(sub[0]["containers"]),
            frontier_640_n=int(sub[0]["frontier_640_n"]),
            prewarm_640_n=int(sub[0]["prewarm_640_n"]),
            cull_hits=int(sub[0]["cull_hits"]),
            bake_hits=int(sub[0]["bake_hits"]),
            read_ms=stats([pf(r["read_ms"]) for r in sub]),
            keys_ms=stats([pf(r["keys_ms"]) for r in sub]),
            frontier_640_ms=stats([pf(r["frontier_640_ms"]) for r in sub]),
            prewarm_640_ms=stats([pf(r["prewarm_640_ms"]) for r in sub]),
            wall_ms=stats([pf(r["wall_ms"]) for r in sub]),
            peak_ws_mib=stats([pf(r["peak_ws_mib"]) for r in sub]),
            peak_commit_mib=stats([pf(r["peak_commit_mib"]) for r in sub]),
        )
    (W / "evidence/startup-breakdown-summary.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print("\n=== STANDALONE SINGLE-STARTUP BREAKDOWN (R2 CANDIDATE) ===")
    for ds, v in out.items():
        print(
            f"{ds:14s}: read={v['read_ms']['median']:.1f}ms keys={v['keys_ms']['median']:.1f}ms "
            f"front640={v['frontier_640_ms']['median']:.1f}ms pw640={v['prewarm_640_ms']['median']:.1f}ms "
            f"ws={v['peak_ws_mib']['median']:.2f}MiB cull={v['cull_hits']} bake={v['bake_hits']}"
        )


if __name__ == "__main__":
    summarize_abba()
    summarize_startup()
