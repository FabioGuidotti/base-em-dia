"""Gera nova versao do mapa com as mudancas ACEITAS por uma pessoa. O arquivo original fica intacto.

Entrada: vegetacao.json (mapa oficial), mudancas.geojson e decisoes.json (baixado da pagina de revisao).
Saida: vegetacao_nova.geojson, retirado.geojson (o que saiu) e registro.json (quem, quando, soma de conferencia).
Desfazer = voltar ao arquivo anterior, cuja soma SHA-256 esta no registro.
Uso: python aplicar.py VEGETACAO MUDANCAS DECISOES PASTA_SAIDA
"""
import hashlib, json, sys
from datetime import datetime
from pathlib import Path
from pyproj import Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform as mudar, unary_union
from shapely.strtree import STRtree

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def aplicar(veg, mudancas, decisoes, epsg):
    """Devolve (mapa novo, retirado, ids aceitos). Geometrias em graus; area calculada em metros."""
    para, volta = (Transformer.from_crs(a, b, always_xy=True).transform for a, b in ((4674, epsg), (epsg, 4674)))
    ids = {m["properties"]["id"] for m in mudancas}
    estranhos = [d["id"] for d in decisoes if d["id"] not in ids]
    if estranhos: raise ValueError(f"Decisao sobre mancha inexistente: {estranhos}")
    repetidos = len({d["id"] for d in decisoes}) != len(decisoes)
    if repetidos: raise ValueError("Ha mais de uma decisao para a mesma mancha")
    sem = [d["id"] for d in decisoes if d["decisao"] == "aceita" and not d.get("responsavel")]
    if sem: raise ValueError(f"Aceite sem responsavel: {sem}")
    aceitas = {d["id"] for d in decisoes if d["decisao"] == "aceita"}
    gs = [mudar(para, shape(m["geometry"])).buffer(0) for m in mudancas if m["properties"]["id"] in aceitas]
    corte = unary_union(gs) if gs else None
    novo, fora, antes, depois, tirado = [], [], 0.0, 0.0, 0.0
    for f in veg:
        if not f.get("geometry"): continue
        g = mudar(para, shape(f["geometry"])); g = g if g.is_valid else g.buffer(0); antes += g.area
        if corte is None or not g.intersects(corte):
            novo.append(f); depois += g.area; continue
        r, t = g.difference(corte), g.intersection(corte); depois += r.area; tirado += t.area
        if not r.is_empty: novo.append({**f, "geometry": mapping(mudar(volta, r))})
        if t.area > 0: fora.append({"type": "Feature", "properties": {**f["properties"], "motivo": "perda aceita em revisao"}, "geometry": mapping(mudar(volta, t))})
    if abs(antes - depois - tirado) > 1: raise AssertionError("As areas nao fecham")
    return novo, fora, sorted(aceitas), {"antes_ha": antes / 1e4, "depois_ha": depois / 1e4, "retirado_ha": tirado / 1e4}

if __name__ == "__main__":
    fv, fm, fd, sai = sys.argv[1:5]; sai = Path(sai); sai.mkdir(parents=True, exist_ok=True)
    V, M, Q = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (fv, fm, fd))
    epsg = json.loads((Path(fm).parent / "meta.json").read_text())["epsg"]
    novo, fora, ids, area = aplicar(V["features"], M["features"], Q["decisoes"], epsg)
    crs = {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4674"}}
    for nome, fs in (("vegetacao_nova", novo), ("retirado", fora)):
        (sai / f"{nome}.geojson").write_text(json.dumps({"type": "FeatureCollection", "crs": crs, "features": fs}), encoding="utf-8")
    reg = dict(gerado_em=datetime.now().astimezone().isoformat(timespec="seconds"), aceitas=ids, **area, sha256_original=sha(fv),
               sha256_novo=sha(sai / "vegetacao_nova.geojson"), sha256_decisoes=sha(fd))
    (sai / "registro.json").write_text(json.dumps(reg, indent=1)); print(json.dumps({k: v for k, v in reg.items() if k != "aceitas"}, indent=1), len(ids), "aceitas")
