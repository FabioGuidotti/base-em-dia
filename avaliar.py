"""Mede o resultado contra alertas DETER/INPE, que nao entram na deteccao. Uso: python avaliar.py PASTA AREA...

Definicoes fixadas antes de ver as areas de teste:
- alerta avaliavel: data entre 01/09/2025 e 20/07/2026 (entre as duas epocas) e 1 ha ou mais ainda como vegetacao no mapa;
- encontrado: 25% ou mais dessa area coberta por manchas;
- controle: alertas datados de 15/10/2026 em diante. A perda ocorreu depois das imagens, logo NAO deveria aparecer;
- fora de alerta: mancha 'propor' que nao toca alerta algum desde 01/07/2025. Nao e erro por si: vai para amostra visual.
"""
import json, sys
from pathlib import Path
import numpy as np
from rasterio.features import rasterize
import detectar as D

def avaliar(area, dados, R):
    r = D.detectar(area, dados, R)
    n, ha = r["meta"]["n"], r["ha"]
    vias = {m["id"]: m["via"] for m in r["manchas"]}
    cod = {"propor": 1, "conferir": 2, "queimada": 3}
    mv = np.zeros((n, n), "uint8")
    if r["manchas"]:
        mv = rasterize(((m["geom"], cod[m["via"]]) for m in r["manchas"]), (n, n), transform=r["t"], dtype="uint8")
    def testar(ini, fim):
        linhas = []
        for g, d in r["alertas"]:
            if not ini <= d <= fim or g.is_empty: continue
            px = rasterize([(g, 1)], (n, n), transform=r["t"], dtype="uint8").astype(bool) & r["mask"]
            area_ha = px.sum() * ha
            if area_ha < 1: continue
            linhas.append(dict(data=d, ha=float(area_ha), **{k: float((mv[px] == c).mean()) for k, c in cod.items()}))
        return linhas
    pos, ctl = testar("2025-09-01", "2026-07-20"), testar("2026-10-15", "2027-12-31")
    rec = [g for g, d in r["alertas"] if d >= "2025-07-01" and not g.is_empty]
    toca = {m["id"]: any(m["geom"].intersects(g) for g in rec) for m in r["manchas"]}
    quer = lambda L, *v: sum(sum(x[k] for k in v) >= .25 for x in L)
    s = dict(area=area, vegetacao_ha=float(r["mask"].sum() * ha), alertas=len(pos), alertas_ha=sum(x["ha"] for x in pos),
             encontrados_propor=quer(pos, "propor"), encontrados_qualquer=quer(pos, "propor", "conferir", "queimada"),
             controle=len(ctl), controle_propor=quer(ctl, "propor"), controle_qualquer=quer(ctl, "propor", "conferir", "queimada"),
             manchas={k: sum(v == k for v in vias.values()) for k in cod}, manchas_ha={k: round(sum(m["ha"] for m in r["manchas"] if m["via"] == k), 1) for k in cod},
             propor_fora=[m["id"] for m in r["manchas"] if m["via"] == "propor" and not toca[m["id"]]],
             propor_fora_ha=round(sum(m["ha"] for m in r["manchas"] if m["via"] == "propor" and not toca[m["id"]]), 1))
    return s, r, pos

if __name__ == "__main__":
    saida = []
    for a in sys.argv[2:]:
        s, *_ = avaliar(a, sys.argv[1], D.REGRAS); saida.append(s)
        print({k: (len(v) if k == "propor_fora" else v) for k, v in s.items()}, flush=True)
    if len(sys.argv) > 3: (Path(sys.argv[1]) / ("aval_" + "_".join(sys.argv[2:]) + ".json")).write_text(json.dumps(saida, indent=1))
