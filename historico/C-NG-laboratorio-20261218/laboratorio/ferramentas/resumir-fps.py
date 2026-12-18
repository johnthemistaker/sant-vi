"""Resume o FPS do log do larp (linhas de 5 s do larp_gpu::host) depois de o mundo carregar.

Uso: resumir-fps.py <pasta-da-rodada> [...]
Mundo = linhas com 1000 draws/frame ou mais; descarta os 10 s iniciais do mundo.
Mostra também o tamanho de render e o FG pedido. FPS aqui é o do título (quadros feitos),
não o apresentado com FG.
"""
import re
import statistics
import sys
from pathlib import Path

ANSI = re.compile(r"\x1b\[[0-9;]*m")
LINE = re.compile(r"^(\S+)\s+INFO larp_gpu::host: ([0-9.]+) fps, ([0-9.]+) ms/frame .*?, (\d+) draws/frame")


def main(dirs):
    for d in dirs:
        d = Path(d)
        text = ANSI.sub("", (d / "play.log.err").read_text(encoding="utf-8", errors="replace"))
        render = re.findall(r"max_render=(\d+x\d+) max_upscale=(\d+x\d+)", text)
        fg = re.findall(r"frame generation[^\n]{0,120}", text, re.I)
        rows = []
        for line in text.splitlines():
            m = LINE.match(line)
            if m and int(m.group(4)) >= 1000:
                rows.append(float(m.group(2)))
        world = rows[2:] if len(rows) > 4 else rows
        if world:
            med = statistics.median(world)
            print(f"{d.name}: render={render[-1] if render else '?'} amostras={len(world)} "
                  f"mediana={med:.1f} fps min={min(world):.1f} max={max(world):.1f}")
        else:
            print(f"{d.name}: render={render[-1] if render else '?'} sem linhas de mundo")


if __name__ == "__main__":
    main(sys.argv[1:])
