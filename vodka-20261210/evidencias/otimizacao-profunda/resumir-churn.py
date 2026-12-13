"""Join memory samples, mip re-requests and graphics queue timings by log time."""
import argparse
import csv
import json
import pathlib
import re
import statistics

from importlib import import_module

game = import_module("resumir-jogo")
MEMORY = re.compile(
    r"card's own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in "
    r"use (\d+) of (\d+); on the card and in no pool \([^\n]*?\): (-?\d+)"
)
ACCOUNT = re.compile(
    r"on the card (\d+): (.*?); free in the layer's heaps there (\d+) "
    r"\(of it in the streamed textures' heaps (\d+)\); in the PC's memory"
)
POOL_AMOUNT = re.compile(r"(?:^|, )(.+?) (\d+)(?: \(kept mip textures \d+\))?(?=, |$)")
TEXHEAP = re.compile(r"streamed textures' heaps: (\d+) blocks \((\d+) MB pooled\), (\d+) MB in heaps of one texture")
CARD_ZONE = re.compile(r"graphics queue ([\d.]+) ms in \d+ kinds, compute queue ([\d.]+) ms")
FG_VRAM_ERROR = re.compile(r"slDLSSG(?:GetState|SetOptions)\b.*\bresult=39\b")
KEY_VALUE = re.compile(r'\b(\w+)=(?:"([^"]*)"|(\d+))')
COUNTERS = ("evictions", "evicted_bytes", "requested_5s", "requested_5s_bytes", "requested_30s", "requested_30s_bytes")
REASONS = ("ceiling", "pressure", "no_budget")
ZONE_NAMES = {
    "gap_unsent_ms": "between lists: a submission not yet sent",
    "gap_sent_ms": "between lists: a submission sent and not begun",
    "copy_wait_ms": "between lists: a submission sent and not begun, behind a wait for the copy queue",
    "mip_copy_ms": "layer: mip handles' copies",
    "upscale_ms": "layer: DLSS upscale",
    "rt_build_ms": "layer: ray-tracing structure builds",
}


def summarize(run, output, allow_focus_cut):
    marks = [
        line.split(" ", 1)
        for line in (run / "marcos.log").read_text(encoding="utf-8-sig").splitlines()
    ]
    start = next(game.dt(t) for t, m in marks if "amostra nativa do título iniciou" in m)
    end = next((game.dt(t) for t, m in marks if "amostra nativa do título concluída" in m), None)
    focus_cut = end is None and allow_focus_cut
    if focus_cut:
        end = next((game.dt(t) for t, m in marks if m == "rodada inválida: Foco mudou durante a amostra"), None)
    if end is None:
        raise ValueError(f"measurement did not finish in {run}")
    memory = []
    zones = []
    fg = []
    pager = []
    cap = None
    last_host = None
    with (run / "play.err").open(encoding="utf-8", errors="replace") as log:
        for line_no, line in enumerate(log, 1):
            line = game.ESC.sub("", line)
            if not line.startswith("202"):
                continue
            at = game.dt(line.split(maxsplit=1)[0])
            within = start <= at <= end
            if match := MEMORY.search(line):
                local, budget, shared, shared_budget, residual = map(int, match.groups())
                kept = re.search(r"\(kept mip textures (\d+)\)", line)
                account = ACCOUNT.search(line)
                if not account:
                    raise ValueError(f"missing pool breakdown at {line_no}")
                total, pools_text, free, tex_free = account.groups()
                total, free, tex_free = map(int, (total, free, tex_free))
                pools = {name: int(value) for name, value in POOL_AMOUNT.findall(pools_text)}
                blocks = TEXHEAP.search(line)
                previous = memory[-1]["at"] if memory else None
                memory.append(dict(
                    at=at, second=round((at - start).total_seconds(), 3), line=line_no,
                    phase="sample" if within else "before" if at < start else "after",
                    window_within=previous is not None and start <= previous <= at <= end,
                    local_mib=local, budget_mib=budget, headroom_mib=budget-local,
                    shared_mib=shared, shared_budget_mib=shared_budget, residual_mib=residual,
                    accounted_mib=total, pools_mib=pools, free_heaps_mib=free, free_tex_heaps_mib=tex_free,
                    free_other_heaps_mib=free-tex_free, pool_display_remainder_mib=total-free-sum(pools.values()),
                    dxgi_display_remainder_mib=local-total-residual,
                    tex_pooled_blocks=int(blocks[1]) if blocks else None,
                    tex_pooled_mib=int(blocks[2]) if blocks else None,
                    tex_single_mib=int(blocks[3]) if blocks else None,
                    kept_mib=int(kept[1]) if kept else None, churn={}, backing={},
                ))
            elif "mip cache churn since last memory snapshot" in line:
                if not memory or abs((at - memory[-1]["at"]).total_seconds()) > .1:
                    raise ValueError(f"missing memory sample at {line_no}")
                fields = {name: quoted or int(number) for name, quoted, number in KEY_VALUE.findall(line)}
                reason = fields.pop("reason")
                if reason in memory[-1]["churn"]:
                    raise ValueError(f"duplicate churn event for {reason} at {line_no}")
                memory[-1]["churn"][reason] = fields
            elif "backing of owned slabs and sparse pools" in line:
                if not memory or abs((at - memory[-1]["at"]).total_seconds()) > .1:
                    raise ValueError(f"missing memory sample for backing breakdown at {line_no}")
                memory[-1]["backing"] = {name: int(number) for name, _, number in KEY_VALUE.findall(line)}
            if "streamed memory: total admission cap from DXGI" in line:
                cap = {"line": line_no, **{name: int(number) for name, _, number in KEY_VALUE.findall(line)}}
            if "streamed memory: total pool since last frame summary" in line:
                previous = pager[-1]["at"] if pager else None
                counts = {name: int(number) for name, _, number in KEY_VALUE.findall(line)}
                pager.append(dict(at=at, line=line_no, second=round((at-start).total_seconds(), 3),
                                  complete=previous is not None and start <= previous <= at <= end, **counts))
            if host := game.HEAD.search(line):
                last_host = at, int(host[3]), int(host[4]), float(host[2])
            if zone := CARD_ZONE.search(line):
                if not within or not last_host or abs((at - last_host[0]).total_seconds()) >= .1:
                    continue
                _, draws, drops, prepare = last_host
                if draws < 5000 or drops:
                    continue
                row = dict(second=round((at-start).total_seconds(), 3), line=line_no, draws=draws,
                           prepare_ms=prepare, graphics_ms=float(zone[1]), compute_ms=float(zone[2]))
                for name, label in ZONE_NAMES.items():
                    m = re.search(rf"(?:; |: ){re.escape(label)} ([\d.]+) \(", line)
                    row[name] = float(m[1]) if m else None
                zones.append(row)
            if game.FG.search(line) or "[manageVRAM]" in line or FG_VRAM_ERROR.search(line):
                fg.append(dict(line=line_no, second=round((at-start).total_seconds(), 3), sample=within, event=line.strip()))

    if not memory or any(set(m["churn"]) != set(REASONS) for m in memory):
        raise ValueError(f"incomplete memory/churn samples from {run}")
    qualified = [m for m in memory if m["window_within"]]
    assert qualified, f"no complete sample intervals from {run}"
    totals = {
        reason: {k: sum(m["churn"][reason][k] for m in qualified) for k in COUNTERS}
        for reason in REASONS
    }
    zone_medians = {
        key: statistics.median(values)
        for key in ("draws", "prepare_ms", "graphics_ms", "compute_ms", *ZONE_NAMES)
        if (values := [r[key] for r in zones if r[key] is not None])
    }
    for m in memory:
        m["at"] = m["at"].isoformat()
    for row in pager:
        row["at"] = row["at"].isoformat()
    pager_totals = {key: sum(row[key] for row in pager if row["complete"])
                    for key in ("refused_budget", "maps_undone", "refused_room")} if pager else None
    result = dict(
        run=str(run), duration_s=(end-start).total_seconds(), complete_intervals=len(qualified), focus_cut=focus_cut,
        churn=totals, history_overflow=sum(m["churn"]["ceiling"]["history_overflow"] for m in qualified),
        gpu_medians=zone_medians, gpu_samples=zones, fg=fg, memory=memory,
        pager_cap=cap, pager_totals=pager_totals, pager=pager,
    )
    dest = output / run.name.split("-", 3)[-1]
    dest.with_suffix(".json").write_text(json.dumps(result, indent=2)+"\n", encoding="utf-8")
    with dest.with_suffix(".csv").open("w", encoding="utf-8", newline="") as f:
        pool_names = sorted({name for row in memory for name in row["pools_mib"]})
        fields = ["second", "line", "phase", "window_within", "local_mib", "budget_mib", "headroom_mib",
                  "shared_mib", "residual_mib", "accounted_mib", *pool_names, "free_heaps_mib", "free_tex_heaps_mib",
                  "free_other_heaps_mib", "pool_display_remainder_mib", "dxgi_display_remainder_mib",
                  "tex_pooled_blocks", "tex_pooled_mib", "tex_single_mib", "kept_mib", "reason", *COUNTERS, "history_overflow"]
        writer = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for m in memory:
            for reason, counters in m["churn"].items():
                writer.writerow(dict(m, reason=reason, **m["pools_mib"], **counters))
    print(json.dumps({k: v for k, v in result.items() if k not in ("memory", "fg", "gpu_samples", "pager")}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=pathlib.Path, nargs="+")
    parser.add_argument("--output", type=pathlib.Path, required=True)
    parser.add_argument("--allow-focus-cut", action="store_true", help="Use only the observed prefix for memory diagnosis")
    args = parser.parse_args()
    for path in args.run:
        summarize(path, args.output, args.allow_focus_cut)
