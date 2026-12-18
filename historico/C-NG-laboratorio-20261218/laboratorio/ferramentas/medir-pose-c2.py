"""Mede clareamentos e detalhe espacial em prints PrintWindow na mesma pose."""
import argparse
import bisect
import json
import math
import re
import statistics
from collections import deque
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image


PNG_NAME = re.compile(r"print-(\d+)s\.png$")
SERIES_NAME = re.compile(r"\d+-([\d.,]+)\.jpg$")
AXIS = re.compile(r"\b(pos|right|up|forward)=\[([^\]]+)\]")
PROJECTION = re.compile(r"\b(fov|aspect)=([0-9.eE+-]+)")


def read_pose_log(folder):
    t0 = datetime.fromisoformat(json.loads((folder / "resultado.json").read_text("utf-8-sig"))["t0"])
    log = folder / "play.log.err"
    ansi = re.compile(r"\x1b\[[0-9;]*m")
    poses = []
    with log.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if "test pose" not in line:
                continue
            line = ansi.sub("", line)
            at = datetime.fromisoformat(line.split()[0])
            axes = {key: [float(v) for v in raw.split(",")] for key, raw in AXIS.findall(line)}
            axes.update({key: float(raw) for key, raw in PROJECTION.findall(line)})
            pose = axes if len(axes) == 6 else None
            poses.append(((at - t0).total_seconds(), pose))
    poses.sort(key=lambda row: row[0])
    return [at for at, _ in poses], [pose for _, pose in poses]


def pose_at(log, at, max_age):
    times, poses = log
    i = bisect.bisect_right(times, at) - 1
    if i >= 0 and at - times[i] <= max_age:
        return poses[i]
    return None


def pose_matches(a, b, tolerances):
    if a is None or b is None or math.dist(a["pos"], b["pos"]) > tolerances["position"]:
        return False
    if abs(a["fov"] - b["fov"]) > tolerances["fov_rad"] or abs(a["aspect"] - b["aspect"]) > 0.001:
        return False
    for name in ("right", "up", "forward"):
        u, v = np.array(a[name]), np.array(b[name])
        dot = np.dot(u, v) / (np.linalg.norm(u) * np.linalg.norm(v))
        if not np.isfinite(dot) or dot < math.cos(tolerances["angle_rad"]):
            return False
    return True


def files(folder):
    candidates = []
    for path in (folder / "serie").glob("*.jpg"):
        match = SERIES_NAME.fullmatch(path.name)
        if match:
            candidates.append((float(match[1].replace(",", ".")), path))
    if not candidates:
        for path in folder.glob("print-*s.png"):
            match = PNG_NAME.fullmatch(path.name)
            if match:
                candidates.append((float(match[1]), path))
    return sorted(candidates)


def roi(image, bounds, sample_size=None):
    x0, y0, x1, y1 = bounds
    if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
        raise ValueError(f"ROI fora da imagem: {bounds}")
    px = tuple(round(value * size) for value, size in zip(bounds, image.size * 2))
    patch = image.crop(px).convert("L")
    if sample_size is not None:
        patch = patch.resize(sample_size, Image.Resampling.BOX)
    return np.asarray(patch, dtype=np.float32)


def signature(image, bounds):
    patch = roi(image, bounds, (48, 32))
    grad = np.concatenate((np.diff(patch, axis=0).ravel(), np.diff(patch, axis=1).ravel()))
    norm = np.linalg.norm(grad)
    if not norm:
        raise ValueError(f"âncora sem estrutura: {bounds}")
    return grad / norm


def laplacian_variance(patch):
    laplacian = (patch[:-2, 1:-1] + patch[2:, 1:-1] + patch[1:-1, :-2]
                 + patch[1:-1, 2:] - 4 * patch[1:-1, 1:-1])
    if not laplacian.size:
        raise ValueError("ROI de nitidez menor que 3×3 px")
    return float(np.var(laplacian))


def summarize(rows, name, threshold, step, baseline, minimum, maximum, history_s):
    """Freeze the pre-event baseline while bright samples continue."""
    runs = []
    run = []
    history = deque()
    level = None
    for row in rows:
        at = row["t"]
        while history and history[0][0] < at - history_s:
            history.popleft()
        score = row.get("regions", {}).get(name, {}).get("contrast")
        if run and (score is None or score - level < threshold or at - run[-1][0] > step):
            runs.append(run)
            run = []
        if score is None:
            continue
        if not run:
            level = baseline
            if level is None and len(history) >= 3:
                level = statistics.median(s for _, s in history)
        if level is not None and score - level >= threshold:
            run.append((at, score - level))
        else:
            history.append((at, score))
    if run:
        runs.append(run)
    last = rows[-1]["t"]
    episodes = []
    for run in runs:
        first, final = run[0][0], run[-1][0]
        span = round(final - first, 4)
        episodes.append({
            "start_s": first,
            "last_bright_sample_s": final,
            "samples": len(run),
            "span_s": span,
            "peak_delta": round(max(delta for _, delta in run), 3),
            "status": "persistente" if span > maximum else "longo" if span >= minimum else "duração_indeterminada",
            "continues_at_window_end": final == last,
        })
    return episodes


def measure(folder, spec, ref_size, ref_anchors, window, ref_pose):
    source = files(folder)
    if window:
        source = [(t, p) for t, p in source if window[0] <= t <= window[1]]
    if not source:
        raise ValueError(f"sem prints na janela: {folder}")
    if len({t for t, _ in source}) != len(source):
        raise ValueError(f"tempos de print repetidos: {folder}")
    pose_log = read_pose_log(folder) if ref_pose is not None else None
    if pose_log is not None and any(path.suffix == ".png" for _, path in source):
        raise ValueError("pareamento pelos logs requer timestamps reais da série")
    anchors, regions = spec["anchors"], spec["regions"]
    rows = []
    for t, path in source:
        row = {"t": t, "print": path.name}
        rows.append(row)
        with Image.open(path) as image:
            if image.size != ref_size:
                row["rejected"] = "dimensão"
                continue
            try:
                scores = [float(np.dot(sig, signature(image, box))) for sig, box in zip(ref_anchors, anchors)]
            except ValueError:
                row["rejected"] = "sem estrutura nas âncoras"
                continue
            row["anchor_similarity"] = [round(score, 4) for score in scores]
            votes = sum(score >= spec.get("anchor_min", 0.8) for score in scores)
            if votes < spec.get("anchor_votes", len(anchors)):
                row["rejected"] = "enquadramento ou oclusão nas âncoras"
                continue
            if pose_log is not None:
                pose = pose_at(pose_log, t, spec["pose"]["max_age"])
                if not pose_matches(ref_pose, pose, spec["pose"]):
                    row["rejected"] = "pose divergente ou ausente"
                    continue
            hits = {}
            row["regions"] = hits
            for name, region in regions.items():
                patch = roi(image, region["box"])
                hit = {"median_luma": float(np.median(patch))}
                if region.get("sharpness"):
                    hit["laplacian_variance"] = laplacian_variance(patch)
                if "light_ref" in region:
                    light = float(np.median(roi(image, region["light_ref"])))
                    hit["contrast"] = hit["median_luma"] - light
                hits[name] = hit
    t_pose = next((r["t"] for r in rows if "regions" in r), None)
    if t_pose is not None:
        for row in rows:
            if "regions" in row:
                row["s_since_first_pose"] = round(row["t"] - t_pose, 4)
    summary = {}
    for name, region in regions.items():
        values = [(r["t"], r["regions"][name]) for r in rows if "regions" in r]
        item = {"accepted": len(values)}
        summary[name] = item
        if not values:
            continue
        if "light_ref" in region:
            baseline_window = region.get("baseline_window")
            baseline = None
            if baseline_window:
                scores = [hit["contrast"] for t, hit in values if baseline_window[0] <= t <= baseline_window[1]]
                if len(scores) < 3:
                    item["shadow_status"] = "base insuficiente"
                    continue
                baseline = statistics.median(scores)
            item["shadow_baseline"] = baseline
            item["episodes"] = summarize(
                rows, name, region["brighten_by"], spec.get("max_gap_s", 0.25), baseline,
                spec.get("min_duration_s", 0.5), spec.get("max_duration_s", 10.0),
                spec.get("baseline_history_s", 8.0),
            )
        if region.get("sharpness"):
            sharp = [hit["laplacian_variance"] for _, hit in values]
            item["laplacian_variance_median"] = float(np.median(sharp))
            convergence = region.get("converged_window")
            if convergence:
                tail = [hit["laplacian_variance"] for t, hit in values if convergence[0] <= t <= convergence[1]]
                if len(tail) >= 3 and (reference := float(np.median(tail))) > 0:
                    item["converged_laplacian_variance"] = reference
                    for _, hit in values:
                        hit["detail_ratio"] = hit["laplacian_variance"] / reference
    longest = 0.0
    start = previous = None
    for row in rows:
        if "regions" not in row:
            start = previous = None
            continue
        t = row["t"]
        if previous is None or t - previous > spec.get("max_gap_s", 0.25):
            start = t
        longest = max(longest, t - start)
        previous = t
    return {
        "folder": str(folder), "size": ref_size, "t_first_pose": t_pose,
        "longest_contiguous_pose_s": round(longest, 4),
        "supports_long_event": longest >= spec.get("min_duration_s", 0.5),
        "summary": summary, "samples": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folders", type=Path, nargs="+")
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--reference", required=True, type=Path, help="print-âncora comum aos braços")
    parser.add_argument("--pose-at", type=float, help="tempo real do print-âncora na série de referência")
    parser.add_argument("--window", type=float, nargs=2)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    spec = json.loads(args.config.read_text("utf-8-sig"))
    ref_pose = None
    if args.pose_at is not None:
        name = SERIES_NAME.fullmatch(args.reference.name)
        if (not name or args.reference.parent.name != "serie"
                or abs(float(name[1].replace(",", ".")) - args.pose_at) > 0.0001):
            parser.error("--pose-at deve ser o timestamp real no nome do JPG da pasta serie")
        ref_pose = pose_at(read_pose_log(args.reference.parent.parent), args.pose_at, spec["pose"]["max_age"])
        if ref_pose is None:
            parser.error("a referência não tem pose válida perto do timestamp pedido")
    with Image.open(args.reference) as ref:
        ref_size = ref.size
        ref_anchors = [signature(ref, box) for box in spec["anchors"]]
    result = {
        "reference": str(args.reference),
        "pose_reference": ref_pose,
        "config": spec,
        "runs": [measure(folder, spec, ref_size, ref_anchors, args.window, ref_pose) for folder in args.folders],
    }
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
