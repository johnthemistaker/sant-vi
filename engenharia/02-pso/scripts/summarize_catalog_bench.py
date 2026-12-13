import csv
import json
import statistics
from pathlib import Path

W = Path("S:/Sant-VI-dev/engenharia/02-pso")
csv_path = W / "evidence/catalog-abba.csv"
mem_path = W / "evidence/catalog-peak-mem.json"


def pfloat(v):
    return float(str(v).strip().replace(",", "."))


raw_rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
norm_rows = []
for r in raw_rows:
    norm_rows.append(
        dict(
            phase=r["phase"],
            pair=int(r["pair"]),
            arm=r["arm"],
            wall_ms=f"{pfloat(r['wall_ms']):.3f}",
            select_calls=int(r["select_calls"]),
            select_sum_ms=f"{pfloat(r['select_sum_ms']):.3f}",
            select_mean_ms=f"{pfloat(r['select_mean_ms']):.3f}",
            select_first_ms=f"{pfloat(r['select_first_ms']):.3f}",
        )
    )

with csv_path.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(norm_rows[0].keys()))
    w.writeheader()
    w.writerows(norm_rows)

mem_rows = json.loads(mem_path.read_text(encoding="utf-8-sig"))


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


aa1 = [r for r in norm_rows if r["arm"] == "A1"]
aa2 = [r for r in norm_rows if r["arm"] == "A2"]
a_rows = [r for r in norm_rows if r["arm"] == "A_ctrl_ed6e329"]
b_rows = [r for r in norm_rows if r["arm"] == "B_cand_sant02"]
a_mem = [r for r in mem_rows if r["arm"] == "A_ctrl_ed6e329"]
b_mem = [r for r in mem_rows if r["arm"] == "B_cand_sant02"]

summary = dict(
    pairs_timing=len(a_rows),
    aa_pairs=len(aa1),
    pairs_memory=len(a_mem),
    aa_noise_wall_pct=[
        round(100.0 * (pfloat(y["wall_ms"]) - pfloat(x["wall_ms"])) / pfloat(x["wall_ms"]), 2)
        for x, y in zip(aa1, aa2)
    ],
    aa_noise_select_pct=[
        round(100.0 * (pfloat(y["select_sum_ms"]) - pfloat(x["select_sum_ms"])) / pfloat(x["select_sum_ms"]), 2)
        for x, y in zip(aa1, aa2)
    ],
    A_ctrl_ed6e329=dict(
        wall_ms=stats([pfloat(r["wall_ms"]) for r in a_rows]),
        select_sum_ms=stats([pfloat(r["select_sum_ms"]) for r in a_rows]),
        select_mean_ms=stats([pfloat(r["select_mean_ms"]) for r in a_rows]),
        select_first_ms=stats([pfloat(r["select_first_ms"]) for r in a_rows]),
        peak_ws_mib=stats([pfloat(r["peak_ws_mib"]) for r in a_mem]),
        peak_commit_mib=stats([pfloat(r["peak_commit_mib"]) for r in a_mem]),
    ),
    B_cand_sant02=dict(
        wall_ms=stats([pfloat(r["wall_ms"]) for r in b_rows]),
        select_sum_ms=stats([pfloat(r["select_sum_ms"]) for r in b_rows]),
        select_mean_ms=stats([pfloat(r["select_mean_ms"]) for r in b_rows]),
        select_first_ms=stats([pfloat(r["select_first_ms"]) for r in b_rows]),
        peak_ws_mib=stats([pfloat(r["peak_ws_mib"]) for r in b_mem]),
        peak_commit_mib=stats([pfloat(r["peak_commit_mib"]) for r in b_mem]),
    ),
)

a_w = summary["A_ctrl_ed6e329"]["wall_ms"]["median"]
b_w = summary["B_cand_sant02"]["wall_ms"]["median"]
a_s = summary["A_ctrl_ed6e329"]["select_sum_ms"]["median"]
b_s = summary["B_cand_sant02"]["select_sum_ms"]["median"]
a_m = summary["A_ctrl_ed6e329"]["select_mean_ms"]["median"]
b_m = summary["B_cand_sant02"]["select_mean_ms"]["median"]
a_ws = summary["A_ctrl_ed6e329"]["peak_ws_mib"]["median"]
b_ws = summary["B_cand_sant02"]["peak_ws_mib"]["median"]
a_cm = summary["A_ctrl_ed6e329"]["peak_commit_mib"]["median"]
b_cm = summary["B_cand_sant02"]["peak_commit_mib"]["median"]

summary["delta_median"] = dict(
    wall_ms_saved=round(a_w - b_w, 3),
    wall_pct_change=round(100.0 * (b_w - a_w) / a_w, 2),
    wall_speedup=round(a_w / b_w, 3),
    select_sum_ms_saved=round(a_s - b_s, 3),
    select_pct_change=round(100.0 * (b_s - a_s) / a_s, 2),
    select_speedup=round(a_s / b_s, 3),
    select_per_call_ms_ctrl=a_m,
    select_per_call_ms_cand=b_m,
    peak_ws_mib_saved=round(a_ws - b_ws, 2),
    peak_ws_pct_change=round(100.0 * (b_ws - a_ws) / a_ws, 2),
    peak_commit_mib_saved=round(a_cm - b_cm, 2),
    peak_commit_pct_change=round(100.0 * (b_cm - a_cm) / a_cm, 2),
)

out_p = W / "evidence/catalog-abba-summary.json"
out_p.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps(summary["delta_median"], indent=2))
