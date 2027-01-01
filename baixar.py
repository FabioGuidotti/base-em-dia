"""Baixa, para uma area, Sentinel-2 (AWS, aberto), vegetacao 2025 do IEF-MG e alertas DETER do INPE.

So le a janela necessaria de cada imagem. Uso: python baixar.py AREA PASTA_DADOS
"""
import json, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from pyproj import Transformer

AQUI = Path(__file__).parent
CFG = json.loads((AQUI / "areas.json").read_text(encoding="utf-8"))
STAC = "https://earth-search.aws.element84.com/v1/search"
IDE = "https://geoserver.meioambiente.mg.gov.br/ows"
INPE = "https://terrabrasilis.dpi.inpe.br/geoserver/ows"
URFBIO = ["no", "nor", "amsf", "jeq", "cn", "ap", "ne", "co", "tm"]
BANDAS = ["red", "nir", "swir16", "swir22", "scl"]

def pedir(url, corpo=None, tentativas=3):
    for n in range(tentativas):
        try:
            r = urllib.request.Request(url, corpo and json.dumps(corpo).encode(), {"content-type": "application/json"})
            return json.load(urllib.request.urlopen(r, timeout=100))
        except Exception:
            if n == tentativas - 1:
                raise
            time.sleep(2 * (n + 1))

def grade(lon, lat):
    epsg = 32700 + int((lon + 180) // 6) + 1
    x, y = Transformer.from_crs(4326, epsg, always_xy=True).transform(lon, lat)
    m, p = CFG["lado_km"] * 1000, CFG["pixel_m"]
    x0, y0 = round((x - m / 2) / p) * p, round((y + m / 2) / p) * p
    n = m // p
    t = Transformer.from_crs(epsg, 4326, always_xy=True)
    xs, ys = t.transform([x0, x0 + m, x0, x0 + m], [y0, y0, y0 - m, y0 - m])
    return epsg, from_origin(x0, y0, p, p), n, [min(xs), min(ys), max(xs), max(ys)]

def cenas(bbox, periodo, quantas=3):
    """As `quantas` datas mais limpas que cobrem a area; mosaico por data."""
    r = pedir(STAC, {"collections": ["sentinel-2-c1-l2a"], "bbox": bbox, "limit": 100,
                     "datetime": f"{periodo[0]}T00:00:00Z/{periodo[1]}T23:59:59Z", "query": {"eo:cloud_cover": {"lt": 5}}})
    datas = {}
    for f in r["features"]:
        datas.setdefault(f["properties"]["datetime"][:10], []).append(f)
    return datas

def ler(item, banda, epsg, transf, n):
    a = item["assets"][banda]
    rb = a.get("raster:bands", [{}])[0]
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=3, GDAL_HTTP_RETRY_DELAY=1, GDAL_CACHEMAX=32):
        with rasterio.open(a["href"]) as s, WarpedVRT(s, crs=f"EPSG:{epsg}", transform=transf, width=n, height=n,
                resampling=Resampling.nearest if banda == "scl" else Resampling.average) as v:
            d = v.read(1)
    if banda == "scl":
        return d
    f = d.astype("float32") * rb.get("scale", 1e-4) + rb.get("offset", 0)
    f[d == 0] = np.nan
    return f

LEITORES = ThreadPoolExecutor(10)   # a espera e de rede, nao de processador

def mosaico(itens, epsg, transf, n):
    saida = {}
    lidos = {(i, b): LEITORES.submit(ler, it, b, epsg, transf, n) for i, it in enumerate(itens) for b in BANDAS}
    for b in BANDAS:
        alvo = None
        for i in range(len(itens)):
            d = lidos.pop((i, b)).result()
            if alvo is None:
                alvo = d
            else:
                falta = (alvo == 0) if b == "scl" else np.isnan(alvo)
                alvo[falta] = d[falta]
        saida[b] = alvo
    return saida

def baixar_epoca(nome, bbox, periodo, epsg, transf, n, pasta):
    pronto = pasta / f"{nome}.json"
    if pronto.exists():
        return json.loads(pronto.read_text())
    datas = cenas(bbox, periodo)
    ordem = sorted(datas, key=lambda d: (round(np.mean([f["properties"]["eo:cloud_cover"] for f in datas[d]]), 1), d))
    usadas, pilha = [], []
    for d in ordem:
        m = mosaico(datas[d], epsg, transf, n)
        limpo = np.isin(m["scl"], [4, 5, 6, 7]) & np.isfinite(m["red"])   # vegetacao, solo, agua, nao classificado
        if limpo.mean() < 0.85:
            continue
        for b in BANDAS[:-1]:
            m[b][~limpo] = np.nan
        pilha.append(np.stack([m[b] for b in BANDAS[:-1]]).astype("float32"))
        usadas.append({"data": d, "limpo": round(float(limpo.mean()), 4), "cenas": [f["id"] for f in datas[d]]})
        if len(usadas) == 3:
            break
    if len(usadas) < 2:
        raise SystemExit(f"{nome}: menos de 2 datas limpas")
    np.save(pasta / f"{nome}.npy", np.stack(pilha))
    pronto.write_text(json.dumps(usadas))
    return usadas

def vegetacao(bbox, pasta):
    """Poligonos do mapa oficial, por regional; junta as regionais que tocam a area."""
    fs, origem = [], []
    if (pasta / "vegetacao_origem.json").exists():
        return json.loads((pasta / "vegetacao_origem.json").read_text())
    for u in URFBIO:
        camada = f"IDE:ide_210604_mg_analise_car_veg_2025_{u}_pol"
        q = dict(service="WFS", version="1.0.0", request="GetFeature", typeName=camada, outputFormat="application/json",
                 bbox=",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4674")
        r = pedir(IDE + "?" + urllib.parse.urlencode(q))
        if r["features"]:
            fs += r["features"]; origem.append([camada, len(r["features"])])
    (pasta / "vegetacao.json").write_text(json.dumps({"type": "FeatureCollection", "features": fs}))
    (pasta / "vegetacao_origem.json").write_text(json.dumps(origem))
    return origem

def deter(bbox, pasta):
    q = dict(service="WFS", version="1.0.0", request="GetFeature", typeName="deter-cerrado-nb:deter_cerrado",
             outputFormat="application/json", bbox=",".join(f"{v:.6f}" for v in bbox) + ",EPSG:4674")
    r = pedir(INPE + "?" + urllib.parse.urlencode(q))
    (pasta / "deter.json").write_text(json.dumps(r))
    return len(r["features"])

if __name__ == "__main__":
    area, pasta = sys.argv[1], Path(sys.argv[2]) / sys.argv[1]
    pasta.mkdir(parents=True, exist_ok=True)
    lon, lat = CFG["areas"][area]["centro"]
    epsg, transf, n, bbox = grade(lon, lat)
    ini = time.time()
    with ThreadPoolExecutor(4) as ex:
        a = ex.submit(baixar_epoca, "antes", bbox, CFG["epocas"]["antes"], epsg, transf, n, pasta)
        d = ex.submit(baixar_epoca, "depois", bbox, CFG["epocas"]["depois"], epsg, transf, n, pasta)
        v = ex.submit(vegetacao, bbox, pasta); t = ex.submit(deter, bbox, pasta)
        meta = dict(area=area, epsg=epsg, transform=list(transf)[:6], n=n, bbox=bbox, antes=a.result(), depois=d.result(),
                    vegetacao=v.result(), deter_total=t.result(), baixado_em=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    (pasta / "meta.json").write_text(json.dumps(meta, indent=1))
    print(area, round(time.time() - ini), "s", [x["data"] for x in meta["antes"]], [x["data"] for x in meta["depois"]], meta["vegetacao"], meta["deter_total"])
