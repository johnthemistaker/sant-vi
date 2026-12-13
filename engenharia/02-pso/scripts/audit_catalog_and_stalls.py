import csv
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
RUNS = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
FOUR_KEYS = [
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
]


def find_catalogs():
    print("=== 1. LOCATING created-pipelines.bin ON S: (AND C: READ-ONLY CHECK) ===")
    candidates = [
        Path("S:/Sant-VI-dev/fase32-20261212/offline-plan"),
        Path("S:/Sant-VI-dev/backups-C-20261212-1328"),
        Path("S:/Sant-VI-dev/variantes-5c6e86d"),
        Path("S:/Sant-VI-dev/reflex-0175fa2"),
        Path("S:/Sant-VI-dev/pso-20261211"),
        Path("C:/Sant-VI-dev/experimentos-32/perfis/01/cache/pipelines"),
        Path("C:/Sant-VI-dev/experimentos-32/perfis/04/cache/pipelines"),
        Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines"),
    ]
    for base in candidates:
        if not base.exists():
            continue
        for p in base.rglob("created-pipelines.bin"):
            d = p.parent
            sh = d / "created-shaders.bin"
            dr = d / "drawn-pipelines.txt"
            qd = d / "quad-pipelines.txt"
            print(
                f"  {p} | size={p.stat().st_size} | shaders={sh.stat().st_size if sh.exists() else 0} "
                f"| drawn={len(dr.read_text().splitlines()) if dr.exists() else 0} "
                f"| quads={len(qd.read_text().splitlines()) if qd.exists() else 0}"
            )


def inspect_stalls():
    print("\n=== 2. EXTRACTING STALL METADATA FOR ALL SLOW KEYS ===")
    # Pair S3 wait with stall on draw/dispatch by same frame + ms match
    key_info = {}
    stall_rows = []
    for n in RUNS:
        lines = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        waits = []
        stalls = []
        for idx, l in enumerate(lines, 1):
            if "S3 wait key=" in l:
                m = re.search(r"key=([0-9a-f]{32}) frame=(\d+) wait_us=(\d+) here=(true|false)", l)
                if m:
                    waits.append((idx, m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)))
            elif "pipeline: stall on draw/dispatch" in l:
                m = re.search(
                    r'ms=(\d+) kind="([^"]+)" rts=(\d+) made_here=(true|false) frame=(\d+) being_made=(\d+) shaders=(.*) pipeline: stall',
                    l,
                )
                if m:
                    stalls.append((
                        idx, int(m.group(1)), m.group(2), int(m.group(3)),
                        m.group(4), int(m.group(5)), int(m.group(6)), m.group(7).strip()
                    ))
        # Match each stall to nearest preceding S3 wait with matching frame & ms == wait_us // 1000
        for s_idx, ms, kind, rts, mh, fr, bm, sh in stalls:
            best = None
            for w_idx, key, w_fr, w_us, w_h in waits:
                if w_fr == fr and w_us // 1000 == ms and w_h == mh and abs(s_idx - w_idx) <= 15:
                    if best is None or abs(s_idx - w_idx) < abs(s_idx - best[0]):
                        best = (w_idx, key, w_us)
            key = best[1] if best else "UNKNOWN"
            stall_rows.append((n, s_idx, fr, ms, kind, rts, mh, bm, key, sh))
            if key != "UNKNOWN" and key not in key_info:
                key_info[key] = (kind, rts, sh)

    print(f"Total stall lines parsed across 8 runs: {len(stall_rows)}, unique keys matched: {len(key_info)}")
    kind_c = Counter((r[4], r[5]) for r in stall_rows)
    print("Stall (kind, rts) distribution across all 8 runs:")
    for kr, cnt in kind_c.most_common():
        print(f"  kind={kr[0]:18s} rts={kr[1]} : {cnt}")

    print("\nFour recurring keys:")
    for k in FOUR_KEYS:
        info = key_info.get(k)
        print(f"  {k}: {info}")

    print("\nAll 34 unique keys from slow-psos.csv with kind, rts, shaders:")
    with open(AUDIT / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow = list(csv.DictReader(f))
    seen = {}
    for r in slow:
        k = r["key"]
        if k not in seen:
            seen[k] = (r["base"], r["quad"], int(r["us"]))
        else:
            seen[k] = (r["base"], r["quad"], max(seen[k][2], int(r["us"])))
    for k, (base, quad, max_us) in sorted(seen.items(), key=lambda kv: -kv[1][2]):
        info = key_info.get(k, ("?", "?", "?"))
        print(f"  key={k[:8]} base={base[:8]} q={quad:5s} max={max_us/1000:6.1f}ms kind={str(info[0]):15s} rts={str(info[1]):2s} shaders={info[2]}")


if __name__ == "__main__":
    find_catalogs()
    inspect_stalls()
