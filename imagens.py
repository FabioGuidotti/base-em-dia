"""Imagem em cor natural (10 m) de uma data por epoca, para a pagina de revisao. Uso: python imagens.py PASTA AREA SAIDA"""
import json, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, rasterio, urllib.request
from PIL import Image
from rasterio.enums import Resampling
from rasterio.transform import Affine
from rasterio.vrt import WarpedVRT

def ler(cena, epsg, t, n, b):
    it = json.load(urllib.request.urlopen(f"https://earth-search.aws.element84.com/v1/collections/sentinel-2-c1-l2a/items/{cena}", timeout=60))
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=3, GDAL_CACHEMAX=32):
        with rasterio.open(it["assets"]["visual"]["href"]) as s, WarpedVRT(s, crs=f"EPSG:{epsg}", transform=t, width=n, height=n, resampling=Resampling.bilinear) as v:
            return v.read(b)

if __name__ == "__main__":
    m = json.loads((Path(sys.argv[1]) / sys.argv[2] / "meta.json").read_text()); n = m["n"] * 2
    t = Affine(*m["transform"]) * Affine.scale(.5)
    for ep in ("antes", "depois"):
        sai = Path(sys.argv[3]) / f"{sys.argv[2]}_{ep}.jpg"
        if sai.exists(): continue
        d = m[ep][0]; img = np.zeros((n, n, 3), "uint8")
        with ThreadPoolExecutor(6) as ex:
            fs = [[ex.submit(ler, c, m["epsg"], t, n, b) for b in (1, 2, 3)] for c in d["cenas"]]
            for f in fs:
                x = np.stack([q.result() for q in f], -1); v = img.sum(-1) == 0; img[v] = x[v]
        img = (np.clip(img / 255 * 1.25, 0, 1) ** .85 * 255).astype("uint8")
        Image.fromarray(img).save(sai, quality=72, optimize=True); print(sai.name, d["data"], sai.stat().st_size // 1024, "KB", flush=True)
