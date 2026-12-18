"""Detecta quedas curtas de luminância com retorno em regiões estáveis.

Uso: python medir-piscadas2.py [--roi x0,y0,x1,y1 | --recorte-px x0,y0,x1,y1]
                              [--janela-s inicio,fim] [--saida pasta] rodadas...
A ROI por tile inclui as duas pontas. O recorte em pixels exclui x1 e y1
como o Pillow e trata a região como uma única série de luma.
Cada quadro é um print da série. A amostragem pode pular quadros renderizados.
A remoção de uma sombra pode clarear o tile, fora do sinal medido aqui.
"""
import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from math import isfinite
from pathlib import Path
from statistics import median

from PIL import Image

GRID_X, GRID_Y = 32, 18
MAX_FRAMES = 10
BASE_FRAMES = 8
MIN_DROP = 8.0
RETURN_TOL = 3.0
PERIOD_MIN, PERIOD_MAX = 4.0, 6.0
FRAME_NAME = re.compile(r"(\d+)-(\d+(?:[.,]\d+)?)\.jpg", re.IGNORECASE)


@dataclass(frozen=True)
class Drop:
    inicio: int
    retorno: int
    queda: float


def motion(values):
    """Separa atividade persistente de excursões breves entre trechos estáveis."""
    ordered = sorted(values)
    spread = ordered[9 * (len(ordered) - 1) // 10] - ordered[(len(ordered) - 1) // 10]
    center = median(ordered)
    outside = sum(abs(value - center) > RETURN_TOL for value in values) / len(values)
    changes = sum(abs(a - b) > RETURN_TOL for a, b in zip(values, values[1:])) / (len(values) - 1)
    return spread > 2 * MIN_DROP and (outside > 0.35 or changes > 0.18)


def plateau(values, level):
    # One noisy sample does not invalidate either plateau.
    return sum(abs(value - level) <= RETURN_TOL for value in values) >= BASE_FRAMES - 1


def short_drops(values, timestamps, max_gap):
    """Compara o trecho anterior com o posterior e mede a duração até o retorno."""
    start = BASE_FRAMES
    stop = len(values) - BASE_FRAMES
    while start < stop:
        current, previous = values[start], values[start - 1]
        if previous - current < MIN_DROP - RETURN_TOL:
            start += 1
            continue
        before = values[start - BASE_FRAMES:start]
        baseline = median(before)
        if (
            baseline - current < MIN_DROP
            or abs(previous - baseline) > RETURN_TOL
            or not plateau(before, baseline)
        ):
            start += 1
            continue

        end = start + 1
        while end < stop and end - start <= MAX_FRAMES and values[end] < baseline - RETURN_TOL:
            end += 1
        after = values[end:end + BASE_FRAMES]
        if (
            end - start <= MAX_FRAMES
            and len(after) == BASE_FRAMES
            and abs(values[end] - baseline) <= RETURN_TOL
            and plateau(after, baseline)
            and all(timestamps[i] - timestamps[i - 1] <= max_gap for i in range(start, end + 1))
        ):
            yield Drop(start, end, round(baseline - min(values[start:end]), 2))
        # Keep looking for a new onset even when an excursion did not return.
        start = end if end - start <= MAX_FRAMES else start + 1


def periods(times):
    gaps = [round(b - a, 3) for a, b in zip(times, times[1:])]
    in_band = []
    longest = streak = 0
    for gap in gaps:
        if PERIOD_MIN <= gap <= PERIOD_MAX:
            in_band.append(gap)
            streak += 1
            longest = max(longest, streak)
        else:
            streak = 0
    return {
        "intervalos_s": gaps,
        "mediana_intervalos_s": median(gaps) if gaps else None,
        "periodo_4_6_mediano_s": median(in_band) if in_band else None,
        "intervalos_4_6": len(in_band),
        "consecutivos_4_6": longest,
    }


def read_roi(value):
    try:
        x0, y0, x1, y1 = map(int, value.split(","))
    except ValueError as err:
        raise argparse.ArgumentTypeError("use x0,y0,x1,y1") from err
    if not (0 <= x0 <= x1 < GRID_X and 0 <= y0 <= y1 < GRID_Y):
        raise argparse.ArgumentTypeError("ROI fora da grade 32×18")
    return x0, y0, x1, y1


def read_crop(value):
    try:
        x0, y0, x1, y1 = map(int, value.split(","))
    except ValueError as err:
        raise argparse.ArgumentTypeError("use x0,y0,x1,y1 em pixels") from err
    if x0 < 0 or y0 < 0 or x0 + 2 > x1 or y0 + 2 > y1:
        raise argparse.ArgumentTypeError("use recorte com pelo menos 2×2 pixels")
    return x0, y0, x1, y1


def read_window(value):
    try:
        start, end = map(float, value.split(","))
    except ValueError as err:
        raise argparse.ArgumentTypeError("use inicio,fim em segundos") from err
    if not (isfinite(start) and isfinite(end) and 0 <= start < end):
        raise argparse.ArgumentTypeError("a janela precisa de dois segundos crescentes")
    return start, end


def load_frames(series, tiles, crop, window=None):
    frames = []
    for path in series.glob("*.jpg"):
        name = FRAME_NAME.fullmatch(path.name)
        if not name:
            raise ValueError(f"nome de print inválido: {path.name}")
        timestamp = float(name[2].replace(",", "."))
        if window and not window[0] <= timestamp <= window[1]:
            continue
        with Image.open(path) as image:
            frames.append((int(name[1]), timestamp, path, image.size))
    frames.sort()
    if not frames:
        raise ValueError("série vazia")
    # PrintWindow can pick up a tooltip or a different window. Its dimensions
    # invalidate a fixed region. Keep the dominant geometry and retain the time gaps.
    frame_size, matching = Counter(size for _, _, _, size in frames).most_common(1)[0]
    if matching * 2 <= len(frames):
        raise ValueError("nenhuma dimensão de print é majoritária")
    discarded = len(frames) - matching
    frames = [frame for frame in frames if frame[3] == frame_size]
    if len(frames) < 2 * BASE_FRAMES + MAX_FRAMES + 1:
        raise ValueError(f"série curta ({len(frames)} prints da dimensão majoritária)")
    indexes, timestamps, _, _ = zip(*frames)
    if any(b <= a for a, b in zip(indexes, indexes[1:])) or any(
        b <= a for a, b in zip(timestamps, timestamps[1:])
    ):
        raise ValueError("índices dos prints e tempos devem ser estritamente crescentes")
    values = {tile: [] for tile in tiles}
    for _, _, path, _ in frames:
        with Image.open(path) as image:
            if crop:
                if crop[2] > image.width or crop[3] > image.height:
                    raise ValueError(f"recorte {crop} fora do print {path.name} ({image.width}×{image.height})")
                grid = image.crop(crop).convert("L").resize((1, 1), Image.Resampling.BOX)
            else:
                grid = image.convert("L").resize((GRID_X, GRID_Y), Image.Resampling.BOX)
            for tile in tiles:
                values[tile].append(grid.getpixel(tile))
    return timestamps, values, frame_size, discarded


def group_times(events, timestamps):
    """Agrupa inícios em até dois prints do primeiro, evitando cadeias longas."""
    groups = []
    for frame, tile in sorted(events):
        if not groups or frame - groups[-1][0] > 2:
            groups.append((frame, {tile}))
        else:
            groups[-1][1].add(tile)
    return [{"t": timestamps[frame], "tiles": sorted(tiles)} for frame, tiles in groups]


def measure(folder, roi, crop=None, window=None):
    x0, y0, x1, y1 = roi
    tiles = [(0, 0)] if crop else [(x, y) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1)]
    timestamps, values, frame_size, discarded = load_frames(folder / "serie", tiles, crop, window)
    frame_delta = median(b - a for a, b in zip(timestamps, timestamps[1:]))
    moving = []
    per_tile = []
    event_times = []
    for tile, samples in values.items():
        if motion(samples):
            moving.append(tile)
            continue
        drops = list(short_drops(samples, timestamps, max_gap=2.5 * frame_delta))
        if not drops:
            continue
        times = [timestamps[event.inicio] for event in drops]
        event_times.extend((event.inicio, tile) for event in drops)
        per_tile.append({
            "tile": tile,
            "eventos": [
                {
                    **asdict(event),
                    "t": timestamps[event.inicio],
                    "t_retorno": timestamps[event.retorno],
                    "prints": event.retorno - event.inicio,
                }
                for event in drops
            ],
            **periods(times),
        })
    per_tile.sort(key=lambda item: (
        -item["consecutivos_4_6"], -item["intervalos_4_6"], -len(item["eventos"]), item["tile"],
    ))
    episodes = group_times(event_times, timestamps)
    duration = timestamps[-1] - timestamps[0]
    return {
        "rodada": folder.name,
        "roi": None if crop else roi,
        "recorte_px": crop,
        "janela_s": window,
        "prints": len(timestamps),
        "dimensao_px": frame_size,
        "prints_dimensao_divergente": discarded,
        "duracao_s": round(duration, 3),
        "prints_por_s": round((len(timestamps) - 1) / duration, 2),
        "limiar_queda": MIN_DROP,
        "tolerancia_retorno": RETURN_TOL,
        "tiles_total": len(tiles),
        "tiles_movimento": moving,
        "eventos_tile": len(event_times),
        "episodios": episodes,
        "tiles_4_6": [item["tile"] for item in per_tile if item["consecutivos_4_6"] >= 2],
        "por_tile": per_tile,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rodadas", type=Path, nargs="+")
    region = parser.add_mutually_exclusive_group()
    region.add_argument("--roi", type=read_roi, default=(0, 0, GRID_X - 1, GRID_Y - 1))
    region.add_argument("--recorte-px", type=read_crop, help="retângulo exato no JPG, x0,y0,x1,y1")
    parser.add_argument("--saida", type=Path, help="pasta para os JSON de todas as rodadas")
    parser.add_argument("--janela-s", type=read_window, help="intervalo incluso, em segundos relativos a t0")
    args = parser.parse_args()
    if args.saida:
        args.saida.mkdir(parents=True, exist_ok=True)

    failed = False
    for folder in args.rodadas:
        try:
            result = measure(folder, args.roi, args.recorte_px, args.janela_s)
            path = args.saida / f"{folder.name}.piscadas2.json" if args.saida else folder / "piscadas2.json"
            path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        except (OSError, ValueError) as err:
            print(f"{folder}: {err}", file=sys.stderr)
            failed = True
            continue
        print(json.dumps({
            "rodada": result["rodada"],
            "prints": result["prints"],
            "prints_dimensao_divergente": result["prints_dimensao_divergente"],
            "movimento": len(result["tiles_movimento"]),
            "quedas_tile": result["eventos_tile"],
            "episodios": len(result["episodios"]),
            "tiles_4_6": result["tiles_4_6"],
            "saida": str(path),
        }, ensure_ascii=False))
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())

