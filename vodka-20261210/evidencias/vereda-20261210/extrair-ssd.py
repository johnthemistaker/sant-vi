"""Extract comparable windows and event evidence from three Vodka stderr logs."""
import argparse
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import UTC, datetime
import json
from pathlib import Path
import re
from statistics import median
import sys

PATHS = {
    "SSD": Path(r"C:\Sant-VI-dev\vodka-20261210\capturas\20261210-150033-142-B-sonda-diagnostico\play.err"),
    "HDD": Path(r"S:\Sant-VI-dev\vodka-20261210\evidencias\partidas\20261210-125316-943-B-sonda-diagnostico\play.err"),
    "longrun": Path(r"C:\Users\joaop\Projetos\Lancador\atividade\nativo-20261210-102740-292346100-6164-fork-vodka-v0-4-15-partida.err"),
}
ANSI = re.compile(r"\x1b\[[0-9;]*m")
LINE = re.compile(r"(\S+Z)\s+(?:TRACE|DEBUG|INFO|WARN|ERROR) (\S+): (.*)")
FPS = re.compile(r"([\d.]+) fps, ([\d.]+) ms/frame \(([\d.]+) ms preparing:.*?\), (\d+) draws/frame")
PRESENT = re.compile(
    r"times between presents over (\d+) frames: shortest ([\d.]+) ms, median ([\d.]+), "
    r"95th percentile ([\d.]+), 99th ([\d.]+), longest ([\d.]+)"
)
STALL = re.compile(r'pipeline: stall on draw/dispatch ms=(\d+) kind="([^"]+)".*?made_here=(\w+) frame=(\d+)')
POOL = re.compile(r'texture heap pool pool="([^"]+)" blocks=(\d+) allocations=(\d+) reserved_bytes=(\d+) allocated_bytes=(\d+) largest_free_range_bytes=(\d+)')
MEM = re.compile(r"the card's own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in use (\d+) of (\d+)")
ZONES = re.compile(r"over (\d+) frames: graphics queue ([\d.]+) ms .*?, compute queue ([\d.]+) ms .*?, ([\d.]+) marks not taken")
ZONE = re.compile(r"(.+?) ([\d.]+) \(([\d.]+), ([\d.]+)\)")
FRAME_COUNT = re.compile(r"over (\d+) frames")
LAYER_KEYS = {
    "execute": "ExecuteCommandLists", "signal": "a queue's Signal", "present": "the present",
    "poll": "polls of a frame event", "blocking": "blocking waits for a frame event",
}
CLASSES = {"small_4k", "medium", "large", "extra_large", "rt_ds"}


def weighted(rows, value, count="frames"):
    total = sum(row[count] for row in rows)
    return sum(row[value] * row[count] for row in rows) / total if total else None


def merge(intervals):
    merged = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
        else:
            merged.append((start, end))
    return merged


def duration(intervals):
    return sum(end - start for start, end in intervals)


def covered(spans, start, end):
    return sum(max(0, min(right, end) - max(left, start)) for left, right in spans)


def timestamp(t):
    return datetime.fromtimestamp(t, tz=UTC).isoformat(timespec="milliseconds")


def field(pattern, message):
    return re.search(pattern, message)[1]


def zone_metrics(message):
    frames, graphics, compute, lost = ZONES.search(message).groups()
    ranked, shaders = message.split("; the draws of all pipelines", 1)
    zones = {}
    for item in ranked.split("longest stretch in ms): ", 1)[1].split("; "):
        label, milliseconds, _, maximum = ZONE.fullmatch(item).groups()
        zones[label] = (float(milliseconds), float(maximum))
    shader_totals = dict(
        (name, float(ms)) for name, ms in re.findall(r"((?:pixel|mesh|vertex|geometry|hull|domain) [0-9a-f]+) ([\d.]+)", shaders)
    )
    return {
        "frames": int(frames), "graphics": float(graphics), "compute": float(compute),
        "marks_lost_per_frame": float(lost), "zones": zones, "shaders": shader_totals,
    }


def wait_metrics(message):
    values = {"frames": int(field(FRAME_COUNT, message))}
    if message.startswith("the title's own Sleep calls"):
        values["sleep"] = float(field(r"([\d.]+) ms in all of them", message))
        values["sites"] = {
            site: float(ms) for site, ms in re.findall(r"(\+0x[0-9a-f]+) Sleep\(\d+\) [\d.]+ calls, ([\d.]+) ms asleep", message)
        }
        return "sleep", values
    if message.startswith("the title's frame in the layer"):
        for key, label in LAYER_KEYS.items():
            values[key] = float(field(re.escape(label) + r" ([\d.]+) \(", message))
        values["fence"] = []
        for count, mean, maximum in re.findall(r"0x[0-9a-f]+ ([\d.]+) a frame, ([\d.]+) ms on average, ([\d.]+) at most", message):
            values["fence"].append((float(count), float(mean), float(maximum)))
        return "layer", values
    return None, None


def extract(path):
    events = defaultdict(list)
    fps_rows, stalls, memory = [], [], []
    pools = None
    first = None
    for line_no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        parsed = LINE.match(ANSI.sub("", line))
        if not parsed:
            continue
        utc, module, msg = parsed.groups()
        t = datetime.fromisoformat(utc).timestamp()
        first = t if first is None else first
        if module == "larp_gpu::host":
            if match := PRESENT.match(msg):
                count, shortest, p50, p95, p99, maximum = match.groups()
                events["present_windows"].append((t, {
                    "frames": int(count), "shortest": float(shortest), "p50": float(p50),
                    "p95": float(p95), "p99": float(p99), "max": float(maximum),
                }))
            elif match := FPS.match(msg):
                fps, frame_ms, prep, draws = match.groups()
                fps_rows.append({
                    "end": t, "fps": float(fps), "frame_ms": float(frame_ms),
                    "prep": float(prep), "draws": int(draws), "line": line_no,
                })
        elif module == "larp_gpu::cardzones" and msg.startswith("the card's time by what ran"):
            events["card"].append((t, zone_metrics(msg)))
        elif module == "larp_gpu::framewaits":
            key, values = wait_metrics(msg)
            if key:
                events[key].append((t, values))
        elif match := STALL.match(msg):
            ms, kind, made_here, frame = match.groups()
            stalls.append({"start": t - int(ms) / 1000, "end": t, "ms": int(ms), "kind": kind,
                           "frame": int(frame), "made_here": made_here == "true", "line": line_no})
        elif module == "larp_gpu::hostmem" and (match := MEM.search(msg)):
            pools = {}
            local, local_budget, nonlocal_used, nonlocal_budget = map(int, match.groups())
            memory.append({"t": t, "line": line_no, "local": local, "local_budget": local_budget,
                           "nonlocal": nonlocal_used, "nonlocal_budget": nonlocal_budget, "pools": pools})
        elif (match := POOL.match(msg)) and memory and abs(t - memory[-1]["t"]) < 0.1:
            name, blocks, allocations, reserved, allocated, largest = match.groups()
            pools[name] = dict(zip(("blocks", "allocations", "reserved_bytes", "allocated_bytes",
                                    "largest_free_range_bytes"), map(int, (blocks, allocations, reserved, allocated, largest))))
        for label, marker in (
            ("pad", "PlayStation pad connected"), ("prompts", "prompts: key caps drawn"),
            ("pso_queued", "those of the title's creations in earlier runs are queued"),
            ("input_gate", "every queued one is made, the title gets its input"),
            ("render_phases", "the title's render phases are built"), ("window_closed", "title: suspending"),
            ("first_pad_output", "adaptive triggers: first effect"), ("map_open", "the map is open"),
            ("stall_watchdog", "no frame begun"), ("storage_index", "dstorage store: read"),
            ("fg_enabled", "DLSS frame generation: on"),
        ):
            if marker in msg:
                events[label].append((t, {"line": line_no, "message": msg}))
    if first is None or not fps_rows:
        raise ValueError(f"No Vodka FPS summaries found in {path}")
    for key in ("present_windows", "card", "sleep", "layer"):
        records = events[key]
        times = [time for time, _ in records]
        used = set()
        for row in fps_rows:
            idx = bisect_left(times, row["end"])
            candidates = [i for i in (idx - 1, idx) if 0 <= i < len(times)]
            if candidates:
                closest = min(candidates, key=lambda i: abs(times[i] - row["end"]))
                if abs(times[closest] - row["end"]) <= 0.05:
                    if closest in used:
                        raise ValueError(f"Duplicate {key} pairing at {row['end']}")
                    used.add(closest)
                    row[key] = records[closest][1]
    for i, row in enumerate(fps_rows):
        row["start"] = fps_rows[i - 1]["end"] if i else first
        row["frames"] = row.get("present_windows", {}).get("frames", 0)
    return first, t, fps_rows, stalls, memory, events


def rank(rows, entries, unpack=lambda x: x):
    totals = Counter()
    visible = Counter()
    for row in rows:
        for name, value in row[entries].items():
            totals[name] += unpack(value) * row["frames"]
            visible[name] += row["frames"]
    frames = sum(row["frames"] for row in rows)
    return [
        {"name": name, "ms_frame_reported": total / frames, "visible_frames": visible[name]}
        for name, total in totals.most_common()
    ]


def window_summary(rows, psos):
    active = [(row["start"], row["end"]) for row in rows]
    wall = duration(active)
    present = [row for row in rows if row["frames"]]
    frames = sum(row["frames"] for row in present)
    card = [row["card"] for row in rows if "card" in row]
    sleep = [row["sleep"] for row in rows if "sleep" in row]
    layer = [row["layer"] for row in rows if "layer" in row]
    max_hitch = max(present, key=lambda row: row["present_windows"]["max"], default=None)
    matching_stalls = [pso for pso in psos if covered(active, pso["start"], pso["end"]) > 0]
    fence_count = sum(n * row["frames"] for row in layer for n, _, _ in row["fence"])

    psos_merged = merge((pso["start"], pso["end"]) for pso in matching_stalls)
    spent = sum(covered(psos_merged, start, end) for start, end in active)
    return {
        "windows": len(rows), "present_windows": len(present), "frames": frames,
        "blocks_utc": [(timestamp(start), timestamp(end)) for start, end in merge(active)],
        "wall_s": wall, "present_intervals_per_wall_s": frames / wall if wall else None,
        "fps_median_windows": median(row["fps"] for row in rows) if rows else None,
        "fps_from_weighted_frame_ms": 1000 / weighted(present, "frame_ms") if frames else None,
        "fps_min_max_windows": (min(row["fps"] for row in rows), max(row["fps"] for row in rows)) if rows else None,
        "draws_frame": weighted(present, "draws"), "prep_ms_frame": weighted(present, "prep"),
        "median_of_window_p95_ms": median(row["present_windows"]["p95"] for row in present) if present else None,
        "min_max_draws_frame": (min(row["draws"] for row in rows), max(row["draws"] for row in rows)) if rows else None,
        "hitch_windows": {str(ms): sum(row["present_windows"]["max"] >= ms for row in present) for ms in (100, 250, 1000)},
        "hitch_max": [max_hitch["present_windows"]["max"], timestamp(max_hitch["end"]), max_hitch["line"]] if max_hitch else None,
        "card_frames": sum(row["frames"] for row in card), "card_windows": len(card),
        "graphics_ms_frame": weighted(card, "graphics"), "compute_ms_frame": weighted(card, "compute"),
        "marks_lost_frame": weighted(card, "marks_lost_per_frame"),
        "zones": rank(card, "zones", lambda pair: pair[0]),
        "zones_max_ms": {name: max(row["zones"][name][1] for row in card if name in row["zones"])
                         for name in ("between lists", "between lists: a submission not yet sent",
                                      "between lists: a submission sent and not begun") if any(name in row["zones"] for row in card)},
        "shaders": rank(card, "shaders"),
        "sleep_windows": len(sleep), "sleep_frames": sum(row["frames"] for row in sleep),
        "sleep_ms_frame": weighted(sleep, "sleep"), "sleep_sites": rank(sleep, "sites"),
        "layer_windows": len(layer), "layer_frames": sum(row["frames"] for row in layer),
        "layer_ms_frame": {key: weighted(layer, key) for key in LAYER_KEYS},
        "fence_mean_ms_per_signal": (
            sum(n * ms * row["frames"] for row in layer for n, ms, _ in row["fence"]) / fence_count if fence_count else None
        ),
        "fence_max_ms": max((maximum for row in layer for _, _, maximum in row["fence"]), default=None),
        "pso_stalls_overlapping": len(matching_stalls),
        "pso_max_overlapping_ms": max((pso["ms"] for pso in matching_stalls), default=None),
        "pso_stalls_overlapping_ge_1000ms": sum(pso["ms"] >= 1000 for pso in matching_stalls),
        "pso_union_clipped_s": spent,
        "pso_share_wall_pct": 100 * spent / wall if wall else None,
    }


def dense_blocks(rows):
    grouped = []
    for row in rows:
        if not grouped or grouped[-1][-1]["end"] != row["start"]:
            grouped.append([])
        grouped[-1].append(row)
    return [{
        "start_utc": timestamp(group[0]["start"]), "end_utc": timestamp(group[-1]["end"]),
        "windows": len(group), "frames": sum(row["frames"] for row in group),
        "fps_median_windows": median(row["fps"] for row in group),
        "hitch_max_ms": max((row["present_windows"]["max"] for row in group if row["frames"]), default=None),
    } for group in grouped]


def summarize(path, threshold, full_windows):
    first, last, windows, stalls, memory, events = extract(path)
    dense = [row for row in windows if row["draws"] >= threshold]
    phase = [
        (end - int(field(r"\bms=(\d+)", event["message"])) / 1000, end)
        for end, event in events["render_phases"]
    ]
    intervals = [(stall["start"], stall["end"]) for stall in stalls]
    snapshots = [sample for sample in memory if CLASSES == sample["pools"].keys()]
    dense_snapshots = [sample for sample in snapshots if any(row["start"] < sample["t"] <= row["end"] for row in dense)]
    for sample in snapshots:
        sample["utc"] = timestamp(sample["t"])
        sample["reserved_mib"] = sum(pool["reserved_bytes"] for pool in sample["pools"].values()) / 2**20
        sample["allocated_mib"] = sum(pool["allocated_bytes"] for pool in sample["pools"].values()) / 2**20
    for stall in stalls:
        stall["utc"] = timestamp(stall["end"])
    result = {
        "path": str(path), "first_utc": timestamp(first), "last_utc": timestamp(last), "span_s": last - first,
        "dense_draw_threshold": threshold, "all": window_summary(windows, stalls), "dense": window_summary(dense, stalls),
        "dense_blocks": dense_blocks(dense),
        "first_fps_summary": {"utc": timestamp(windows[0]["end"]), "from_first_log_s": windows[0]["end"] - first,
                              "fps": windows[0]["fps"], "line": windows[0]["line"]},
        "first_dense": {key: dense[0][key] for key in ("line", "draws", "fps")} | {
            "start_from_first_log_s": dense[0]["start"] - first, "end_from_first_log_s": dense[0]["end"] - first
        } if dense else None,
        "draw_threshold_sensitivity": {
            str(limit): {"windows": len(rows), "frames": sum(row["frames"] for row in rows),
                         "fps_median_windows": median(row["fps"] for row in rows) if rows else None}
            for limit in (5000, 8000) for rows in [[row for row in windows if row["draws"] >= limit]]
        },
        "events": {
            key: [values | {"utc": timestamp(end), "from_first_log_s": end - first} for end, values in seq]
            for key, seq in events.items() if key not in {"present_windows", "card", "sleep", "layer"}
        },
        "pso": {"count": len(stalls), "distinct_frames": len({pso["frame"] for pso in stalls}),
                "min_ms": min((pso["ms"] for pso in stalls), default=None),
                "max": max(stalls, key=lambda pso: pso["ms"], default=None),
                "by_kind": Counter(pso["kind"] for pso in stalls),
                "made_here": sum(pso["made_here"] for pso in stalls),
                "sum_s": sum(pso["ms"] for pso in stalls) / 1000,
                "union_s": duration(merge(intervals)), "phase_hold_union_s": duration(merge(phase)),
                "combined_draw_and_phase_union_s": duration(merge(intervals + phase))},
        "memory_complete_snapshots": len(snapshots), "memory_dense_snapshots": len(dense_snapshots),
        "memory_peak_local_dense": max(dense_snapshots, key=lambda sample: sample["local"], default=None),
        "memory_last_dense": dense_snapshots[-1] if dense_snapshots else None,
    }
    if full_windows:
        result["window_records"] = windows
        result["stall_records"] = stalls
        result["all_complete_memory_snapshots"] = snapshots
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for label, path in PATHS.items():
        parser.add_argument(f"--{label.lower()}", type=Path, default=path, help=f"{label} stderr log")
    parser.add_argument("--draws", type=int, default=6000, help="Minimum host draws/frame for a dense window")
    parser.add_argument("--full", action="store_true", help="Include individual windows, stalls and complete memory snapshots")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    result = {label: summarize(getattr(args, label.lower()), args.draws, args.full) for label in PATHS}
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()



