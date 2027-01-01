"""Testes com casos montados a mao, sem rede. Uso: python testes.py"""
import json, unittest
import numpy as np
from shapely.geometry import box, mapping, shape
import aplicar as P, detectar as D

F = lambda i, g, **k: {"type": "Feature", "properties": {"id": i, **k}, "geometry": mapping(g)}
VEG = [{"type": "Feature", "properties": {"fid": 1}, "geometry": mapping(box(-46, -17, -45.99, -16.99))},
       {"type": "Feature", "properties": {"fid": 2}, "geometry": mapping(box(-45.9, -17, -45.89, -16.99))}]
MUD = [F("m1", box(-46, -17, -45.995, -16.99)), F("m2", box(-45.9, -17, -45.89, -16.99))]
ok = lambda i, d="aceita", r="Ana": {"id": i, "decisao": d, "responsavel": r}

class Aplicar(unittest.TestCase):
    def test_sem_aceite_nada_muda(self):
        n, f, ids, a = P.aplicar(VEG, MUD, [ok("m1", "recusada")], 32723)
        self.assertEqual((n, f, ids), (VEG, [], [])); self.assertEqual(a["retirado_ha"], 0)
    def test_retira_so_a_metade_aceita(self):
        n, f, _, a = P.aplicar(VEG, MUD, [ok("m1")], 32723)
        self.assertEqual(len(n), 2); self.assertAlmostEqual(a["retirado_ha"] / (a["antes_ha"] / 2), .5, places=2)
    def test_poligono_inteiro_some(self):
        n, *_ = P.aplicar(VEG, MUD, [ok("m2")], 32723); self.assertEqual([x["properties"]["fid"] for x in n], [1])
    def test_exige_responsavel(self):
        with self.assertRaises(ValueError): P.aplicar(VEG, MUD, [ok("m1", r="")], 32723)
    def test_rejeita_mancha_desconhecida_e_duplicada(self):
        with self.assertRaises(ValueError): P.aplicar(VEG, MUD, [ok("zz")], 32723)
        with self.assertRaises(ValueError): P.aplicar(VEG, MUD, [ok("m1"), ok("m1", "recusada")], 32723)

class Regras(unittest.TestCase):
    R = D.REGRAS
    def m(self, **k): return {**dict(d_ndvi=.3, d_swir=.12, d_solo=.2, nir=.27, ndvi_max_depois=.25), **k}
    def test_solo_exposto_propoe(self): self.assertEqual(D.via(self.m(), self.R), "propor")
    def test_fogo_nao_atualiza_mapa(self): self.assertEqual(D.via(self.m(d_swir=-.03, nir=.11), self.R), "queimada")
    def test_sem_persistencia_vai_para_pessoa(self): self.assertEqual(D.via(self.m(ndvi_max_depois=.6), self.R), "conferir")
    def test_fora_do_mapa_nunca_entra(self):
        u = np.ones((4, 4)); a = {"ndvi": .7 * u, "nbr": .5 * u}; d = {"ndvi": .2 * u, "nbr": .0 * u}
        k = np.zeros((4, 4), bool); k[0, 0] = True
        self.assertEqual(D.mudanca(a, d, k, self.R)[0].sum(), 1)
    def test_falta_de_dado_nao_vira_perda(self):
        u = np.ones((2, 2)); n = np.full((2, 2), np.nan)
        self.assertEqual(D.mudanca({"ndvi": .7 * u, "nbr": .5 * u}, {"ndvi": n, "nbr": n}, u.astype(bool), self.R)[0].sum(), 0)

if __name__ == "__main__": unittest.main()
