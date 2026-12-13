"""Extract Vodka 0.4.15 frame and Streamline events from an existing stderr log."""

import argparse
import csv
import json
import re
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
LOCAL = timezone(timedelta(hours=-3))
NUMBER = r"(\d+(?:\.\d+)?)"
PRESENT = re.compile(
    rf"times between presents over (\d+) frames: shortest {NUMBER} ms, median {NUMBER}, "
    rf"95th percentile {NUMBER}, 99th {NUMBER}, longest {NUMBER}"
)
FRAME = re.compile(
    rf"{NUMBER} fps, {NUMBER} ms/frame \({NUMBER} ms preparing: copies {NUMBER} ms {NUMBER} MB; "
    rf"{NUMBER} ms on the GPU; {NUMBER} ms copying back {NUMBER} MB\), "
    r"(\d+) draws/frame; dropped per frame: (\d+) without a host pipeline \((\d+) being made\)"
)
SEND = re.compile(
    r"send as prepared .*frames=(\d+) calls=(\d+) split_calls=(\d+) small_calls=(\d+).*?"
    rf"sent_early_per_frame={NUMBER} ms_gained_per_frame={NUMBER} .*?plan_check_ms_per_frame={NUMBER}"
)
FG = re.compile(r"DLSS frame generation: running status=(0x\w+) presented_each=(\d+)")
SL_VRAM = re.compile(rf"Allocated {NUMBER}MB which is more than allowed by the VRAM budget {NUMBER}MB")
SL_RESULT = re.compile(r"(slDLSSG(?:GetState|SetOptions)) did not succeed .*?result=(\d+)")
DXGI = re.compile(
    r"the system's count: the card's own memory in use (\d+) of a budget of (\d+), "
    r"the PC's shared with the card in use (\d+) of (\d+)"
)
POOL = re.compile(
    r"texture heap pool pool=(\S+) blocks=(\d+) allocations=(\d+) reserved_bytes=(\d+) "
    r"allocated_bytes=(\d+) largest_free_range_bytes=(\d+)"
)


def read_log(path):
    frames, presents, sendprep, fg, memory, results, dxgi = [], [], [], [], [], [], []
    pool_stats, timings = [], []
    other = Counter()
    for line_no, raw in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
        line = ANSI.sub("", raw)
        if not re.match(r"^\d{4}-\d{2}-\d{2}T", line):
            continue
        when = datetime.fromisoformat(line.split(maxsplit=1)[0]).astimezone(LOCAL)
        row = {"time": when.isoformat(timespec="microseconds"), "line": line_no}
        if match := PRESENT.search(line):
            count, shortest, p50, p95, p99, longest = match.groups()
            presents.append(row | dict(count=int(count), min_ms=float(shortest), p50_ms=float(p50),
                                       p95_ms=float(p95), p99_ms=float(p99), max_ms=float(longest)))
        elif match := FRAME.search(line):
            fps, ms, cpu, copy, copy_mb, gpu_wait, back, back_mb, draws, dropped, making = match.groups()
            frames.append(row | dict(fps=float(fps), ms=float(ms), cpu_ms=float(cpu), copies_ms=float(copy),
                                     copies_mb=float(copy_mb), gpu_wait_ms=float(gpu_wait),
                                     copyback_ms=float(back), copyback_mb=float(back_mb),
                                     draws=int(draws), dropped=int(dropped), making=int(making)))
        elif match := SEND.search(line):
            count, calls, split, small, early, advance, check = match.groups()
            sendprep.append(row | dict(frames=int(count), calls=int(calls), splits=int(split), small=int(small),
                                       early=float(early), advance_ms=float(advance), plan_ms=float(check)))
        elif match := FG.search(line):
            fg.append(row | dict(status=match[1], presented_each=int(match[2])))
        elif match := SL_VRAM.search(line):
            used, budget = map(float, match.groups())
            memory.append(row | dict(allocated_sl_mb=used, budget_sl_mb=budget, headroom_sl_mb=round(budget - used, 2)))
        elif match := SL_RESULT.search(line):
            results.append(row | dict(api=match[1], result=int(match[2])))
        elif match := DXGI.search(line):
            local, budget, shared, shared_budget = map(int, match.groups())
            dxgi.append(row | dict(local_mib=local, local_budget_mib=budget, headroom_mib=budget-local,
                                   shared_mib=shared, shared_budget_mib=shared_budget))
        elif match := POOL.search(line):
            pool = match[1].strip('"')
            blocks, allocations, reserved, allocated, largest = map(int, match.groups()[1:])
            pool_stats.append(row | dict(pool=pool, blocks=blocks, allocations=allocations,
                                         reserved_bytes=reserved, allocated_bytes=allocated,
                                         free_bytes=reserved-allocated, largest_free_range_bytes=largest))
        elif "switched off to be switched on again" in line:
            other["fg_restarts"] += 1
        elif "the card's time by what ran (LARP_CARD_TIMES)" in line:
            other["cardzones"] += 1
            timings.append(row | dict(kind="cardzones", text=line))
        elif "the title's frame in the layer (LARP_CARD_TIMES)" in line:
            other["framewaits"] += 1
            timings.append(row | dict(kind="framewaits", text=line))
        elif "the card's clock per frame" in line:
            other["cardclock"] += 1
            timings.append(row | dict(kind="cardclock", text=line))
    return frames, presents, sendprep, fg, memory, results, dxgi, pool_stats, timings, other


def summarize(rows, columns):
    result = {"windows": len(rows)}
    for key in columns:
        values = [row[key] for row in rows if row.get(key) is not None]
        if values:
            result[key] = [min(values), median(values), max(values)]
    return result


def attach_intervals(frames, presents):
    # The intervals end at the same frame but cover about 5 s. The FPS
    # headline uses the current ~1 s accumulator. Join by adjacent lines.
    by_line = {row["line"] + 1: row for row in presents}
    for row in frames:
        p = by_line.get(row["line"])
        if not p:
            continue
        delay = datetime.fromisoformat(row["time"]) - datetime.fromisoformat(p["time"])
        if timedelta(0) <= delay < timedelta(milliseconds=20):
            row.update({key: value for key, value in p.items() if key not in {"line", "time"}})


def write_csv(path, rows):
    columns = list(dict.fromkeys(key for row in rows for key in row))
    if columns:
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stderr", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = read_log(args.stderr)
    frames, presents, sendprep, fg, memory, results, dxgi, pool_stats, timings, other = data
    if not frames:
        parser.error("no Vodka frame summaries found in stderr")
    attach_intervals(frames, presents)
    args.out.mkdir(parents=True, exist_ok=True)
    tables = dict(quadros=frames, presents=presents, sendprep=sendprep, fg=fg, streamline_vram=memory,
                  streamline_resultados=results, dxgi=dxgi, texheap=pool_stats, tempos=timings)
    for name, rows in tables.items():
        write_csv(args.out / f"{name}.csv", rows)

    report = {"counts": {name: len(rows) for name, rows in tables.items()} | dict(other)}
    columns = "fps cpu_ms gpu_wait_ms draws p50_ms p95_ms p99_ms max_ms".split()
    first_pressure = next(iter(memory), None)
    dense = [row for row in frames if row["draws"] >= 4000]
    close_load = [row for row in frames if 5500 <= row["draws"] <= 9000]
    report["dense"] = summarize(dense, columns)
    report["first_dense"] = next(iter(dense), None)
    report["fg_last"] = fg[-1] if fg else None
    report["fg_last_2x"] = next((row for row in reversed(fg) if row["presented_each"] == 2), None)
    report["fg_non_2x"] = [row for row in fg if row["presented_each"] != 2]
    report["streamline_results"] = results
    report["first_pressure"] = first_pressure
    if first_pressure:
        event = datetime.fromisoformat(first_pressure["time"])
        for label, lo, hi, rows in [
            ("dense_before", None, 0, dense), ("dense_after", 0, None, dense),
            ("near_before", -300, -5, close_load), ("near_after", 5, 300, close_load)
        ]:
            window = []
            for row in rows:
                seconds = (datetime.fromisoformat(row["time"]) - event).total_seconds()
                if (lo is None or lo <= seconds) and (hi is None or seconds < hi):
                    window.append(row)
            report[label] = summarize(window, columns)
            report[label]["largest_hitches"] = sorted(
                (row for row in window if "max_ms" in row), key=lambda row: row["max_ms"], reverse=True
            )[:3]
        for label, lo, hi in [("before", -300, 0), ("after", 0, 300)]:
            group = [row for row in sendprep
                     if lo <= (datetime.fromisoformat(row["time"]) - event).total_seconds() < hi]
            report[f"sendprep_{label}"] = summarize(group, "advance_ms plan_ms".split()) | {
                "calls": sum(row["calls"] for row in group),
                "split_calls": sum(row["splits"] for row in group),
            }
    (args.out / "resumo.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, separators=(",", ":")))


if __name__ == "__main__":
    main()

