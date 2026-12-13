"""Compare paired CPU microbenchmarks written by executar-bench.ps1 (stdlib only).

Use: python comparar-pares.py <copy-ab.csv or table-ab.csv>
Outputs percentages of elapsed CPU wall time saved per unit. Strata are never
pooled across input sizes. One sample is a process run, not an inner loop.
"""
import csv
import json
import random
import statistics
import sys
from collections import defaultdict
from pathlib import Path

def summarize(path):
    groups = defaultdict(lambda: defaultdict(dict))
    with path.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            shape = (row.get("scope", "copy"), row["case"], int(row["n"]))
            rep = int(row["rep"])
            arm = row["arm"]
            if arm in groups[shape][rep]:
                raise ValueError(f"duplicate {shape} {rep} {arm}")
            groups[shape][rep][arm] = row
    result = []
    for shape, runs in sorted(groups.items()):
        saved = []
        for rep, arms in sorted(runs.items()):
            a, b = arms["original"], arms["candidata"]
            for key in ("digest", "spans", "batches"):
                if a.get(key) != b.get(key):
                    raise ValueError(f"work differs: {shape} {rep} {key}")
            measure = next(k for k in a if k.startswith("ns_per_"))
            t0, t1 = float(a[measure]), float(b[measure])
            if not (t0 > 0 and t1 > 0):
                raise ValueError(f"invalid duration: {shape} {rep}")
            saved.append((rep, 100 * (1 - t1 / t0), t0 - t1))
        percents = [x[1] for x in saved]
        rng = random.Random(20261210)
        medians = sorted(statistics.median(rng.choices(percents, k=len(saved))) for _ in range(4000))
        result.append(dict(scope=shape[0],case=shape[1],n=shape[2],pair_count=len(saved),
            median_ns_saved=round(statistics.median(x[2] for x in saved), 2),
            median_time_saved_pct=round(statistics.median(percents), 2),
            bootstrap_median_pct_interval=[round(medians[99], 2), round(medians[3899], 2)],
            by_rep_parity_pct={str(k): round(statistics.median(subset),2) if subset else None
                for k in (0,1) if (subset := [x[1] for x in saved if x[0]%2==k])},
            wins=sum(x>0 for x in percents)))
    return result

if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
