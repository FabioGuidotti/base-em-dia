"""Prepara os dados da pagina (site/dados.js) e a camada do mapa oficial. Uso: python exportar_site.py PASTA SITE AREA..."""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
import avaliar as A, detectar as D

def aneis(g, t, dec=1):
    inv = ~t
    return [[[round(v, dec) for v in inv * p[:2]] for p in an.coords] for q in getattr(g, "geoms", [g]) if q.geom_type == "Polygon" for an in (q.exterior, *q.interiors)]

dados, site = sys.argv[1], Path(sys.argv[2]); cfg = json.loads((D.AQUI / "areas.json").read_text(encoding="utf-8")); saida = []
for a in sys.argv[3:]:
    s, r, _ = A.avaliar(a, dados, D.REGRAS); D.exportar(r, Path(dados) / a / "mudancas.geojson")
    k = r["mask"]; rgba = np.zeros((*k.shape, 4), "uint8"); rgba[k] = (64, 190, 110, 110)
    Image.fromarray(rgba).quantize(4).save(site / "img" / f"{a}_mapa.png", optimize=True)
    rec = [(g, d) for g, d in r["alertas"] if d >= "2025-07-01" and not g.is_empty]
    ms = []
    for m in sorted(r["manchas"], key=lambda m: ({"propor": 0, "conferir": 1, "queimada": 2}[m["via"]], -m["ha"])):
        ds = sorted(d for g, d in rec if g.intersects(m["geom"]))
        ms.append({**{c: round(m[c], 3) for c in ("ndvi_antes", "ndvi_depois", "d_ndvi", "d_nbr", "d_solo")}, "id": m["id"], "ha": m["ha"], "via": m["via"], "inpe": ds, "an": aneis(m["geom"].simplify(5), r["t"])})
    md = r["meta"]
    saida.append(dict(id=a, uso=cfg["areas"][a]["uso"], centro=cfg["areas"][a]["centro"], n=md["n"], antes=md["antes"][0]["data"], depois=md["depois"][0]["data"],
                      camada=[x[0] for x in md["vegetacao"]], medida={c: s[c] for c in s if c != "propor_fora"}, manchas=ms,
                      alertas=[dict(d=d, an=aneis(g.simplify(8), r["t"])) for g, d in rec]))
    print(a, len(ms), flush=True)
(site / "dados.js").write_text("window.DADOS=" + json.dumps(saida, separators=(",", ":")), encoding="utf-8")
