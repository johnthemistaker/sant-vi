"""Streaming de texturas e memória da placa numa rodada do larp (linhas do larp_gpu::pager e do larp_gpu::host).

Uso: medir-streaming.py <pasta-da-rodada> [...]
Por rodada: orçamento do pool de streaming e quanto está em uso; recusas por falta de orçamento nos últimos
60 s (máx e última janela); recusas por falta de espaço na arena; VRAM própria em uso contra o orçamento do
sistema (máx e folga mínima); memória compartilhada; FPS do título (linhas de apresentação, mundo carregado).
Grava streaming.json na pasta.
"""
import json
import re
import statistics
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
LOWER = re.compile(r"pool budget lowered from (\d+) MB to (\d+) MB")
PAGER = re.compile(r"streamed memory: (\d+) refusals of ([0-9.]+) MB in all for the title's budget and (\d+) of ([0-9.]+) MB "
                   r"for room in the arena in the last 60 s \(in use ([0-9.]+) MB of a ([0-9.]+) MB budget")
VRAM = re.compile(r"the card's own in use (\d+) MB of a budget of (\d+) MB, the PC's shared with the card in use (\d+) MB")
PRES = re.compile(r"times between presents over (\d+) frames: .*?median ([0-9.]+), 95th percentile ([0-9.]+), 99th ([0-9.]+), longest ([0-9.]+)")
DRAWS = re.compile(r"(\d+) draws/frame")


def main(dirs):
    for d in map(Path, dirs):
        text = ANSI.sub("", (d / "play.log.err").read_text(encoding="utf-8", errors="replace"))
        res = json.loads((d / "resultado.json").read_text(encoding="utf-8-sig"))
        pager = [tuple(map(float, m.groups())) for m in PAGER.finditer(text)]
        vram = [tuple(map(int, m.groups())) for m in VRAM.finditer(text)]
        low = LOWER.search(text)
        # FPS só com o mundo carregado: linhas de apresentação seguidas de uma linha com >= 3000 draws.
        lines = text.splitlines()
        fps, p99, longest = [], [], []
        mundo_vistas = 0
        for i, line in enumerate(lines):
            m = PRES.search(line)
            if not m:
                continue
            nxt = " ".join(lines[i + 1:i + 3])
            dm = DRAWS.search(nxt)
            if dm and int(dm.group(1)) >= 3000:
                # Pula as 4 primeiras linhas de mundo (~20 s): a entrada no mundo tem uma travada de carga
                # (~1,4 s) que não é stutter de jogo.
                mundo_vistas += 1
                if mundo_vistas <= 4:
                    continue
                fps.append(1000.0 / float(m.group(2)))
                p99.append(float(m.group(4)))
                longest.append(float(m.group(5)))
        out = {
            "rodada": d.name,
            "stream_budget_pedido": res.get("stream_budget", 0),
            "pool_nativo_mb": int(low.group(1)) if low else None,
            "pool_auto_mb": int(low.group(2)) if low else None,
            "janelas_60s": len(pager),
            "recusas_orcamento_max_60s": int(max((p[0] for p in pager), default=0)),
            "recusas_orcamento_ultima_60s": int(pager[-1][0]) if pager else None,
            "recusas_arena_max_60s": int(max((p[2] for p in pager), default=0)),
            "pool_em_uso_mb_ultima": pager[-1][4] if pager else None,
            "pool_orcamento_mb": pager[-1][5] if pager else None,
            "vram_propria_max_mb": max((v[0] for v in vram), default=None),
            "vram_orcamento_mb": vram[-1][1] if vram else None,
            "vram_folga_min_mb": min((v[1] - v[0] for v in vram), default=None),
            "compartilhada_max_mb": max((v[2] for v in vram), default=None),
            "fps_mundo_mediana": round(statistics.median(fps), 1) if fps else None,
            "p99_ms_pior": max(p99) if p99 else None,
            "maior_quadro_ms": max(longest) if longest else None,
            "saida": res.get("codigo"), "fechamento": res.get("fechamento"),
        }
        (d / "streaming.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
