"""Testes de comportamento (sem GPU, sem modelos): python testes.py"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

import dimensionar as dz
from comum import DADOS, der, ler_rttm, normalizar, percentil, rttm_linhas, wer
from pipeline import acuracia_locutor_palavras, agrupar, atribuir, extrair_audio, juntar
from servidor import Estado


class TextoEWer(unittest.TestCase):
    def test_normalizar(self):
        self.assertEqual(normalizar("Hello,  WORLD! It's 5."), "hello world it's 5")

    def test_wer(self):
        self.assertEqual(wer("a b c d", "a b c d"), 0.0)
        self.assertAlmostEqual(wer("a b c d", "a x c d"), 0.25)  # 1 substituição em 4
        self.assertAlmostEqual(wer("a b c d", "a b c"), 0.25)  # 1 deleção
        self.assertAlmostEqual(wer("a b", "a b c d"), 1.0)  # 2 inserções em 2
        self.assertEqual(wer("Hello, World", "hello world"), 0.0)


class Der(unittest.TestCase):
    REF = [(0.0, 10.0, "A"), (11.0, 20.0, "B")]

    def test_perfeito_e_rotulos_trocados(self):
        self.assertEqual(der(self.REF, self.REF)["der"], 0.0)
        trocado = [(0.0, 10.0, "X"), (11.0, 20.0, "Y")]
        self.assertAlmostEqual(der(self.REF, trocado)["der"], 0.0, places=6)

    def test_tudo_perdido(self):
        r = der(self.REF, [])
        self.assertAlmostEqual(r["perdida"], 1.0, places=6)
        self.assertAlmostEqual(r["der"], 1.0, places=6)

    def test_falso_alarme(self):
        hip = self.REF + [(20.0, 29.0, "A")]  # 9 s a mais, sobre 19 s de fala real
        r = der(self.REF, hip)
        self.assertAlmostEqual(r["falso_alarme"], 9 / 19, places=2)

    def test_confusao(self):
        # um único rótulo para dois locutores: metade da fala (a de B) fica confusa
        hip = [(0.0, 10.0, "X"), (11.0, 20.0, "X")]
        r = der(self.REF, hip)
        self.assertAlmostEqual(r["confusao"], 9 / 19, places=2)
        self.assertAlmostEqual(r["perdida"], 0.0, places=6)

    def test_colar_ignora_fronteiras(self):
        hip = [(0.2, 10.2, "A"), (11.2, 20.0, "B")]
        self.assertGreater(der(self.REF, hip)["der"], der(self.REF, hip, colar=0.25)["der"])

    def test_rttm_ida_e_volta(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.rttm"
            p.write_text("\n".join(rttm_linhas("x", self.REF)))
            self.assertEqual(ler_rttm(p), [(0.0, 10.0, "A"), (11.0, 20.0, "B")])


class Estatistica(unittest.TestCase):
    def test_percentil(self):
        self.assertEqual(percentil(list(range(101)), 50), 50)
        self.assertEqual(percentil([10, 20], 50), 15)
        self.assertEqual(percentil([], 50), 0.0)


class Juncao(unittest.TestCase):
    PAL = [{"w": "oi", "ini": 0.0, "fim": 0.5}, {"w": "tudo", "ini": 0.6, "fim": 1.0}, {"w": "bem", "ini": 3.0, "fim": 3.4},
           {"w": "sim", "ini": 9.0, "fim": 9.3}]
    DIAR = [(0.0, 1.2, "S0"), (2.8, 3.6, "S1")]

    def test_maior_sobreposicao_e_mais_proximo(self):
        self.assertEqual(atribuir(self.PAL, self.DIAR), ["S0", "S0", "S1", "S1"])  # a última, sem sobreposição, vai ao mais próximo

    def test_agrupar(self):
        seg = juntar(self.PAL, self.DIAR)
        self.assertEqual([s["locutor"] for s in seg], ["S0", "S1"])
        self.assertEqual(seg[0]["texto"], "oi tudo")
        self.assertEqual((seg[0]["inicio"], seg[0]["fim"]), (0.0, 1.0))

    def test_palavra_na_fronteira_vai_para_quem_cobre_mais(self):
        pal = [{"w": "x", "ini": 1.0, "fim": 2.0}]
        self.assertEqual(atribuir(pal, [(0.0, 1.3, "A"), (1.3, 3.0, "B")]), ["B"])

    def test_sem_diarizacao(self):
        self.assertEqual(atribuir(self.PAL, []), ["S?"] * 4)
        self.assertEqual(juntar([], self.DIAR), [])

    def test_acuracia_por_palavra(self):
        ref = [(0.0, 2.0, "A"), (2.0, 4.0, "B")]
        pal = [{"w": "a", "ini": 0.5, "fim": 0.9}, {"w": "b", "ini": 2.5, "fim": 2.9}, {"w": "c", "ini": 3.0, "fim": 3.5}]
        self.assertEqual(acuracia_locutor_palavras(pal, ref, ["X", "Y", "Y"]), 1.0)  # rótulos diferentes, mapeamento ótimo
        self.assertAlmostEqual(acuracia_locutor_palavras(pal, ref, ["X", "Y", "X"]), 2 / 3)


class Extracao(unittest.TestCase):
    def test_ffmpeg_extrai_mono_16k_de_video(self):
        with tempfile.TemporaryDirectory() as d:
            mp4 = Path(d) / "v.mp4"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=black:s=64x64:r=5",
                            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=2", "-t", "2",
                            "-c:v", "libx264", "-c:a", "aac", "-shortest", str(mp4)], check=True)
            a = extrair_audio(str(mp4))
            self.assertAlmostEqual(len(a) / 16000, 2.0, delta=0.15)
            self.assertGreater(float(np.abs(a).max()), 0.1)
            b = extrair_audio(str(mp4), inicio=0.5, dur=1.0)
            self.assertAlmostEqual(len(b) / 16000, 1.0, delta=0.1)


class ExtracaoErros(unittest.TestCase):
    def test_arquivo_quebrado_vira_erro_legivel(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "lixo.mp4"
            p.write_bytes(b"isto nao e um mp4")
            with self.assertRaises(RuntimeError) as c:
                extrair_audio(str(p))
            self.assertIn("ffmpeg falhou", str(c.exception))
            vazio = Path(d) / "vazio.wav"
            vazio.write_bytes(b"")
            with self.assertRaises(RuntimeError):
                extrair_audio(str(vazio))


class Dimensionamento(unittest.TestCase):
    def test_formulas(self):
        self.assertEqual(dz.carga_pico(10, 4), 40)
        self.assertEqual(dz.capacidade_util(100, 0.7), 70)
        self.assertEqual(dz.servidores(140, 100, 0.7), 2 + 1)  # ceil(140/70) = 2, mais 1
        self.assertEqual(dz.servidores(141, 100, 0.7), 3 + 1)
        self.assertEqual(dz.servidores(1, 100, 0.7), 1 + 1)  # mesmo carga mínima pede N+1
        self.assertEqual(dz.servidores(70, 100, 0.7, redundancia=0), 1)
        self.assertAlmostEqual(dz.tempo_backlog_h(1000, 100, 0.5, 4), 5.0)

    def test_u_invalido(self):
        with self.assertRaises(ValueError):
            dz.capacidade_util(100, 0)
        with self.assertRaises(ValueError):
            dz.servidores(10, 0, 0.7)

    def test_cenarios_em_horas_de_audio_por_hora(self):
        c = dz.cenarios()
        self.assertAlmostEqual(c["1.000 h de áudio por dia"]["A"], 1000 / 24)
        self.assertAlmostEqual(c["1.000 arquivos de 5 min por hora"]["A"], 1000 * 5 / 60)
        self.assertAlmostEqual(c["10.000 arquivos de 5 min por hora"]["arquivos_por_hora"], 10000)

    def test_monotonia(self):
        t = dz.tabela(100)
        s = {(l["cenario"], l["k"], l["u"]): l["S"] for l in t}
        for cen in dz.cenarios():
            for u in dz.UTILIZACOES:
                self.assertLessEqual(s[(cen, 1, u)], s[(cen, 2, u)])
                self.assertLessEqual(s[(cen, 2, u)], s[(cen, 4, u)])
            for k in dz.FATORES_PICO:
                self.assertGreaterEqual(s[(cen, k, 0.5)], s[(cen, k, 0.9)])

    def test_workers_por_servidor(self):
        self.assertEqual(dz.workers_por_servidor(31, 3, 8, 2.5, 16), 3)  # a VRAM limita
        self.assertEqual(dz.workers_por_servidor(31, 10, 8, 1, 16), 3)  # a RAM limita


class Servidor(unittest.TestCase):
    def test_fila_cheia_devolve_none(self):
        e = Estado(max_fila=2)
        self.assertEqual([e.novo(), e.novo(), e.novo()], [1, 2, None])
        e.concluir({"id": 1, "ok": True, "audio_s": 5, "tempos": {}, "segmentos": 3, "palavras": 9})
        self.assertEqual(e.novo(), 3)  # abriu vaga
        e.concluir({"id": 2, "ok": False, "erro": "x"})
        self.assertEqual(e.jobs[2]["estado"], "erro")


@unittest.skipUnless((DADOS / "manifesto.json").exists(), "dados ainda não gerados (python dados.py)")
class DadosSinteticos(unittest.TestCase):
    def test_verdade_conhecida_consistente(self):
        man = json.loads((DADOS / "manifesto.json").read_text())
        convs = [m for m in man if m["nome"].startswith("conv")]
        self.assertEqual(len(convs), 12)
        for m in convs:
            segs = sorted(ler_rttm(Path(m["rttm"])))
            self.assertEqual(len({s[2] for s in segs}), m["locutores"])
            for a, b in zip(segs, segs[1:]):
                self.assertLess(a[1], b[0])  # sem fala sobreposta, com pausa
                self.assertNotEqual(a[2], b[2])  # turnos alternam de locutor
            self.assertLessEqual(segs[-1][1], m["duracao_s"])
            self.assertEqual(sf.info(m["wav"]).samplerate, 16000)


if __name__ == "__main__":
    unittest.main(verbosity=1)
