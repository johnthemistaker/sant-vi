"""Summarize controlled gameplay captures without conflating host clocks."""
import argparse
import datetime as dt
import json
import pathlib
import re
import statistics
import subprocess
import sys

ESC = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
DXGI = re.compile(
    r"card's own memory in use (\d+) of a budget of (\d+), the PC's shared with the card in "
    r"use (\d+) of (\d+); on the card and in no pool \([^\n]*?\): (-?\d+)"
)
DXGI_SHORT = re.compile(
    r"card's own in use (\d+) MB of a budget of (\d+) MB, the PC's shared with the card "
    r"in use (\d+) MB of (\d+) MB"
)
MIP = re.compile(r"(\d+) kept textures dropped for it \((\d+) MB\)")
CARD = re.compile(r"graphics queue ([\d.]+) ms in \d+ kinds, compute queue ([\d.]+) ms")
GAP = re.compile(r"between lists: a submission not yet sent ([\d.]+) \(")
OOM = re.compile(r"slDLSSG(?:GetState|SetOptions)\b.*\bresult=39\b|\[manageVRAM\]", re.I)
FG = re.compile(r"\bpresented_each=(\d+)\b|\bframe generation:[^\n]*\b(\d+) frames per present\b", re.I)


def summarize(run, dest):
    parser = pathlib.Path(__file__).resolve().parent.parent / "evidencias/otimizacao-profunda/resumir-jogo.py"
    result = json.loads(
        subprocess.check_output([sys.executable, "-B", str(parser), str(run)], encoding="utf-8")
    )
    marks = []
    for line in (run / "marcos.log").read_text(encoding="utf-8-sig").splitlines():
        at, _, message = line.partition(" ")
        marks.append((dt.datetime.fromisoformat(at), message))
    start = next(at for at, m in marks if m.startswith(("amostra nativa do título iniciou", "ETW iniciado")))
    end = next(at for at, m in marks if m.startswith(("amostra nativa do título concluída", "ETW concluído", "ETW sem intervalos")))
    prev_memory = None
    mem, gpu, oom, fg, errors = [], [], [], [], []
    text = (run / "play.err").read_text(encoding="utf-8", errors="replace")
    for no, raw in enumerate(text.splitlines(), 1):
        line = ESC.sub("", raw)
        try:
            at = dt.datetime.fromisoformat(line.split(" ", 1)[0])
        except ValueError:
            continue
        t = round((at - start).total_seconds(), 3)
        within = start <= at <= end
        if sample := DXGI.search(line):
            local, budget, shared, shared_budget, residual = map(int, sample.groups())
            mip = MIP.search(line)
            mem.append(
                dict(
                    line=no, second=t, in_sample=within,
                    complete_interval=within and prev_memory is not None and prev_memory >= start,
                    local_mib=local, budget_mib=budget, headroom_mib=budget-local,
                    shared_mib=shared, shared_budget_mib=shared_budget, residual_mib=residual,
                    mip_drops=int(mip[1]) if mip else None, mip_drop_mib=int(mip[2]) if mip else None,
                )
            )
            prev_memory = at
        elif sample := DXGI_SHORT.search(line):
            local, budget, shared, shared_budget = map(int, sample.groups())
            mem.append(dict(line=no, second=t, in_sample=within, complete_interval=False,
                            local_mib=local, budget_mib=budget, headroom_mib=budget-local,
                            shared_mib=shared, shared_budget_mib=shared_budget, residual_mib=None,
                            mip_drops=None, mip_drop_mib=None))
        if within and (zone := CARD.search(line)) and "the card's time by what ran" in line:
            gap = GAP.search(line)
            gpu.append(dict(line=no, second=t, graphics_ms=float(zone[1]), compute_ms=float(zone[2]),
                            gap_before_send_ms=float(gap[1]) if gap else None))
        if OOM.search(line):
            oom.append(dict(line=no, second=t, in_sample=within, message=line))
        if fg_status := FG.search(line):
            fg.append(dict(line=no, second=t, in_sample=within, presented_each=int(fg_status[1] or fg_status[2])))
        if "0x887A0005" in line or "device removed after" in line.lower():
            errors.append(dict(line=no, second=t, message=line))
    for event in oom:
        # A nearby DXGI sample is context, not a reading made by Streamline at the fault.
        nearest = min(mem, key=lambda s: abs(s["second"] - event["second"]), default=None)
        if nearest and abs(nearest["second"] - event["second"]) <= 15:
            event["nearest_dxgi"] = nearest
    live = [row for row in mem if row["in_sample"]]
    complete = [row for row in live if row["complete_interval"] and row["mip_drops"] is not None]
    result.update(
        memory=mem, gpu=gpu, streamline_oom=oom, fg_presents=fg, device_removed=errors,
        peak_local_mib=max((s["local_mib"] for s in live), default=None),
        min_headroom_mib=min((s["headroom_mib"] for s in live), default=None),
        peak_shared_mib=max((s["shared_mib"] for s in live), default=None),
        peak_residual_mib=max((s["residual_mib"] for s in live if s["residual_mib"] is not None), default=None),
        mip_complete_intervals=len(complete),
        mip_drops=sum(row["mip_drops"] for row in complete) if complete else None,
        mip_drop_mib=sum(row["mip_drop_mib"] for row in complete) if complete else None,
        median_graphics_ms=statistics.median(g["graphics_ms"] for g in gpu) if gpu else None,
        median_gap_before_send_ms=(statistics.median(gaps) if (gaps := [g["gap_before_send_ms"] for g in gpu if g["gap_before_send_ms"] is not None]) else None),
    )
    (dest / f"{run.name}.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in (
        "run", "duration_s", "fps", "prep", "title_intervals", "median_graphics_ms", "median_gap_before_send_ms",
        "peak_local_mib", "min_headroom_mib", "peak_shared_mib", "peak_residual_mib", "mip_drops"
    ) if k in result}, ensure_ascii=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("run", nargs="+", type=pathlib.Path)
    cli.add_argument("--output", required=True, type=pathlib.Path)
    args = cli.parse_args()
    for item in args.run:
        summarize(item, args.output)
