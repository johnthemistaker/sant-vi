"""Medição Sant-VI NG, Sant-VI 3.8 e CNF. Python 3.10+, só biblioteca padrão."""
import argparse
import bisect
from collections import defaultdict
import csv
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import re
from statistics import mean

ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
TIME = re.compile(r"^\d{4}-\d\d-\d\dT[\d:.]+Z")
PRESENT_BATCH = re.compile(r"times between presents over (\d+) frames: .*?longest ([\d.]+)")
DRAW_SAMPLE = re.compile(r"([\d.]+) fps, ([\d.]+) ms/frame .*?, ([\d.]+) draws/frame")
EFFECTIVE = re.compile(r"NG_EFFECTIVE upscaler=(\w+) render=(\d+x\d+) output=(\d+x\d+) mode=(\w+) fg=(\d+) reflex=(\w+)")
LEGACY_DLSS = re.compile(r"DLSS: feature made .*?render=(\d+x\d+) output=(\d+x\d+) perf_quality=(\d+)")
NG_RT = re.compile(r"NG_RT mode=(\w+) tier=([\d.]+)")
QUALITY = {"0": "performance", "1": "balanced", "2": "quality", "3": "ultra_performance", "5": "dlaa"}
LEGACY_DRAW = re.compile(r"(\d+) draws/frame, dropped")
BUSY = ("CPUBusy", "CPUWait", "GPUBusy", "GPUWait")


def iso(text):
    return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() if text else None


def utc(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc).isoformat()


def number(value):
    try:
        parsed = float(value)
        return parsed if math.isfinite(parsed) and parsed >= 0 else None
    except (ValueError, TypeError):
        return None


def lines(path):
    if path.is_file():
        with path.open(encoding="utf-8-sig", errors="replace") as stream:
            yield from stream


def csv_rows(path):
    if path.is_file():
        with path.open(encoding="utf-8-sig", errors="replace", newline="") as stream:
            yield from csv.DictReader(stream)


@dataclass
class Span:
    begin: float
    end: float
    count: int = 1
    longest: float | None = None
    busy: dict = field(default_factory=dict)
    batch: bool = False

    @property
    def ms(self):
        return (self.end - self.begin) * 1000


class Clock:
    def __init__(self, config, marker_rows, frame_header):
        frequency = re.search(r"qpc_frequency=(\d+)", frame_header)
        self.hz = int(frequency[1]) if frequency else config.get("qpc_frequencia")
        # QPC and UTC are anchored at launch, or by an old external marker.
        self.anchor = config.get("qpc_inicio", config.get("qpc_inicio_coleta"))
        self.wall = iso(config.get("inicio_utc") or config.get("utc_inicio"))
        if self.anchor is None or self.wall is None:
            for marker in marker_rows:
                if marker.get("utc") and marker.get("qpc", "").isdigit():
                    self.anchor, self.wall = int(marker["qpc"]), iso(marker["utc"])
                    break

    def convert(self, qpc):
        if not self.hz:
            return None
        if self.wall is not None and self.anchor is not None:
            return self.wall + (qpc - self.anchor) / self.hz
        return qpc / self.hz


def read_log(path):
    started = ended = loading = loaded = last_timestamp = None
    effective, draws, reports, submissions, warnings, controls = [], [], [], [], [], []
    rt = None
    legacy_off = {}
    for raw in lines(path):
        line = ANSI.sub("", raw)
        ts = TIME.match(line)
        timestamp = iso(ts[0]) if ts else None
        if timestamp is not None:
            if started is None:
                started = timestamp
            last_timestamp = timestamp
            if "driving controls (the player is in a vehicle)" in line:
                controls.append((timestamp, "drive"))
            elif "on-foot controls (the player is on foot)" in line:
                controls.append((timestamp, "foot"))
        if ("title: suspending" in line or "title exited with" in line or
                "window closed: suspending" in line or "unhandled exception" in line.lower()):
            if ended is None:
                ended = timestamp
        if "creations in earlier runs are queued" in line or "NG_PHASE loading" in line:
            loading = timestamp
        if "the title's render phases are built" in line or "NG_PHASE loaded" in line:
            loaded = timestamp
        if found := EFFECTIVE.search(line):
            upscaler, render, output, mode, fg, reflex = found.groups()
            effective.append((timestamp, dict(upscaler=upscaler, render=render, output=output, mode=mode, fg=int(fg), reflex=reflex), "NG"))
        elif found := LEGACY_DLSS.search(line):
            render, output, quality = found.groups()
            effective.append((timestamp, dict(upscaler="dlss", render=render, output=output, mode=QUALITY.get(quality)), "legado"))
        if found := NG_RT.search(line):
            rt = {"rt": found[1], "tier": found[2], "origem_rt": "NG_RT"}
        elif "host ray tracing: on, the triangles" in line and rt is None:
            rt = {"rt": "hardware", "origem_rt": "log legado de inicialização"}
        if "fixed by the environment:" in line:
            if re.search(r"reflex=off \(LARP_REFLEX\)", line):
                legacy_off["reflex"] = "off"
        if "frame generation off at the start" in line:
            legacy_off["fg"] = 0
        if "frame generation: on" in line or "Reflex: low latency mode on" in line:
            warnings.append("Log aponta transição de FG ou Reflex para ligado: " + line.strip())
        if "NG_MEASUREMENT_ERROR" in line:
            warnings.append(line.strip())
        if timestamp is None:
            continue
        if draw := DRAW_SAMPLE.search(line):
            draws.append((timestamp, float(draw[3]), float(draw[2])))
        elif draw := LEGACY_DRAW.search(line):
            draws.append((timestamp, float(draw[1]), None))
        if batch := PRESENT_BATCH.search(line):
            reports.append((timestamp, int(batch[1]), float(batch[2])))
        if "submission frame" in line and (frame := re.search(r"\bframe_us=(\d+)", line)):
            ms = int(frame[1]) / 1000
            if ms > 0:
                submissions.append(Span(timestamp - ms / 1000, timestamp))
    use_ng = any(origin == "NG" for _, _, origin in effective)
    configs = [
        dict(values, **(legacy_off if origin == "legado" else {}), origem=origin, log_utc_unix_s=t)
        for t, values, origin in effective if not use_ng or origin == "NG"
    ]
    for config in configs:
        config.update(rt or {})
    batches = [
        Span(previous[0], current[0], current[1], current[2], batch=True)
        for previous, current in zip(reports, reports[1:]) if previous[0] < current[0]
    ]
    return configs, sorted(draws), batches, submissions, warnings, (started, ended, loading, loaded, last_timestamp), controls


def parse_presentmon(path, clock, requested_pid):
    groups = defaultdict(list)
    for row in csv_rows(path):
        pid, chain = row.get("ProcessID", ""), row.get("SwapChainAddress", "")
        ticks = row.get("CPUStartQPC") or row.get("CPUStartTime") or row.get("QPCTime")
        if not pid or not chain or not ticks or not ticks.isdigit() or (requested_pid and pid != str(requested_pid)):
            continue
        seconds = clock.convert(int(ticks))
        if seconds is not None:
            groups[(pid, chain)].append((seconds, {key: number(row.get(key)) for key in BUSY}))
    if not groups:
        return [], None
    selected = max(groups, key=lambda key: (len(groups[key]), key))
    rows = sorted(groups[selected], key=lambda row: row[0])
    return [
        Span(start[0], end[0], busy=end[1])
        for start, end in zip(rows, rows[1:]) if start[0] < end[0]
    ], {"pid": int(selected[0]), "swapchain": selected[1], "grupos_csv": len(groups)}


def parse_frames(path, clock):
    values = []
    legacy = False
    for line in lines(path):
        if line.startswith("#"):
            continue
        pair = line.split()
        if len(pair) == 2 and all(value.isdigit() for value in pair):
            index, stamp = map(int, pair)
            # 3.8 uses Unix UTC in microseconds in the same two-column shape.
            legacy = not clock.hz and stamp >= 10**15
            seconds = stamp / 1e6 if legacy else clock.convert(stamp)
            if seconds is not None:
                values.append((index, seconds))
    return [
        Span(start[1], end[1]) for start, end in zip(values, values[1:])
        if end[1] > start[1] and end[0] == start[0] + 1
    ], "Unix UTC µs (3.8)" if legacy else "QPC pós-DXGI"


def percentile(sorted_values, percent):
    if not sorted_values:
        return None
    index = (len(sorted_values) - 1) * percent / 100
    low = math.floor(index)
    high = math.ceil(index)
    return sorted_values[low] + (sorted_values[high] - sorted_values[low]) * (index - low)


def temporal(spans, continuous):
    if not continuous or any(span.batch for span in spans):
        return [dict(inicio_rel_s=span.begin - spans[0].begin, duracao_s=span.ms / 1000, fps=span.count * 1000 / span.ms)
                for span in spans] if any(span.batch for span in spans) else []
    start, end = spans[0].begin, spans[-1].end
    width = 10
    counts = [0] * max(1, math.ceil((end - start) / width))
    for span in spans:
        i = min(len(counts) - 1, max(0, math.ceil((span.end - start) / width) - 1))
        counts[i] += 1
    return [dict(inicio_rel_s=i * width, duracao_s=duration, fps=count / duration)
            for i, count in enumerate(counts) if (duration := min(width, end - start - i * width)) > 0]


def summarize(spans, continuous=False):
    if not spans:
        return None
    seconds = math.fsum(span.end - span.begin for span in spans)
    count = sum(span.count for span in spans)
    batched = spans[0].batch
    samples = [] if batched else sorted(span.ms for span in spans)
    busy = {}
    for key in BUSY:
        values = sorted(span.busy[key] for span in spans if span.busy.get(key) is not None)
        if values:
            busy[key] = dict(n=len(values), p50_ms=percentile(values, 50), p95_ms=percentile(values, 95))
    lows = {}
    for fraction, name in ((0.01, "low_1pct"), (0.001, "low_0_1pct")):
        lows[name] = 1000 / mean(samples[-math.ceil(len(samples) * fraction):]) if len(samples) * fraction >= 1 else None
    result = dict(intervalos=count, duracao_s=seconds, fps=count / seconds,
                  media_ms=seconds * 1000 / count, max_ms=max(span.longest if batched else span.ms for span in spans),
                  **{f"p{p}_ms": percentile(samples, p) for p in (50, 95, 99)}, **lows, busy_ms=busy)
    if batched:
        result["lotes"] = len(spans)
        result["lotes_max_acima"] = {threshold: sum(span.longest > threshold for span in spans) for threshold in (200, 300)}
    else:
        result["travadas_por_minuto"] = {
            threshold: sum(ms > threshold for ms in samples) * 60 / seconds for threshold in (200, 300)
        }
        result["fracao_tempo_abaixo_fps"] = {
            fps: math.fsum(ms for ms in samples if ms > 1000 / fps) / (seconds * 1000) for fps in (10, 15, 20, 25, 30)
        }
    if continuous:
        result["distribuicao_temporal"] = temporal(spans, continuous)
    return result


def marks(marker_rows, clock):
    pairs = []
    opened = None
    for row in marker_rows:
        name = row.get("evento")
        tick = row.get("qpc", "")
        value = clock.convert(int(tick)) if tick.isdigit() else None
        edge = value if value is not None else iso(row.get("utc"))
        if edge is None:
            continue
        if name == "inicio":
            opened = edge
        if name == "fim" and opened is not None and edge > opened:
            pairs.append((opened, edge))
            opened = None
    return pairs, opened is not None


def inside(spans, windows):
    return [span for span in spans if any(begin <= span.begin < span.end <= end for begin, end in windows)]


def classify(spans, pairs, phase_times, draws, wall_clock, finish=None):
    startup, shutdown, loading, loaded, last_log = phase_times if wall_clock else (None,) * 5
    if not spans:
        return {}, {}
    begin, end = spans[0].begin, spans[-1].end
    if startup is not None and startup > end:
        startup = None
    phases = dict(startup=None, menu=None, carregamento=None, gameplay=None, encerramento=None)
    if startup is not None:
        phases["startup"] = {"duracao_s_ate_primeiro_intervalo": max(0.0, begin - startup)}
    if shutdown is not None:
        terminal_edge = max(end, finish or last_log or shutdown)
        shutdown_metrics = summarize(inside(spans, [(shutdown, terminal_edge)])) or {}
        phases["encerramento"] = dict(shutdown_metrics, janela_de_parede_s=max(0.0, terminal_edge - shutdown))
    if loading is not None and loaded is not None and loading < loaded:
        loading_metrics = summarize(inside(spans, [(loading, loaded)])) or {}
        phases["carregamento"] = dict(loading_metrics, janela_de_parede_s=loaded - loading)
    timeline = [row[0] for row in draws] if wall_clock else []
    strata = defaultdict(list)
    for span in spans:
        if (shutdown is not None and span.end >= shutdown) or (
            loading is not None and loaded is not None and loading < span.end <= loaded
        ):
            continue
        index = bisect.bisect_left(timeline, span.end)
        # Periodic samples describe the preceding window. Drop classification
        # past the final sample, while preserving these intervals in "geral".
        draw = draws[index][1] if index < len(timeline) else None
        if draw is not None and draw < 2000:
            strata["baixa atividade (menu possível)"].append(span)
        if draw is not None and draw >= 2000:
            strata["gameplay estimado (draws >= 2000)"].append(span)
            if draw >= 8000:
                strata["cidade densa (draws >= 8000)"].append(span)
            for low, high in ((4000, 6000), (6000, 8000), (8000, 10000), (10000, 14000)):
                if low <= draw < high:
                    strata[f"draws [{low},{high})"].append(span)
    phases["menu"] = summarize(strata.get("baixa atividade (menu possível)", []))
    phases["gameplay"] = summarize(inside(spans, pairs)) if pairs else None
    return phases, {label: summarize(segment) for label, segment in strata.items()}


def legacy_drive_windows(drive, draws):
    """Reproduce as fronteiras de carro da 3.8 nos eventos históricos."""
    times = [row[0] for row in draws]
    windows = []
    for start, end in drive:
        left = bisect.bisect_left(times, start)
        right = bisect.bisect_right(times, end)
        previous = draws[left-1][1] if left else 0
        active = last = None
        for timestamp, activity, _ in draws[left:right]:
            if activity >= 2000:
                if active is None:
                    active = start if previous >= 2000 else timestamp
                last = timestamp
            elif active is not None:
                if last > active:
                    windows.append((active, last))
                active = None
            previous = activity
        if active is not None and last > active:
            windows.append((active, last))
    return windows


def analyze(folder):
    conf_path = folder / "config.json"
    config = json.loads(conf_path.read_text(encoding="utf-8-sig")) if conf_path.is_file() else {}
    marker_rows = list(csv_rows(folder / "marcos.csv"))
    frame_path = folder / "frames.txt"
    clock = Clock(config, marker_rows, next(lines(frame_path), ""))
    actual, draws, batches, submissions, warnings, phase_times, controls = read_log(folder / "play.log")
    spans, pm = parse_presentmon(folder / "presentmon.csv", clock, config.get("pid"))
    phase_wall_clock = clock.wall is not None
    if spans:
        source = "presentmon.csv"
        unit = "intervalos entre CPUStartQPC consecutivos do mesmo PID/swapchain; quadros apresentados"
    else:
        spans, basis = parse_frames(frame_path, clock)
        if spans:
            source, unit = "frames.txt", f"intervalos entre retornos DXGI aceitos consecutivos; {basis}"
            phase_wall_clock = phase_wall_clock or basis.startswith("Unix")
        elif batches:
            spans, source = batches, "play.log (lotes CNF)"
            unit = "contagem do lote atual / tempo entre fins consecutivos de lote; aproximação em UTC"
            phase_wall_clock = True
        elif submissions:
            spans, source, unit = submissions, "play.log (submissões 3.8)", "soma de frame_us por submissão; relógio UTC de escrita do log"
            phase_wall_clock = True
        else:
            source, unit = "indisponível", "sem amostras utilizáveis"
    pairs, open_marker = marks(marker_rows, clock)
    marked = inside(spans, pairs)
    if open_marker:
        warnings.append("Há início de trecho sem fim correspondente.")
    expected = config.get("pedido")
    invalid = []
    if expected:
        if not actual:
            invalid.append("Sem evidência da criação NGX/DLSS.")
        for i, entry in enumerate(actual, 1):
            mismatches = [f"{key}: pedido={value}, efetivo={entry.get(key)}" for key, value in expected.items()
                          if entry.get(key) != value]
            if mismatches:
                invalid.append(f"Criação NGX #{i}: " + "; ".join(mismatches))
        invalid.extend(warnings)
    capture_failures = config.get("falhas", [])
    compare = not invalid and not capture_failures and bool(marked) and source == "presentmon.csv"
    if expected and not compare:
        if not marked:
            capture_failures = [*capture_failures, "Sem intervalo inteiro entre marcos de início e fim."]
        if source != "presentmon.csv":
            capture_failures = [*capture_failures, "Sem quadros utilizáveis de PresentMon."]
    finish = iso(config.get("fim_utc") or config.get("utc_fim"))
    phases, strata = classify(spans, pairs, phase_times, draws, phase_wall_clock, finish)
    _, marked_strata = classify(marked, pairs, phase_times, draws, phase_wall_clock, finish)
    gameplay_origin = "marcos" if phases.get("gameplay") else None
    if controls and phase_wall_clock and spans:
        limit = phase_times[1] or spans[-1].end
        drive = [
            (t, min(limit, controls[i+1][0] if i+1 < len(controls) else limit))
            for i, (t, kind) in enumerate(controls) if kind == "drive" and t < limit
        ]
        phases["carro_legado_por_controles"] = summarize(inside(spans, drive))
        phases["carro_legado_controles_e_draws"] = summarize(inside(spans, legacy_drive_windows(drive, draws)))
        if not gameplay_origin:
            if phases.get("carro_legado_controles_e_draws"):
                phases["gameplay"] = phases["carro_legado_controles_e_draws"]
                gameplay_origin = "controles de direção e draws >= 2000, legado"
            elif phases.get("carro_legado_por_controles"):
                phases["gameplay"] = phases["carro_legado_por_controles"]
                gameplay_origin = "controles de direção legados"
    if not gameplay_origin and strata.get("gameplay estimado (draws >= 2000)"):
        phases["gameplay"] = strata["gameplay estimado (draws >= 2000)"]
        gameplay_origin = "draws >= 2000, estimativa"
    return dict(
        fonte=source, denominador=unit, presentmon=pm, efetivo=actual, pedido=expected,
        comparacao_valida=compare if expected else None,
        configuracao_valida=(bool(actual) and not invalid) if expected else None,
        divergencias=invalid, falhas_de_coleta=capture_failures, avisos=warnings,
        geral=summarize(spans, continuous=True), marcado=summarize(marked, continuous=len(pairs) == 1),
        marcos=[dict(inicio=a, fim=b, duracao_de_parede_s=b-a) for a,b in pairs],
        gameplay_origem=gameplay_origin,
        acuracia_fases="Gameplay pelos marcos quando presentes. Menu por draws < 2000 é aproximação. Carregamento/encerramento requerem eventos observáveis.",
        fases=phases, estratos=strata, estratos_marcados=marked_strata,
    )


def display(report):
    result = []
    if report["pedido"] and not report["comparacao_valida"]:
        result.append("COMPARAÇÃO INVÁLIDA")
    result += [f"Fonte: {report['fonte']}", f"Denominador: {report['denominador']}"]
    result += ["FPS = contagem de intervalos / soma das durações. O primeiro carimbo ancora o primeiro intervalo.",
               "Recortes usam intervalos inteiros entre as bordas. 1%/0,1% low = inverso da média dos piores 1%/0,1%,",
               "com pelo menos 100/1000 intervalos. Percentis por quadro ficam indisponíveis para lotes.",
               report["acuracia_fases"]]
    result.extend(report["divergencias"] or report["avisos"])
    result.extend(report["falhas_de_coleta"])

    def label(value):
        return f"{value:.2f}" if value is not None else "indisponível"

    def append_metrics(title, metrics):
        result.append(f"\n{title}")
        if metrics is None:
            result.append("  Sem amostras ou marcos para este recorte.")
            return
        if "intervalos" not in metrics:
            result.extend(f"  {key}={label(value)}" for key, value in metrics.items())
            return
        result.append(f"  {metrics['intervalos']} intervalos, {metrics['duracao_s']:.3f} s, {metrics['fps']:.3f} FPS")
        if "janela_de_parede_s" in metrics:
            result.append(f"  Janela de parede {metrics['janela_de_parede_s']:.3f} s")
        result.append("  Milissegundos   " + "   ".join(
            f"{name}={label(metrics[key])}" for name, key in
            (("Média", "media_ms"), ("P50", "p50_ms"), ("P95", "p95_ms"), ("P99", "p99_ms"), ("Máx", "max_ms"))
        ))
        result.append(f"  FPS   1% low={label(metrics['low_1pct'])}   0,1% low={label(metrics['low_0_1pct'])}")
        if "travadas_por_minuto" in metrics:
            result.append("  Travadas/min   " + "   ".join(
                f">{threshold} ms={rate:.2f}" for threshold, rate in metrics["travadas_por_minuto"].items()
            ))
            result.append("  Fração do tempo   " + "   ".join(
                f"<{fps} FPS={ratio:.1%}" for fps, ratio in metrics["fracao_tempo_abaixo_fps"].items()
            ))
        if "lotes_max_acima" in metrics:
            result.append("  Lotes com máximo acima do limiar   " + "   ".join(
                f">{threshold} ms={count}/{metrics['lotes']}" for threshold, count in metrics["lotes_max_acima"].items()
            ))
        for name, busy in metrics["busy_ms"].items():
            result.append(f"  {name}   n={busy['n']}   P50={busy['p50_ms']:.2f} ms   P95={busy['p95_ms']:.2f} ms")

    append_metrics("Sessão inteira", report["geral"])
    append_metrics("Trecho marcado", report["marcado"])
    for i, mark in enumerate(report["marcos"], 1):
        result.append(f"  Janela {i}   tempo de parede {mark['duracao_de_parede_s']:.3f} s")
    for phase, metrics in report["fases"].items():
        phase_label = f"{phase} ({report['gameplay_origem']})" if phase == "gameplay" and report["gameplay_origem"] else phase
        append_metrics(f"Fase {phase_label}", metrics)
    for name, metrics in report["estratos_marcados"].items():
        append_metrics(f"Trecho estimado · {name}", metrics)
    for title, metrics in (("Sessão inteira", report["geral"]), ("Trecho marcado", report["marcado"])):
        windows = metrics.get("distribuicao_temporal", []) if metrics else []
        if windows:
            result.append(f"\nDistribuição temporal · {title}")
            result.extend(f"  +{w['inicio_rel_s']:.2f} s   {w['duracao_s']:.2f} s   {w['fps']:.2f} FPS" for w in windows)
    for key in ("pedido", "efetivo"):
        result.append(f"\n{key}\n" + json.dumps(report[key], indent=2, ensure_ascii=False))
    return "\n".join(result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pasta", type=Path)
    parser.add_argument("--saida-dir", type=Path, help="Grava os resultados em outro diretório, preservando a entrada.")
    args = parser.parse_args()
    if not args.pasta.is_dir():
        parser.error("pasta de partida inexistente")
    output = args.saida_dir or args.pasta
    output.mkdir(parents=True, exist_ok=True)
    report = analyze(args.pasta)
    (output / "resumo.txt").write_text(display(report) + "\n", encoding="utf-8")
    (output / "resumo.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
