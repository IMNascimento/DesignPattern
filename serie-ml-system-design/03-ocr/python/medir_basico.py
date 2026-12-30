"""Etapa 'basico' (sem OCR): decodificar PNG/JPEG, rasterizar PDF por dpi, extrair camada de texto, custo de detectar texto."""
import statistics
import time

import numpy as np
import pymupdf
from PIL import Image

import avaliacao
import pdfs
from comum import DADOS, manifesto, salvar


def decodificacao(man):
    res = {}
    for perfil in ("limpo", "ruido", "baixa"):
        for fmt in ("png", "jpg"):
            tempos, tam, mp = [], [], []
            for p in man["paginas"]:
                arq = DADOS / "paginas" / p["arquivos"][perfil][fmt]
                tam.append(arq.stat().st_size)
                ts = []
                for _ in range(3):
                    t = time.perf_counter()
                    im = Image.open(arq).convert("RGB")
                    im.load()
                    ts.append(time.perf_counter() - t)
                tempos.append(min(ts))
                mp.append(im.size[0] * im.size[1] / 1e6)
            res[f"{perfil}_{fmt}"] = {"ms_por_pagina": 1000 * statistics.mean(tempos), "mp_por_pagina": statistics.mean(mp),
                                      "ms_por_megapixel": 1000 * sum(tempos) / sum(mp), "megapixels_por_s": sum(mp) / sum(tempos),
                                      "kb_medio": statistics.mean(tam) / 1024}
    return res


def rasterizacao(man):
    res = {}
    for nome in ("digital", "escaneado"):
        doc = pymupdf.open(DADOS / man["pdfs"][nome]["arquivo"])
        res[nome] = {}
        for dpi in (100, 150, 200, 300):
            ts = []
            for _ in range(3):
                t = time.perf_counter()
                for pg in doc:
                    arr = pdfs.rasterizar(pg, dpi)
                ts.append(time.perf_counter() - t)
            n = len(doc)
            res[nome][str(dpi)] = {"pag_s": n / min(ts), "ms_por_pagina": 1000 * min(ts) / n, "megapixels": arr.shape[0] * arr.shape[1] / 1e6}
    return res


def extracao_e_deteccao(man):
    res = {}
    for nome in ("digital", "escaneado", "misto"):
        info = man["pdfs"][nome]
        doc = pymupdf.open(DADOS / info["arquivo"])
        n = len(doc)
        t_open = []
        for _ in range(5):
            t = time.perf_counter()
            pymupdf.open(DADOS / info["arquivo"]).close()
            t_open.append(time.perf_counter() - t)
        extr = []
        for _ in range(5):
            t = time.perf_counter()
            textos = [pdfs.texto_camada(pg) for pg in doc]
            extr.append(time.perf_counter() - t)
        det = []
        for _ in range(5):
            t = time.perf_counter()
            dec = [pdfs.tem_texto(pg) for pg in doc]
            det.append(time.perf_counter() - t)
        detb = []
        for _ in range(5):
            t = time.perf_counter()
            decb = [pdfs.tem_texto_barato(pg) for pg in doc]
            detb.append(time.perf_counter() - t)
        r = {"paginas": n, "abrir_ms": 1000 * min(t_open), "extracao_pag_s": n / min(extr), "extracao_us_por_pagina": 1e6 * min(extr) / n,
             "deteccao_us_por_pagina": 1e6 * min(det) / n, "deteccao_barata_us_por_pagina": 1e6 * min(detb) / n,
             "paginas_com_texto": int(sum(dec)), "paginas_com_texto_barata": int(sum(decb))}
        if nome == "misto":
            real = [t == "digital" for t in info["tipos"]]
            r["deteccao_acertos"] = int(sum(a == b for a, b in zip(dec, real)))
        if nome == "digital":
            c, w = avaliacao.cer_wer(info["refs"], textos)
            r["cer_extracao"], r["wer_extracao"] = c, w
        res[nome] = r
    return res


if __name__ == "__main__":
    man = manifesto()
    salvar("basico", {"decodificacao": decodificacao(man), "rasterizacao": rasterizacao(man), "pdf": extracao_e_deteccao(man)})
