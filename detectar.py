"""Confere o mapa oficial de vegetacao com imagens de duas epocas e propoe mudancas.

Cada mancha recebe uma via:
  propor     perda de vegetacao confirmada na imagem; entra na lista de atualizacao para aceite
  conferir   houve mudanca, mas a imagem nao basta; uma pessoa decide
  queimada   mudanca com assinatura de fogo; nao atualiza o mapa, aguarda rebrota
O mapa original nunca e alterado. Uso: python detectar.py AREA PASTA_DADOS
"""
import json, sys, warnings
from pathlib import Path
import numpy as np
from rasterio.features import rasterize, shapes
from rasterio.transform import Affine
from scipy import ndimage as nd
from pyproj import Transformer
from shapely.geometry import shape, mapping
from shapely.ops import transform as mudar
from shapely.ops import unary_union

AQUI = Path(__file__).parent

def indices(c):
    r, n, s1, s2 = c
    with np.errstate(all="ignore"):
        return {"ndvi": (n - r) / (n + r), "nbr": (n - s2) / (n + s2), "solo": (s1 + r - n) / (s1 + r + n), "nir": n, "red": r, "swir": s1}

CAMPOS = ["ndvi", "nbr", "solo", "nir", "red", "swir"]

def compor(pasta, nome):
    """Mediana das datas e maior NDVI entre elas (exige que a perda persista). Guarda resumo compacto em disco."""
    res = pasta / f"{nome}_resumo.npz"
    if not res.exists():
        p = np.load(pasta / f"{nome}.npy", mmap_mode="r")
        partes = {c: [] for c in CAMPOS + ["ndvi_max"]}
        for l in range(0, p.shape[2], 200):   # faixas, para caber em pouca memoria
            ind = [indices(np.asarray(p[i, :, l:l + 200])) for i in range(len(p))]
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                for c in CAMPOS:
                    partes[c].append(np.nanmedian(np.stack([i[c] for i in ind]), 0).astype("float32"))
                partes["ndvi_max"].append(np.nanmax(np.stack([i["ndvi"] for i in ind]), 0).astype("float32"))
        np.savez(res, **{c: np.concatenate(v) for c, v in partes.items()})
    with np.load(res) as z:
        return {c: z[c] for c in z.files}

def carregar(area, dados):
    pasta = Path(dados) / area
    meta = json.loads((pasta / "meta.json").read_text())
    t, n = Affine(*meta["transform"]), meta["n"]
    para = Transformer.from_crs(4674, meta["epsg"], always_xy=True).transform
    guardado = pasta / "mascara.npy"
    if not guardado.exists():
        veg = (mudar(para, shape(f["geometry"])) for f in json.loads((pasta / "vegetacao.json").read_text())["features"] if f["geometry"])
        np.save(guardado, rasterize(((g, 1) for g in veg if not g.is_empty), (n, n), transform=t, dtype="uint8").astype(bool))
    mask = np.load(guardado)
    al = []
    for f in json.loads((pasta / "deter.json").read_text())["features"]:
        if f["geometry"]:
            al.append((mudar(para, shape(f["geometry"])).buffer(0), f["properties"]["view_date"]))
    return pasta, meta, t, mask, al

def mudanca(a, d, mask, R):
    """Pixel com perda: era vegetacao no mapa e na imagem de antes, e perdeu verde e umidade."""
    dn, db = a["ndvi"] - d["ndvi"], a["nbr"] - d["nbr"]
    return mask & (a["ndvi"] >= R["ndvi_antes_min"]) & (dn >= R["queda_ndvi"]) & (db >= R["queda_nbr"]), dn, db

def via(m, R):
    if m["d_swir"] <= R["fogo_dswir"] and m["nir"] <= R["fogo_nir"]:
        return "queimada"
    if m["d_ndvi"] >= R["forte_ndvi"] and m["d_solo"] >= R["forte_solo"] and m["ndvi_max_depois"] <= R["ndvi_depois_max"]:
        return "propor"
    return "conferir"

def detectar(area, dados, R):
    pasta, meta, t, mask, al = carregar(area, dados)
    a, d = compor(pasta, "antes"), compor(pasta, "depois")
    ch, dn, db = mudanca(a, d, mask, R)
    ch = nd.binary_opening(nd.binary_closing(ch, iterations=1) & mask, iterations=1)
    rot, k = nd.label(ch, np.ones((3, 3)))
    ha = meta["transform"][0] ** 2 / 1e4
    tam = np.bincount(rot.ravel()) * ha
    manter = np.flatnonzero(tam >= R["min_ha"]); manter = manter[manter > 0]
    rot[~np.isin(rot, manter)] = 0
    med = lambda x: nd.mean(np.nan_to_num(x), rot, manter) if len(manter) else []
    col = dict(d_ndvi=med(dn), d_nbr=med(db), d_swir=med(d["swir"] - a["swir"]), d_solo=med(d["solo"] - a["solo"]), nir=med(d["nir"]),
               red=med(d["red"]), ndvi_antes=med(a["ndvi"]), ndvi_depois=med(d["ndvi"]), ndvi_max_depois=med(d["ndvi_max"]))
    geo = {}
    for g, v in shapes(rot.astype("int32"), rot > 0, 8, t):
        geo.setdefault(int(v), []).append(shape(g))
    manchas = []
    for i, v in enumerate(manter):
        m = {c: float(x[i]) for c, x in col.items()}
        m.update(id=f"{area}-{i+1:04d}", ha=round(float(tam[v]), 2), geom=unary_union(geo[int(v)]))
        m["via"] = via(m, R); manchas.append(m)
    return dict(meta=meta, t=t, mask=mask, rot=rot, manchas=manchas, alertas=al, antes=a, depois=d, ha=ha)

REGRAS = json.loads((AQUI / "regras.json").read_text(encoding="utf-8")) if (AQUI / "regras.json").exists() else None

def exportar(r, destino):
    para = Transformer.from_crs(r["meta"]["epsg"], 4674, always_xy=True).transform
    fs = []
    for m in r["manchas"]:
        p = {k: (round(v, 4) if isinstance(v, float) else v) for k, v in m.items() if k != "geom"}
        p.update(imagens_antes=", ".join(x["data"] for x in r["meta"]["antes"]), imagens_depois=", ".join(x["data"] for x in r["meta"]["depois"]), decisao="pendente")
        fs.append({"type": "Feature", "properties": p, "geometry": mapping(mudar(para, m["geom"]))})
    Path(destino).write_text(json.dumps({"type": "FeatureCollection", "crs": {"type": "name", "properties": {"name": "urn:ogc:def:crs:EPSG::4674"}}, "features": fs}), encoding="utf-8")

if __name__ == "__main__":
    r = detectar(sys.argv[1], sys.argv[2], REGRAS)
    exportar(r, Path(sys.argv[2]) / sys.argv[1] / "mudancas.geojson")
    from collections import Counter
    print(sys.argv[1], Counter(m["via"] for m in r["manchas"]))
