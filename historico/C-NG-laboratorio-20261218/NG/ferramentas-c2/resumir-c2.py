"""Resumo C2. As séries são medidas e recortadas independentemente."""
import argparse
import bisect
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import runpy

HERE = Path(__file__).resolve().parent
BASE = HERE / "base/resumir-partida.py"
if not BASE.is_file():
    BASE = HERE.parent / "ferramentas/resumir-partida.py"
C1 = runpy.run_path(str(BASE))
Clock, Span = C1["Clock"], C1["Span"]
number, csv_rows = C1["number"], C1["csv_rows"]


def cadence(times):
    return [Span(a, b) for a, b in zip(times, times[1:]) if a < b]


def presentmon(folder, clock, pid):
    chains = defaultdict(list)
    for row in csv_rows(folder / "presentmon.csv"):
        qpc = row.get("CPUStartQPC", "")
        if row.get("ProcessID") == str(pid) and qpc.isdigit() and row.get("PresentRuntime") == "DXGI":
            chains[row["SwapChainAddress"]].append((int(qpc), row))
    if not chains:
        return [], [], None
    address = max(chains, key=lambda chain: (len(chains[chain]), chain))
    ordered = sorted(chains[address], key=lambda item: item[0])
    observed, etw, last_start = [], [], None
    modes = Counter()
    for qpc, row in ordered:
        start = clock.convert(qpc)
        frame_time = number(row.get("FrameTime"))
        if start is None:
            continue
        if frame_time and last_start is not None and start > last_start:
            busy = {key: number(row.get(key)) for key in C1["BUSY"]}
            etw.append(Span(last_start, start, busy=busy))
        last_start = start
        latency = number(row.get("DisplayLatency"))
        shown = number(row.get("DisplayedTime"))
        if latency is not None and shown:
            observed.append(start + latency / 1000)
        modes[row.get("PresentMode", "")] += 1
    return etw, cadence(sorted(set(observed))), dict(
        swapchain=address, swapchains=len(chains), linhas=len(ordered), eventos_exibidos=len(set(observed)),
        modos=dict(modes),
    )


def metrics(spans, continuous=False):
    basic = C1["summarize"](spans, continuous)
    if basic is not None and not spans[0].batch:
        basic["travadas_acima_200ms"] = sum(span.ms > 200 for span in spans)
        basic["congelamentos_acima_1s"] = sum(span.ms > 1000 for span in spans)
    return basic


def counter_summary(path, marker_pairs, from_pdh=False, logical_cpus=None):
    groups = defaultdict(list)
    rejected = Counter()
    for row in csv_rows(path):
        timestamp = C1["iso"](row["utc"])
        segment = any(a <= timestamp <= b for a, b in marker_pairs)
        if from_pdh:
            key = row["metric"]
            # Keep GPU engines/memory instances independent.
            if row["instance"] and key.startswith("gpu_"):
                key += ":" + row["instance"]
            value = number(row["value"])
            if row["status"] not in ("0", "1") or value is None:
                rejected[key] += 1
                continue
            if logical_cpus and key == "proc_cpu_pct" and value > 100 * logical_cpus:
                rejected[key + ":fora_da_capacidade"] += 1
                continue
            values = {key: value}
        else:
            values = {key: number(value) for key, value in row.items() if key not in {"qpc", "pid"}}
        for key, value in values.items():
            if value is not None:
                groups["geral", key].append(value)
                if segment:
                    groups["marcado", key].append(value)
    result = {"geral": {}, "marcado": {}, "pdh_indisponivel": dict(rejected)}
    for (section, key), values in groups.items():
        values.sort()
        result[section][key] = dict(n=len(values), p50=C1["percentile"](values, 50),
                                    p95=C1["percentile"](values, 95), max=values[-1])
    return result


def combined_runtime(folder):
    log = folder / "play.log"
    candidates = [folder / f"runtime.{stream}.log" for stream in ("stdout", "stderr")]
    if any(path.is_file() for path in candidates):
        lines = [raw for path in candidates for raw in C1["lines"](path)]
        log.write_text("".join(sorted(lines, key=lambda raw: C1["ANSI"].sub("", raw)[:27])), encoding="utf-8")
    return log


def startup_events(log, config, marker_pairs):
    pso = []
    startup = {"processo": config.get("processo_inicio_utc"), "input_liberado": None, "start_pressionado": None,
               "preparo_render": None, "fases_render_criadas": None, "mundo_interativo": None,
               "primeiro_trecho": C1["utc"](marker_pairs[0][0]) if marker_pairs else None}
    event_patterns = {
        "input_liberado": "the title gets its input",
        "start_pressionado": "NG_PHASE start_pressed",
        "preparo_render": "creations in earlier runs are queued",
        "fases_render_criadas": "the title's render phases are built",
        "mundo_interativo": "NG_PHASE world_interactive",
    }
    for raw in C1["lines"](log):
        line = C1["ANSI"].sub("", raw)
        stamp = C1["TIME"].match(line)
        if not stamp:
            continue
        for phase, token in event_patterns.items():
            if startup[phase] is None and token in line:
                startup[phase] = stamp[0]
        if "PSO startup counters" in line or "PSO usage replay" in line or "NG_PSO" in line:
            fields = {k: int(v) for k, v in re.findall(r"\b(\w+)=(\d+)\b", line)}
            pso.append(dict(utc=stamp[0], contadores=fields, linha=line.strip()))
    return startup, pso


def series(spans, pairs, phases, draws, anchored):
    if not spans:
        return None
    marked = C1["inside"](spans, pairs)
    strata = defaultdict(list)
    if anchored:
        timestamps = [item[0] for item in draws]
        # The next periodic lot describes the preceding window, as in C1.
        _, shutdown, loading, loaded, _ = phases
        for span in marked:
            if shutdown is not None and span.end >= shutdown:
                continue
            if loading is not None and loaded is not None and loading < span.end <= loaded:
                continue
            index = bisect.bisect_left(timestamps, span.end)
            if index == len(draws):
                continue
            value = draws[index][1]
            if value >= 2000:
                strata["gameplay (draws >= 2000)"].append(span)
            if value >= 8000:
                strata["cidade densa (draws >= 8000)"].append(span)
            for lo, hi in ((4000, 6000), (6000, 8000), (8000, 10000), (10000, 14000)):
                if lo <= value < hi:
                    strata[f"draws [{lo},{hi})"].append(span)
    return dict(
        geral=metrics(spans, continuous=True),
        marcado=metrics(marked, continuous=len(pairs) == 1),
        estratos_marcados_estimados={name: metrics(samples) for name, samples in strata.items()},
        contrafactual_marcado={str(limit): metrics([span for span in marked if span.ms <= limit])
                              for limit in (100, 200)} if marked and not marked[0].batch else {},
    )


def analyze(folder):
    config = json.loads((folder / "config.json").read_text(encoding="utf-8-sig"))
    markers = list(csv_rows(folder / "marcos.csv"))
    frame_file = folder / "frames.txt"
    clock = Clock(config, markers, next(C1["lines"](frame_file), ""))
    pairs, opened = C1["marks"](markers, clock)
    accepted, _ = C1["parse_frames"](frame_file, clock)
    etw, displayed, pm = presentmon(folder, clock, config.get("pid"))
    log = combined_runtime(folder)
    effective, draws, batches, submitted, warnings, phases, _ = C1["read_log"](log)
    startup, pso = startup_events(log, config, pairs)
    failure = list(config.get("falhas", [])) + warnings
    expected = config.get("pedido")
    if expected and not effective:
        failure.append("Sem registro efetivo de configuração do runtime.")
    if expected:
        for state in effective:
            wrong = [f"{k}={state.get(k)} (pedido {v})" for k, v in expected.items() if state.get(k) != v]
            if wrong:
                failure.append("Configuração divergente: " + ", ".join(wrong))
    if opened:
        failure.append("Há marcador F7 sem F8 correspondente.")
    if not pairs or not all(C1["inside"](source, pairs) for source in (accepted, etw, displayed)):
        failure.append("Trecho marcado sem cobertura de intervalos DXGI, ETW e/ou exibição.")
    nvml = counter_summary(folder / "nvml.csv", pairs)
    pdh = counter_summary(folder / "contadores-v2.csv", pairs, from_pdh=True, logical_cpus=config.get("cpu_logicos"))
    status_file = folder / "nvml.status.json"
    nvml["coletor"] = json.loads(status_file.read_text(encoding="utf-8")) if status_file.is_file() else None
    if not nvml["marcado"].get("gpu_pct") or not pdh["marcado"].get("proc_working_set_bytes"):
        failure.append("Trecho marcado sem telemetria utilizável NVML ou PDH.")
    layers = {
        "titulo_submissoes_observadas": submitted,
        "dxgi_aceitos": accepted,
        "etw_cadencia_aplicacao": etw,
        "exibicao_observada_etw": displayed,
        "gerados": [],  # Use the separate FG experiment for positive counts.
        "lotes_playlog": batches,
    }
    return dict(
        identidade=config, efetivo=effective, startup=startup, eventos_pso=pso, presentmon=pm, nvml=nvml, pdh=pdh,
        marcos=[dict(inicio=C1["utc"](a), fim=C1["utc"](b), duracao_s=b-a) for a, b in pairs],
        marcadores_ignorados=dict(Counter(row["detalhe"] for row in markers if row["evento"] == "ignorado")),
        falhas=failure, comparacao_valida=bool(expected and not failure),
        frame_generation_off_confirmado=bool(effective and all(state.get("fg") == 0 for state in effective)),
        series={name: series(spans, pairs, phases, draws, clock.wall is not None) for name, spans in layers.items()},
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("partida", type=Path)
    folder = parser.parse_args().partida
    report = analyze(folder)
    (folder / "resumo-c2.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    text = ["COMPARAÇÃO VÁLIDA" if report["comparacao_valida"] else "COMPARAÇÃO INVÁLIDA", *report["falhas"]]
    for name, entry in report["series"].items():
        sample = entry and entry["marcado"]
        if sample:
            text.append(f"{name}: {sample['fps']:.3f} FPS, {sample['media_ms']:.3f} ms, "
                        f"P99 {sample['p99_ms']}, {sample['intervalos']} intervalos")
            for stratum, values in entry["estratos_marcados_estimados"].items():
                text.append(f"  {stratum}: {values['fps']:.3f} FPS, {values['intervalos']} intervalos")
        else:
            text.append(f"{name}: sem intervalos no trecho marcado.")
    (folder / "resumo-c2.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    print("\n".join(text))
    return 0 if report["comparacao_valida"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
