import csv
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
OFFLINE = Path("S:/Sant-VI-dev/fase32-20261212/offline-plan")
RUNS = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
FOUR_KEYS = [
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
]


def parse_fields(line: str):
    return dict(re.findall(r'(\w+)=("[^"]*"|\[[^\]]*\]|[^ ]+)', line))


def main():
    print("=== 1. FULL STARTUP & SUMMARY LINES PER RUN ===")
    keys_pat = [
        "Sant-VI 3: resident work",
        "S31 supplemental",
        "S32 unseen-state",
        "pipelines: every queued one is made",
        "pipelines: the title's render phases",
        "host pipelines: all made",
        "pipeline warm manifest:",
        "S32 stopped speculative",
        "host pipeline workers: started",
    ]
    for n in RUNS:
        print(f"\n[{n}]")
        lines = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        last_skip = None
        for idx, l in enumerate(lines, 1):
            if "S32 stopped speculative" in l:
                last_skip = (idx, l)
                continue
            if any(p in l for p in keys_pat):
                print(f"  L{idx:5d}: {l}")
        if last_skip:
            print(f"  L{last_skip[0]:5d} (last skip): {last_skip[1]}")

    print("\n=== 2. ALL S3 CREATE & S3 WAIT SUMMARY ACROSS ALL 8 RUNS ===")
    with open(AUDIT / "cre.csv", encoding="utf-8-sig") as f:
        cre = list(csv.DictReader(f))
    with open(AUDIT / "ps.csv", encoding="utf-8-sig") as f:
        ps = list(csv.DictReader(f))
    with open(AUDIT / "pausas.csv", encoding="utf-8-sig") as f:
        pausas = list(csv.DictReader(f))

    print(f"Total cre rows: {len(cre)}, ps rows: {len(ps)}, pausas rows: {len(pausas)}")
    for n in RUNS:
        cn = [r for r in cre if r["n"] == n]
        ahead = [r for r in cn if r["ahead"] == "true"]
        dem = [r for r in cn if r["ahead"] == "false"]
        rej = [r for r in cn if int(r["rejected"]) > 0]
        cached_dem = [r for r in dem if int(r["cached_us"]) > 0]
        cold_dem = [r for r in dem if int(r["cold_us"]) > 0]
        ps_n = [r for r in ps if r["n"] == n and r["key"]]
        print(
            f"  {n:3s}: cre_tot={len(cn):4d} ahead={len(ahead):4d} dem={len(dem):3d} "
            f"(dem_cold={len(cold_dem):3d}, dem_cached={len(cached_dem):3d}, rej={len(rej):2d}) "
            f"ps_waits={len(ps_n):4d}"
        )

    print("\n=== 3. ALL 20 PAUSES > 500ms DECOMPOSITION ===")
    p500 = [r for r in pausas if float(r["ms"]) > 500.0]
    print(f"Count >500ms: {len(p500)}")
    for r in p500:
        n = r["n"]
        start = int(r["start"])
        end = start + int(float(r["ms"]) * 1000)
        # Find overlapping S3 waits and S3 creates
        ws = [
            w for w in ps
            if w["n"] == n and w["key"] and float(w["t"]) < end and float(w["z"]) > start
        ]
        cs = [
            c for c in cre
            if c["n"] == n and int(c["z"]) - int(c["us"]) < end and int(c["z"]) > start
        ]
        sum_w = sum(float(w["ms"]) for w in ws)
        sum_c = sum(int(c["us"]) / 1000.0 for c in cs)
        uniq_keys = sorted({w["key"] for w in ws})
        quad_c = sum(1 for c in cs if c["quad"] == "true")
        print(
            f"  {n:3s} {r['local']} dt={float(r['ms']):7.1f}ms pso_union={float(r['pso_ms']):7.1f}ms "
            f"sum_waits={sum_w:7.1f}ms ({len(ws)}w/{len(uniq_keys)}k) "
            f"sum_cre={sum_c:7.1f}ms ({len(cs)}c, {quad_c}q) "
            f"thin_wait={r.get('thin_wait_ms','')} keys={[k[:8] for k in uniq_keys]}"
        )

    print("\n=== 4. INSPECT STALL SHADER NAMES FOR THE 4 KEYS & TOP SLOW PSOS ===")
    key_shaders = {}
    for n in RUNS:
        lines = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        for idx, l in enumerate(lines):
            if "S3 wait key=" in l:
                f = parse_fields(l)
                k = f.get("key")
                if idx + 1 < len(lines) and "stall on draw/dispatch" in lines[idx + 1]:
                    sf = parse_fields(lines[idx + 1])
                    if k and k not in key_shaders:
                        key_shaders[k] = (sf.get("kind"), sf.get("rts"), sf.get("shaders"))

    print("Four recurring keys shader info:")
    for k in FOUR_KEYS:
        print(f"  {k}: {key_shaders.get(k, 'NOT_FOUND')}")

    print("\nAll unique keys in slow-psos.csv (34 unique keys) — frequency across runs, quad, max cold/cached, kind/rts:")
    with open(AUDIT / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow = list(csv.DictReader(f))
    by_key = defaultdict(list)
    for r in slow:
        by_key[r["key"]].append(r)

    # Also check ALL occurrences in cre.csv (even ahead=true or <100ms) for those 34 keys!
    all_cre_by_key = defaultdict(list)
    for c in cre:
        all_cre_by_key[c["key"]].append(c)
    all_ps_by_key = defaultdict(list)
    for w in ps:
        if w["key"]:
            all_ps_by_key[w["key"]].append(w)

    for k, rows in sorted(by_key.items(), key=lambda kv: -max(int(x["us"]) for x in kv[1])):
        base = rows[0]["base"]
        q = rows[0]["quad"]
        runs_slow = [f"{x['n']}:{int(x['us'])//1000}ms" for x in rows]
        other_cre = [
            f"{c['n']}({'A' if c['ahead']=='true' else 'D'}:{int(c['us'])//1000}ms,c={int(c['cached_us'])//1000},d={int(c['cold_us'])//1000})"
            for c in all_cre_by_key[k]
        ]
        kind_rts = key_shaders.get(k, ("?", "?", "?"))
        print(f"  key={k[:8]} base={base[:8]} q={q:5s} kind={kind_rts[0]} rts={kind_rts[1]}")
        print(f"    slow: {', '.join(runs_slow)}")
        print(f"    all_cre({len(other_cre)}): {', '.join(other_cre)}")
        print(f"    shaders: {kind_rts[2]}")


if __name__ == "__main__":
    main()
