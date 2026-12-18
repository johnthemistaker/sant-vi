"""FPS do título na janela em que o João andou (modo andar do rodar-agua.ps1).

Uso: medir-andar.py [--janela INI,FIM] <pasta-da-rodada> [...]
--janela: segundos desde t0, no lugar da janela de andar (ex.: 235,335 para medir depois da ligação do Pete).
Janela = de andar_inicio_s + 3 s até andar_fim_s (segundos desde t0, gravados no resultado.json).
Fonte: linhas "times between presents over N frames" do larp_gpu::host (cobrem o intervalo inteiro entre
duas linhas, ~5 s). FPS = soma dos quadros / soma dos intervalos entre as linhas dentro da janela.
Também: mediana, p95 e p99 do tempo entre apresentações (pior linha), maior quadro, ms preparando,
draws por quadro e VRAM própria em uso. Grava andar.json na pasta.
"""
import json
import re
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
TS = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(\.\d+)?(Z|[+-]\d\d:\d\d)")
PRES = re.compile(r"times between presents over (\d+) frames: shortest ([0-9.]+) ms, median ([0-9.]+), "
                  r"95th percentile ([0-9.]+), 99th ([0-9.]+), longest ([0-9.]+)")
HEAD = re.compile(r" ([0-9.]+) fps, ([0-9.]+) ms/frame \(([0-9.]+) ms preparing.*?(\d+) draws/frame")
VRAM = re.compile(r"the card's own in use (\d+) MB of a budget of (\d+) MB")


def stamp(text):
    m = TS.match(text)
    if not m:
        return None
    frac = (m.group(2) or ".0")[:7]
    zone = "+00:00" if m.group(3) == "Z" else m.group(3)
    return datetime.fromisoformat(m.group(1) + frac + zone)


def main(args):
    janela = None
    if args and args[0] == "--janela":
        janela = tuple(float(x) for x in args[1].split(","))
        args = args[2:]
    for d in map(Path, args):
        r = json.loads((d / "resultado.json").read_text(encoding="utf-8-sig"))
        if janela:
            r["andar_inicio_s"], r["andar_fim_s"] = janela[0] - 3, janela[1]
        if "andar_inicio_s" not in r or "andar_fim_s" not in r:
            print(f"{d.name}: sem janela de andar ({r.get('andar_falha', 'modo andar desligado')})")
            continue
        t0 = stamp(r["t0"])
        ini = t0 + timedelta(seconds=r["andar_inicio_s"] + 3)
        fim = t0 + timedelta(seconds=r["andar_fim_s"])
        lines = ANSI.sub("", (d / "play.log.err").read_text(encoding="utf-8", errors="replace")).splitlines()
        pres, head, vram = [], [], []
        prev = None
        for line in lines:
            ts = stamp(line)
            if ts is None:
                continue
            m = PRES.search(line)
            if m:
                if prev is not None and ini <= prev and ts <= fim:
                    pres.append((ts, (ts - prev).total_seconds(), int(m.group(1)), *map(float, m.groups()[1:])))
                prev = ts
                continue
            if ini <= ts <= fim:
                if (h := HEAD.search(line)):
                    head.append(tuple(map(float, h.groups())))
                if (v := VRAM.search(line)):
                    vram.append(int(v.group(1)))
        if not pres:
            print(f"{d.name}: nenhuma linha de apresentação na janela")
            continue
        frames = sum(p[2] for p in pres)
        secs = sum(p[1] for p in pres)
        out = {
            "rodada": d.name, "janela_s": round((fim - ini).total_seconds(), 1), "linhas": len(pres),
            "fps": round(frames / secs, 2), "quadros": frames, "segundos_cobertos": round(secs, 2),
            "ms_mediana_das_linhas": round(statistics.median(p[4] for p in pres), 1),
            "ms_p95_pior": max(p[5] for p in pres), "ms_p99_pior": max(p[6] for p in pres),
            "ms_maior": max(p[7] for p in pres),
            "fps_por_linha": [round(p[2] / p[1], 1) for p in pres],
            "ms_preparando_mediana": round(statistics.median(h[2] for h in head), 2) if head else None,
            "draws_mediana": int(statistics.median(h[3] for h in head)) if head else None,
            "vram_mb_max": max(vram) if vram else None,
        }
        (d / "andar.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
