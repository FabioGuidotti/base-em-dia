"""Regra simples (so queda de NDVI, sem umidade, solo nem fogo), para comparacao. Uso: python comparar_simples.py PASTA AREA..."""
import sys
import avaliar as A, detectar as D
R = {**D.REGRAS, "queda_nbr": -9, "fogo_nir": -9, "forte_ndvi": 0, "forte_solo": -9, "ndvi_depois_max": 9}
for a in sys.argv[2:]:
    s, *_ = A.avaliar(a, sys.argv[1], R)
    print("simples", a, s["alertas"], s["encontrados_propor"], "controle", s["controle_propor"], s["controle"], s["manchas"], s["manchas_ha"], "fora", len(s["propor_fora"]), s["propor_fora_ha"], flush=True)
