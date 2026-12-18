"""Cruza presents do título e eventos do play.log.err, em UTC e sem alterar a rodada.

Com dados individuais, cruza cada frame >50/100 ms com marcadores em ±200 ms
do seu present. Logs INFO antigos só permitem limites por janela de percentis.
"""
import argparse
import json
import math
import re
from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path


THRESHOLDS = (50, 100)
CONTEXT = timedelta(milliseconds=200)
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]")
LOG = re.compile(r"^(?P<utc>\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?(?:Z|[+-]\d\d:\d\d))\s+(?:TRACE|DEBUG|INFO|WARN|ERROR)\s+(?P<body>.*)$")
PERCENTILES = re.compile(
    r"times between presents over (\d+) frames: shortest ([\d.]+) ms, median ([\d.]+), "
    r"95th percentile ([\d.]+), 99th ([\d.]+), longest ([\d.]+)"
)
DRAWS = re.compile(r"larp_gpu::host: [\d.]+ fps, .*?(\d+) draws/frame")
PRESENT = re.compile(r"\b(?:larp_gpu|clancy_gpu)::frame: present: counted\b")
FRAME_SAMPLE = re.compile(r"\bframe sample:.*?\bduration_us=(\d+)\b", re.I)
OLD_PAGER = re.compile(
    r"(\d+) refusals of [\d.]+ MB in all for the title's budget and (\d+) of [\d.]+ MB"
    r" for room in the arena in the last ([\d.]+) s"
)
DXGI = re.compile(r"the card's own in use (\d+) MB of a budget of (\d+) MB")
BOOT = re.compile(r'\blarp::mods: winmm\.dll.*when="already loaded at startup"')
KEY_VALUE = re.compile(r"\b([a-z_]+)=(-?\d+(?:\.\d+)?)")
EXACT_EVENTS = {
    "pso_sem_blob": re.compile(
        r"pipeline blobs: made .*?\((?:no blob|its blob (?:damaged|refused:.*?))\)"
        r"|(?:pipeline|pso)(?:\s+[\w-]+)?\s+(?:created|made) without (?:a )?blob\b",
        re.I,
    ),
    "pso_inedito": re.compile(
        r"(?:\b(?:new|unseen|first[- ]use) (?:graphics |compute )?(?:pipeline|pso)\b"
        r"|\b(?:pipeline|pso)(?:\s+[\w-]+)?\s+(?:first seen|not in the catalog)\b)"
        r"(?!\s*(?:=|count|total))",
        re.I,
    ),
    "espera_pso": re.compile(r"pipeline: a draw or dispatch (?:waited for its pipeline in play|is still waiting for it)"),
    "recusa_pager": re.compile(r"\b(?:pager|streamed memory):.*?\b(?:refusing|refused|denied|reservation failed)\b", re.I),
    "espera_copy": re.compile(
        r"\b(?:copy wait:|(?:waited|waiting) (?:on|for|behind) (?:the )?copy (?:queue|fence)\b"
        r"|wait for (?:the )?copy (?:queue|fence) (?:began|ended|took|completed)\b)",
        re.I,
    ),
    "compilacao_shader": re.compile(
        r"\bshader cache: translated and cached\b"
        r"|\b(?:compiling|compiled|translating|translated) (?:a |the )?shader(?:\s+(?:0x)?[\da-f]{8,}|\s+(?:in|took)\s+\d)",
        re.I,
    ),
    "reset_video": re.compile(r"upscaler: the settings' choice taken at the title's frame reset"),
    "feature_video": re.compile(r"\bDLSS(?: frame generation)?: feature made\b"),
    "leitura_memoria_gpu_owned": re.compile(
        r"::regions: (?:title memory read inside a buffer the GPU owns|memory the GPU owns: an ask)"
    ),
    "autosave": re.compile(
        r"\bauto[- ]?save(?:\s+(?:started|began|begin|committed|completed|finished|start|end|write)\b|:\s*(?:start|begin|commit|writ|end|finish|complet))"
        r"|\b(?:starting|writing|committing|finished|completed) (?:an? |the )?auto[- ]?save\b",
        re.I,
    ),
}


@dataclass(frozen=True)
class Event:
    category: str
    at: datetime
    line: int
    body: str
    start: datetime | None = None
    segment: int = 0
    bucket_line: int | None = None


@dataclass
class Bucket:
    start: datetime | None
    at: datetime
    line: int
    size: int
    stats: tuple[float, ...]
    draws: int | None = None
    segment: int = 0


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def events_from_line(at, line, body):
    events = []
    if match := OLD_PAGER.search(body):
        budget, room, seconds = map(float, match.groups())
        start = at - timedelta(seconds=seconds)
        if budget:
            events.append(Event("recusa_orcamento_pager", at, line, body, start))
        if room:
            events.append(Event("recusa_arena_pager", at, line, body, start))
    elif "pager telemetry seconds=" in body:
        fields = {key: float(value) for key, value in KEY_VALUE.findall(body)}
        start = at - timedelta(seconds=fields["seconds"])
        for field, category in (
            ("refused_budget", "recusa_orcamento_pager"), ("refused_room", "recusa_arena_pager"),
        ):
            if fields.get(field, 0) > 0:
                events.append(Event(category, at, line, body, start))
        if fields.get("dxgi_min_headroom_mib", 0) < 0:
            events.append(Event("estouro_dxgi_na_janela", at, line, body, start))
    elif "behind a wait for the copy queue" in body:
        # CARD_TIMES resume uso da fila. Só tratar como atividade agregada
        # se houver duração positiva e nenhuma indicação de zero amostras.
        match = re.search(r"behind a wait for the copy queue ([\d.]+)(?: ms in ([\d.]+)| \(([\d.]+),)", body)
        if match and float(match[1]) > 0 and float(match[2] or match[3]) > 0:
            events.append(Event("espera_copy_agregada", at, line, body))
    elif "refusals of " not in body:
        for category, pattern in EXACT_EVENTS.items():
            if pattern.search(body):
                events.append(Event(category, at, line, body))
    if (match := DXGI.search(body)) and int(match[1]) > int(match[2]):
        events.append(Event("estouro_dxgi_amostrado", at, line, body))
    return events


def read_log(path):
    frames, trace, buckets, events = [], [], [], []
    segment = 0
    boot_at = None
    with path.open(encoding="utf-8-sig", errors="replace") as stream:
        for number, raw in enumerate(stream, 1):
            match = LOG.match(ANSI.sub("", raw.rstrip()))
            if not match:
                continue
            at = timestamp(match["utc"])
            body = match["body"]
            if BOOT.search(body):
                segment += 1
                boot_at = at
            previous = buckets[-1] if buckets and buckets[-1].segment == segment else None
            if match := PERCENTILES.search(body):
                start = previous.at if previous and previous.at < at else None
                stats = tuple(map(float, match.groups()[1:]))
                buckets.append(Bucket(start, at, number, int(match[1]), stats, segment=segment))
            elif (match := DRAWS.search(body)) and previous:
                if timedelta(0) <= at - previous.at < timedelta(seconds=1):
                    previous.draws = int(match[1])
            if match := FRAME_SAMPLE.search(body):
                frames.append((at, number, int(match[1]) / 1000, segment))
            elif PRESENT.search(body):
                trace.append((at, number, segment))
            for event in events_from_line(at, number, body):
                start = event.start
                if start is not None and boot_at is not None:
                    start = max(start, boot_at)
                sample = None
                if (
                    event.category == "estouro_dxgi_amostrado" and previous and number - previous.line <= 5
                    and timedelta(0) <= at - previous.at < timedelta(milliseconds=50)
                ):
                    sample = previous.line
                events.append(replace(event, start=start, segment=segment, bucket_line=sample))
    if frames:
        source = "frame sample com duração medida"
    elif trace:
        frames = [
            (at, line, (at - previous).total_seconds() * 1000, segment)
            for (previous, _, previous_segment), (at, line, segment) in zip(trace, trace[1:])
            if previous_segment == segment and at > previous
        ]
        source = "intervalo entre timestamps de present TRACE"
    else:
        source = "percentis INFO por janela"
    return sorted(frames), buckets, sorted(events, key=lambda event: event.at), source


def bounds(bucket, threshold):
    """Limites a partir de order statistics, com empate arredondado indeterminado."""
    n = bucket.size
    indices = [math.floor((n - 1) * q + 0.5) for q in (0, 0.5, 0.95, 0.99, 1)]
    definite_slow = max((n - i for i, ms in zip(indices, bucket.stats) if ms > threshold), default=0)
    definite_fast = max((i + 1 for i, ms in zip(indices, bucket.stats) if ms < threshold), default=0)
    return definite_slow, n - definite_fast


def analyze(path, limits):
    frames, buckets, events, source = read_log(path)
    point_events = [event for event in events if event.start is None and not event.category.endswith("_agregada")]
    point_times = [event.at for event in point_events]
    aggregate_events = [event for event in events if event.start is not None or event.category.endswith("_agregada")]
    samples = {event.bucket_line: event for event in point_events if event.bucket_line is not None}
    by_frame, by_bucket = [], []
    for at, line, ms, segment in frames:
        if ms <= THRESHOLDS[0] or (limits and not limits[0] <= at <= limits[1]):
            continue
        first = bisect_left(point_times, at - CONTEXT)
        last = bisect_right(point_times, at + CONTEXT)
        near = [event for event in point_events[first:last] if event.segment == segment]
        by_frame.append({
            "utc": at.isoformat(), "linha": line, "ms": round(ms, 4),
            "eventos": [
                {"categoria": event.category, "delta_ms": round((event.at - at).total_seconds() * 1000, 3),
                 "linha": event.line, "mensagem": event.body}
                for event in near
            ],
        })
    included_buckets = [
        bucket for bucket in buckets
        if not limits or (bucket.start and limits[0] <= bucket.start and bucket.at <= limits[1])
    ]
    for bucket in included_buckets:
        limits_ms = {str(limit): bounds(bucket, limit) for limit in THRESHOLDS}
        if not limits_ms[str(THRESHOLDS[0])][1]:
            continue
        # A 1ª janela não fornece horário de abertura. Com início desconhecido,
        # não usar eventos antes dela para atribuir coexistência.
        overlap = []
        if bucket.start:
            first = bisect_right(point_times, bucket.start)
            last = bisect_right(point_times, bucket.at)
            overlap = [
                *(event for event in point_events[first:last]
                  if event.segment == bucket.segment and event.bucket_line is None),
                *(event for event in aggregate_events
                  if event.segment == bucket.segment and event.at > bucket.start
                  and (event.start or event.at) <= bucket.at),
            ]
            if sample := samples.get(bucket.line):
                overlap.append(sample)
        by_bucket.append({
            "inicio_utc": bucket.start.isoformat() if bucket.start else None,
            "fim_utc": bucket.at.isoformat(), "linha": bucket.line, "quadros": bucket.size,
            "draws": bucket.draws, "max_ms": bucket.stats[-1], "limites": limits_ms,
            "eventos": [{"categoria": event.category, "linha": event.line} for event in overlap],
        })
    summary = {}
    for limit in THRESHOLDS:
        key = str(limit)
        observed_frames = [frame for frame in by_frame if frame["ms"] > limit]
        definite_buckets = [bucket for bucket in by_bucket if bucket["limites"][key][0] > 0]
        with_context = [bucket for bucket in definite_buckets if bucket["inicio_utc"] is not None]
        frames_per_category = Counter(
            category
            for frame in observed_frames
            for category in {event["categoria"] for event in frame["eventos"]}
        )
        buckets_per_category = Counter(
            category
            for bucket in with_context
            for category in {event["categoria"] for event in bucket["eventos"]}
        )
        summary[key] = {
            "quadros_individuais": len(observed_frames) if frames else None,
            "quadros_sem_evento_pontual": sum(not frame["eventos"] for frame in observed_frames) if frames else None,
            "quadros_por_categoria": dict(frames_per_category),
            "limite_inferior": sum(bucket["limites"][key][0] for bucket in by_bucket),
            "limite_superior": sum(bucket["limites"][key][1] for bucket in by_bucket),
            "janelas_com_engasgo_confirmado": len(definite_buckets),
            "janelas_com_inicio_conhecido": len(with_context),
            "janelas_sem_evento_registrado": sum(not bucket["eventos"] for bucket in with_context),
            "janelas_por_categoria": dict(buckets_per_category),
        }
    return {
        "rodada": path.parent.name, "log": str(path), "fonte": source, "presents_individuais": len(frames),
        "janelas_info": len(included_buckets), "quadros_em_janelas_info": sum(b.size for b in included_buckets),
        "eventos_no_log": dict(Counter(event.category for event in events)),
        "maior_ms": max((b.stats[-1] for b in included_buckets), default=None),
        "limiares_ms": summary, "quadros": by_frame, "janelas": by_bucket,
    }


def print_report(report, summary_only):
    print(f"{report['rodada']} — {report['fonte']}. "
          f"{report['janelas_info']} janelas INFO, {report['presents_individuais']} intervalos individuais.")
    for limit, row in report["limiares_ms"].items():
        if row["quadros_individuais"] is not None:
            print(f"  >{limit} ms: {row['quadros_individuais']} quadros observados; "
                  f"sem evento pontual: {row['quadros_sem_evento_pontual']}; {row['quadros_por_categoria']}")
        if report["janelas_info"]:
            print(f"  >{limit} ms: {row['limite_inferior']}–{row['limite_superior']} quadros pelos percentis; "
                  f"{row['janelas_com_engasgo_confirmado']} janelas confirmadas, "
                  f"{row['janelas_com_inicio_conhecido']} com início conhecido; {row['janelas_por_categoria']}")
    if summary_only:
        return
    for frame in report["quadros"]:
        print(f"  {frame['utc']} L{frame['linha']} {frame['ms']:.3f} ms")
        for event in frame["eventos"]:
            print(f"    {event['delta_ms']:+.3f} ms L{event['linha']} {event['categoria']}: {event['mensagem']}")
        if not frame["eventos"]:
            print("    Sem evento pontual registrado em ±200 ms.")
    if not report["presents_individuais"]:
        print("  INFO agregado: timestamp individual e contexto ±200 ms indisponíveis.")
        for bucket in report["janelas"]:
            categories = ", ".join(sorted({event["categoria"] for event in bucket["eventos"]})) or "sem marcador"
            print(f"  {bucket['inicio_utc'] or '?'} → {bucket['fim_utc']} L{bucket['linha']} "
                  f"máx. {bucket['max_ms']} ms; limites >50/>100: "
                  f"{bucket['limites']['50']}/{bucket['limites']['100']}; {categories}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rodadas", nargs="+", type=Path, help="pasta da rodada ou caminho ao play.log.err")
    parser.add_argument("--janela", metavar="INI,FIM", help="segundos relativos ao t0 do resultado.json")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resumo", action="store_true")
    mode.add_argument("--json", action="store_true", help="inclui detalhes e números por janela")
    options = parser.parse_args()
    offsets = None
    if options.janela:
        try:
            start, end = map(float, options.janela.split(","))
            if not (math.isfinite(start) and math.isfinite(end) and 0 <= start < end):
                raise ValueError()
            offsets = timedelta(seconds=start), timedelta(seconds=end)
        except (ValueError, OverflowError):
            parser.error("use --janela INI,FIM com 0 <= INI < FIM")
    results = []
    for item in options.rodadas:
        path = item / "play.log.err" if item.is_dir() else item
        try:
            limits = None
            if offsets is not None:
                metadata = json.loads((path.parent / "resultado.json").read_text(encoding="utf-8-sig"))
                t0 = timestamp(metadata["t0"])
                limits = t0 + offsets[0], t0 + offsets[1]
            results.append(analyze(path, limits))
        except (OSError, ValueError, KeyError) as exc:
            parser.exit(2, f"{path}: {exc}\n")
    if options.json:
        print(json.dumps(results, indent=2))
    else:
        for result in results:
            print_report(result, options.resumo)


if __name__ == "__main__":
    main()
