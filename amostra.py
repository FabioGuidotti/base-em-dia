"""Folhas com antes/depois de manchas sorteadas fora de qualquer alerta, para interpretacao visual.
Falsa cor: infravermelho medio, infravermelho, vermelho. Verde = vegetacao; rosa/claro = solo; escuro = queimada.
Uso: python amostra.py PASTA VIA QUANTAS AREA..."""
import json, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
import detectar as D

def cor(e, l, c, w):
    x = np.stack([e["swir"], e["nir"], e["red"]], -1)[l, c]
    return Image.fromarray((np.clip(np.nan_to_num(x) / np.array([.42, .40, .22]), 0, 1) ** .8 * 255).astype("uint8")).resize((w, w), 0)

def recorte(r, m, w=190, margem=25):
    t = ~r["t"]; x0, y0, x1, y1 = m["geom"].bounds
    a, b = t * (x0, y1); c, d = t * (x1, y0); n = r["meta"]["n"]
    lado = int(min(max(c - a, d - b) + 2 * margem, n)); ce = lambda p, q: int(min(max((p + q) / 2 - lado / 2, 0), n - lado))
    i, j = ce(b, d), ce(a, c)
    im = Image.new("RGB", (2 * w + 4, w + 16), "white"); dr = ImageDraw.Draw(im)
    for k, e in enumerate(("antes", "depois")):
        q = cor(r[e], slice(i, i + lado), slice(j, j + lado), w); dq = ImageDraw.Draw(q); f = w / lado
        for g in getattr(m["geom"], "geoms", [m["geom"]]):
            dq.line([((p[0] - j) * f, (p[1] - i) * f) for p in (t * xy for xy in g.exterior.coords)], fill=(255, 255, 0))
        im.paste(q, (k * (w + 4), 16))
    dr.text((2, 2), f"{m['id']}  {m['ha']:.1f} ha", fill="black")
    return im

if __name__ == "__main__":
    dados, via, q = sys.argv[1], sys.argv[2], int(sys.argv[3]); fora = []
    for a in sys.argv[4:]:
        r = D.detectar(a, dados, D.REGRAS)
        rec = [g for g, d in r["alertas"] if d >= "2025-07-01" and not g.is_empty]
        ms = [m for m in r["manchas"] if m["via"] == via and not any(m["geom"].intersects(g) for g in rec)]
        fora += [(m["id"], recorte(r, m)) for m in random.Random(a + via).sample(ms, min(q, len(ms)))]
        print(a, len(ms), flush=True); del r
    L = Image.new("RGB", (4 * 392, 212 * -(-len(fora) // 4)), "white")
    for k, (_, im) in enumerate(fora): L.paste(im, (k % 4 * 392, k // 4 * 212))
    L.save(Path(dados) / f"amostra_{via}.png"); print([i for i, _ in fora])
