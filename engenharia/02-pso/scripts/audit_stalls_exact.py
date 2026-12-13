import csv
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path

AUDIT = Path("S:/Sant-VI-dev/engenharia/auditoria-32-20261212")
SEED = Path("C:/Sant-VI-dev/manual-5c6e86d/partida/cache/pipelines")
RUNS = ["R1", "R2", "B", "UI1", "UI2", "UIW", "U", "I"]
FOUR_KEYS = [
    "6d148da28505ba5d4007444557e22a1d",
    "008852d0ff191fac7c7a39ea36643b34",
    "b07acae5dab2c900a278a760d474cb36",
    "81f046d3151d311c3959fc92e64a19b3",
]
ANSI = re.compile(r"\x1b\[[0-9;]*m")
STAGES = ["vertex", "pixel", "domain", "hull", "geometry", "compute", "amplification", "mesh"]


def parse_created_bin(path: Path):
    data = path.read_bytes()
    assert data[:8] == b"VICPSOS1"
    pos = 8
    records = []
    n = len(data)
    while pos + 4 <= n:
        rlen = struct.unpack_from("<I", data, pos)[0]
        pos += 4
        if pos + rlen > n:
            break
        body = data[pos : pos + rlen]
        pos += rlen
        cnt = body[0]
        off = 1
        shaders = []
        for _ in range(cnt):
            st = STAGES[body[off]]
            h = struct.unpack_from("<Q", body, off + 1)[0]
            shaders.append((st, f"{h:016x}"))
            off += 9
        has_state = body[off] != 0
        state_bytes = body[off + 1 :] if has_state else None
        records.append((tuple(shaders), state_bytes))
    return records


def main():
    drawn_seed = set((SEED / "drawn-pipelines.txt").read_text(encoding="utf-8").splitlines())
    quads_seed = set((SEED / "quad-pipelines.txt").read_text(encoding="utf-8").splitlines())

    # Parse ALL stall & wait lines across 8 runs with ANSI stripped
    key_info = {}
    stall_rows = []
    for n in RUNS:
        raw_lines = (AUDIT / n / "play.err").read_text(encoding="utf-8", errors="replace").splitlines()
        waits = []
        stalls = []
        for idx, raw in enumerate(raw_lines, 1):
            l = ANSI.sub("", raw)
            if "S3 wait key=" in l:
                m = re.search(r"key=([0-9a-f]{32}) frame=(\d+) wait_us=(\d+) here=(true|false)", l)
                if m:
                    waits.append((idx, m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)))
            elif "pipeline: stall on draw/dispatch" in l:
                m = re.search(
                    r'pipeline: stall on draw/dispatch\s+ms=(\d+)\s+kind="([^"]+)"\s+rts=(\d+)\s+made_here=(true|false)\s+frame=(\d+)\s+being_made=(\d+)\s+shaders=\[(.*)\]',
                    l,
                )
                if m:
                    stalls.append((
                        idx, int(m.group(1)), m.group(2), int(m.group(3)),
                        m.group(4), int(m.group(5)), int(m.group(6)), m.group(7).strip()
                    ))
        for s_idx, ms, kind, rts, mh, fr, bm, sh in stalls:
            best = None
            for w_idx, key, w_fr, w_us, w_h in waits:
                if w_fr == fr and w_us // 1000 == ms and w_h == mh and abs(s_idx - w_idx) <= 20:
                    if best is None or abs(s_idx - w_idx) < abs(s_idx - best[0]):
                        best = (w_idx, key, w_us)
            key = best[1] if best else "UNKNOWN"
            # Parse shaders list into tuple of (stage, hash)
            sh_pairs = tuple(re.findall(r"(\w+)\s+([0-9a-f]{16})", sh))
            stall_rows.append((n, s_idx, fr, ms, kind, rts, mh, bm, key, sh_pairs))
            if key != "UNKNOWN" and key not in key_info:
                key_info[key] = (kind, rts, sh_pairs)

    print(f"Total stall lines parsed: {len(stall_rows)}, unique keys matched: {len(key_info)}")
    kind_c = Counter((r[4], r[5]) for r in stall_rows)
    print("\nStall (kind, rts) distribution across ALL 8 runs:")
    for kr, cnt in kind_c.most_common():
        print(f"  kind={kr[0]:18s} rts={kr[1]} : {cnt}")

    # Load SEED created-pipelines.bin (read-only) to check if these shader combos were in the catalog BEFORE 3.2!
    recs = parse_created_bin(SEED / "created-pipelines.bin")
    print(f"\nSEED created-pipelines.bin records: {len(recs)}")
    by_shaders = defaultdict(list)
    by_stage_hash = defaultdict(list)
    for idx, (sh, st) in enumerate(recs):
        by_shaders[sh].append(idx)
        for pair in sh:
            by_stage_hash[pair].append(idx)

    with open(AUDIT / "slow-psos.csv", encoding="utf-8-sig") as f:
        slow = list(csv.DictReader(f))
    seen = {}
    for r in slow:
        k = r["key"]
        if k not in seen:
            seen[k] = [r["base"], r["quad"], int(r["us"]), [r["n"]]]
        else:
            seen[k][2] = max(seen[k][2], int(r["us"]))
            seen[k][3].append(r["n"])

    print("\n=== ALL 34 UNIQUE SLOW KEYS: CATALOG PRESENCE, KIND, RTS, SHADERS, FAMILY SIZE ===")
    in_cat_exact = 0
    for k, (base, quad, max_us, rlist) in sorted(seen.items(), key=lambda kv: -kv[1][2]):
        info = key_info.get(k)
        if info:
            kind, rts, sh_pairs = info
            cat_idxs = by_shaders.get(sh_pairs, [])
            if cat_idxs:
                in_cat_exact += 1
            stage_counts = [f"{st}:{h[:8]}({len(by_stage_hash[(st,h)])})" for st, h in sh_pairs]
            pos_str = f"cat_n={len(cat_idxs)} idx0={cat_idxs[0]}" if cat_idxs else "NOT_IN_CAT"
        else:
            kind, rts, stage_counts, pos_str = "?", "?", [], "NO_STALL_MATCH"
        in_d = "B_DRAWN" if base in drawn_seed else ""
        print(
            f"  {k[:8]} (base={base[:8]} q={quad:5s}) max={max_us/1000:6.1f}ms "
            f"kind={str(kind):14s} rts={str(rts):1s} {pos_str:20s} {in_d:7s} | {' + '.join(stage_counts)}"
        )
    print(f"\nSummary: {in_cat_exact}/{len(seen)} unique slow keys have exact shader tuple in SEED created-pipelines.bin")


if __name__ == "__main__":
    main()
