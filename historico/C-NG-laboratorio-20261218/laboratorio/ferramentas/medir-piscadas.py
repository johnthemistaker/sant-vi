"""Detecta piscadas curtas (sombra que some e volta) numa série de prints da janela com a câmera parada.

Uso: medir-piscadas.py <pasta-da-rodada> [...]
Lê <rodada>/serie/NNNNN-<t>.jpg (rodar-agua.ps1 -Serie). Divide o quadro numa grade de 32×18 blocos e, por bloco,
compara cada print com a mediana dos vizinhos no tempo (±4 prints, sem ele). Conta como piscada o bloco cuja
luminância foge da mediana em mais de LIMIAR níveis e volta (no máximo 3 prints fora). Ignora o painel de
desempenho (canto superior esquerdo). Gera piscadas.json e piscadas.png (mapa de calor sobre o 1º print).
Limitações: carros e pessoas passando também mudam a luminância; o mapa e a periodicidade separam isso de piscadas.
"""
import json
import re
import statistics
import sys
from pathlib import Path

from PIL import Image, ImageDraw

GX, GY = 32, 18
LIMIAR = 12.0
MASK = (0.0, 0.0, 0.0, 0.0)  # sem máscara (o painel F9 não aparece nas séries); x0, y0, x1, y1 em fração


def lum_grid(path):
    im = Image.open(path).convert("L").resize((GX * 8, GY * 8))
    px = im.load()
    g = []
    for ty in range(GY):
        row = []
        for tx in range(GX):
            s = 0
            for y in range(ty * 8, ty * 8 + 8):
                for x in range(tx * 8, tx * 8 + 8):
                    s += px[x, y]
            row.append(s / 64.0)
        g.append(row)
    return g


def main(dirs):
    for d in map(Path, dirs):
        files = sorted((d / "serie").glob("*.jpg"))
        if len(files) < 20:
            print(f"{d.name}: série curta ({len(files)})")
            continue
        # O PowerShell em pt-BR grava o tempo com vírgula decimal (00012-170,523.jpg).
        ts = [float(re.match(r"\d+-([0-9.,]+)\.jpg", f.name).group(1).replace(",", ".")) for f in files]
        grids = [lum_grid(f) for f in files]
        n = len(grids)
        heat = [[0] * GX for _ in range(GY)]
        eventos = []
        for ty in range(GY):
            for tx in range(GX):
                if MASK[0] * GX <= tx < MASK[2] * GX and MASK[1] * GY <= ty < MASK[3] * GY:
                    continue
                serie = [g[ty][tx] for g in grids]
                t = 4
                while t < n - 4:
                    viz = serie[t - 4:t] + serie[t + 1:t + 5]
                    med = statistics.median(viz)
                    if abs(serie[t] - med) > LIMIAR:
                        # duração: quantos prints seguidos fora
                        k = t
                        while k < n - 4 and abs(serie[k] - med) > LIMIAR and k - t < 4:
                            k += 1
                        if k - t <= 3 and k < n - 4 and abs(serie[k] - med) <= LIMIAR:
                            heat[ty][tx] += 1
                            eventos.append({"t": round(ts[t], 3), "bloco": [tx, ty], "delta": round(serie[t] - med, 1), "prints": k - t})
                        t = k + 1
                    else:
                        t += 1
        # Agrupa eventos no tempo (blocos que piscam juntos = uma piscada).
        eventos.sort(key=lambda e: e["t"])
        grupos = []
        for e in eventos:
            if grupos and e["t"] - grupos[-1]["t_fim"] <= 0.35:
                grupos[-1]["blocos"] += 1
                grupos[-1]["t_fim"] = e["t"]
            else:
                grupos.append({"t": e["t"], "t_fim": e["t"], "blocos": 1})
        grandes = [g for g in grupos if g["blocos"] >= 3]
        intervalos = [round(b["t"] - a["t"], 2) for a, b in zip(grandes, grandes[1:])]
        dur = ts[-1] - ts[0]
        out = {
            "rodada": d.name, "prints": n, "duracao_s": round(dur, 1), "prints_por_s": round(n / dur, 2),
            "eventos_bloco": len(eventos), "piscadas_3+_blocos": len(grandes),
            "piscadas_por_min": round(len(grandes) * 60 / dur, 1) if dur else None,
            "intervalo_mediano_s": statistics.median(intervalos) if intervalos else None,
            "piscadas": grandes[:40],
            "blocos_mais_quentes": sorted(([heat[y][x], x, y] for y in range(GY) for x in range(GX)), reverse=True)[:10],
        }
        (d / "piscadas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
        base = Image.open(files[0]).convert("RGB")
        w, h = base.size
        dr = ImageDraw.Draw(base, "RGBA")
        mx = max(max(r) for r in heat) or 1
        for y in range(GY):
            for x in range(GX):
                if heat[y][x]:
                    a = int(40 + 200 * heat[y][x] / mx)
                    dr.rectangle([x * w / GX, y * h / GY, (x + 1) * w / GX - 1, (y + 1) * h / GY - 1], fill=(255, 0, 0, a))
        base.save(d / "piscadas.png")
        print(json.dumps({k: v for k, v in out.items() if k not in ("piscadas",)}, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
