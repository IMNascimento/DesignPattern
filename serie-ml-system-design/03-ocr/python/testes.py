"""Testes da parte pura: metricas, ordenacao de leitura, quebra de linhas, formula de dimensionamento, deteccao de texto."""
import math
import random
import unittest

import avaliacao
import dados
import dimensionar
import textos


class TestAvaliacao(unittest.TestCase):
    def test_normalizacao(self):
        self.assertEqual(avaliacao.normalizar("  a \n\n b\t c "), "a b c")

    def test_cer_zero_e_um_erro(self):
        c, w = avaliacao.cer_wer(["ola mundo"], ["ola  mundo"])
        self.assertEqual((c, w), (0.0, 0.0))
        c, w = avaliacao.cer_wer(["abcdefghij"], ["abcdefghix"])
        self.assertAlmostEqual(c, 0.1)
        self.assertAlmostEqual(w, 1.0)

    def test_hipotese_vazia(self):
        c, _ = avaliacao.cer_wer(["abc"], [""])
        self.assertAlmostEqual(c, 1.0)

    def test_corpus_nao_e_media_das_paginas(self):
        # pagina curta com 1 erro em 2 chars e pagina longa perfeita: corpus = 1/102
        c, _ = avaliacao.cer_wer(["ab", "x" * 100], ["ax", "x" * 100])
        self.assertAlmostEqual(c, 1 / 102)

    def test_referencia_vazia(self):
        with self.assertRaises(ValueError):
            avaliacao.cer_wer([""], ["a"])

    def test_ordenar_leitura(self):
        caixas = [(300, 100, 400, 130, "mundo"), (50, 102, 250, 130, "ola"), (50, 200, 200, 230, "segunda linha")]
        self.assertEqual(avaliacao.ordenar_leitura(caixas), "ola mundo\nsegunda linha")
        self.assertEqual(avaliacao.ordenar_leitura([]), "")


class TestDados(unittest.TestCase):
    def test_quebra_respeita_largura(self):
        medir = lambda s: len(s)
        linhas = dados.quebrar_linhas(["aaa bbb ccc ddd eee"], 8, medir)
        self.assertTrue(all(len(l) <= 8 for l in linhas))
        self.assertEqual(" ".join(linhas).split(), "aaa bbb ccc ddd eee".split())

    def test_paragrafos_separados_por_linha_vazia(self):
        self.assertEqual(dados.quebrar_linhas(["a b", "c"], 100, len), ["a b", "", "c"])

    def test_sem_travessao(self):
        self.assertNotIn("\u2014", textos.limpar("a \u2014 b \u2013 c"))
        rng = random.Random(1)
        self.assertTrue(all("\u2014" not in p and "\u2013" not in p for p in textos.paragrafos_pt(rng, 5)))

    def test_deterministico(self):
        a = textos.montar_texto_pagina(random.Random(3), "pt", 1000)
        b = textos.montar_texto_pagina(random.Random(3), "pt", 1000)
        self.assertEqual(a, b)


class TestDimensionar(unittest.TestCase):
    def test_formula_simples(self):
        # P = 100 * 2 = 200; C = 10 * 0,5 = 5; ceil(40) + 1 = 41
        self.assertEqual(dimensionar.servidores(100, 2, 0.5, 10, 10, 1.0), 41)
        self.assertEqual(dimensionar.servidores(100, 2, 0.5, 10, 10, 0.0), 41)

    def test_arredonda_para_cima(self):
        self.assertEqual(dimensionar.servidores(10, 1, 0.7, 10, 10, 1.0), math.ceil(10 / 7) + 1)

    def test_mistura(self):
        # 50% de 100 pag/s digitais a T=500 e 50% escaneadas a T=5: rho = 50/500 + 50/5 = 10,1; u=1 -> 11 + 1
        self.assertEqual(dimensionar.servidores(100, 1, 1.0, 500, 5, 0.5), 12)

    def test_monotonia(self):
        s = [dimensionar.servidores(100, k, 0.7, 100, 5, 0.3) for k in (1, 2, 4)]
        self.assertTrue(s[0] <= s[1] <= s[2])
        s = [dimensionar.servidores(100, 1, u, 100, 5, 0.3) for u in (0.5, 0.7, 0.9)]
        self.assertTrue(s[0] >= s[1] >= s[2])

    def test_invalidos(self):
        for args in ((10, 1, 0, 1, 1, 0.5), (10, 0.5, 0.7, 1, 1, 0.5), (10, 1, 0.7, 0, 1, 0.5), (10, 1, 0.7, 1, 1, 1.5)):
            with self.assertRaises(ValueError):
                dimensionar.servidores(*args)

    def test_backlog(self):
        self.assertAlmostEqual(dimensionar.tempo_backlog(1000, 10, 0.5, 2), 100.0)
        self.assertAlmostEqual(dimensionar.paginas_no_prazo(100, 10, 0.5, 2), 1000.0)

    def test_workers(self):
        self.assertEqual(dimensionar.workers_por_servidor(30000, 3000, 8000, 2000, 16), 4)
        self.assertEqual(dimensionar.workers_por_servidor(30000, 1000, 8000, 0, 16), 16)
        self.assertEqual(dimensionar.workers_por_servidor(30000, 5000, 8000, 0, 16), 6)

    def test_cenarios(self):
        self.assertAlmostEqual(dimensionar.CENARIOS["lote de 10 milhoes em 24 h"], 115.74, places=2)
        self.assertGreater(len(dimensionar.tabela(100, 5)), 0)



class TestPdfs(unittest.TestCase):
    def test_deteccao(self):
        import pymupdf
        import pdfs
        doc = pymupdf.open()
        doc.new_page().insert_text((72, 72), "Texto digital de teste com varios caracteres", fontsize=11)
        doc.new_page()
        a, b = doc[0], doc[1]
        self.assertTrue(pdfs.tem_texto(a))
        self.assertFalse(pdfs.tem_texto(b))
        self.assertTrue(pdfs.tem_texto_barato(a))
        self.assertFalse(pdfs.tem_texto_barato(b))
        arr = pdfs.rasterizar(a, 100)
        self.assertEqual(arr.shape[2], 3)
        self.assertAlmostEqual(arr.shape[1], 595 / 72 * 100, delta=1.5)


if __name__ == "__main__":
    unittest.main()
