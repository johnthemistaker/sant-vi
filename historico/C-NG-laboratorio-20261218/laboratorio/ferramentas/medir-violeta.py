"""Conta pixels azul-violeta saturados (a assinatura do contorno da borda da água) em prints.

Uso: medir-violeta.py <saida.json> <print.png> [<print.png> ...] [--roi x0,y0,x1,y1] [--mascara <pasta>]

Critério (sRGB 8 bits): B >= 110, B - G >= 45 e B - R >= 25. O céu e a água desta cena
ficam com B - G baixo (azul acinzentado), e as folhas e a areia têm B baixo. O contorno do
defeito é azul/violeta saturado. O critério é heurístico: serve para comparar a mesma cena e
o mesmo enquadramento entre braços, não como medida absoluta.
Para cada arquivo grava a contagem na ROI e, com --mascara, um PNG com os pixels marcados.
"""
import json
import sys
from pathlib import Path

from PIL import Image


def main(argv):
    roi = None
    mask_dir = None
    files = []
    out = Path(argv[0])
    rest = argv[1:]
    i = 0
    while i < len(rest):
        if rest[i] == "--roi":
            roi = tuple(int(v) for v in rest[i + 1].split(","))
            i += 2
        elif rest[i] == "--mascara":
            mask_dir = Path(rest[i + 1])
            mask_dir.mkdir(parents=True, exist_ok=True)
            i += 2
        else:
            files.append(Path(rest[i]))
            i += 1
    result = []
    for f in files:
        im = Image.open(f).convert("RGB")
        box = roi or (0, 0, im.width, im.height)
        crop = im.crop(box)
        px = crop.load()
        n = 0
        mask = Image.new("RGB", crop.size, (0, 0, 0)) if mask_dir else None
        mp = mask.load() if mask else None
        for y in range(crop.height):
            for x in range(crop.width):
                r, g, b = px[x, y]
                if b >= 110 and b - g >= 45 and b - r >= 25:
                    n += 1
                    if mp is not None:
                        mp[x, y] = (255, 0, 255)
                elif mp is not None:
                    v = (r + g + b) // 6
                    mp[x, y] = (v, v, v)
        if mask is not None:
            mask.save(mask_dir / f"{f.stem}-mascara.png")
        result.append({"arquivo": str(f), "roi": list(box), "pixels_roi": crop.width * crop.height, "violeta": n})
        print(f"{f.name}: {n} px violeta em {crop.width}x{crop.height}")
    out.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
