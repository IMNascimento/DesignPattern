"""Processamento de um arquivo (PNG, JPEG ou PDF) em paginas com texto: extrair a camada de texto quando existe, senao OCR.

Cada worker (processo) carrega o motor uma vez (carregamento preguicoso: so se aparecer uma pagina que precisa de OCR).
"""
import io
import json
import multiprocessing as mp
import os
import time
from pathlib import Path

import numpy as np
import pymupdf
from PIL import Image

import avaliacao
import pdfs

_W = {}


def iniciar_worker(motor="rapidocr", disp="cpu", threads=1, lote=None, dpi=150, saida=None, precarregar=True):
    _W.update(motor=motor, disp=disp, threads=threads, lote=lote, dpi=dpi, saida=saida, m=None)
    if precarregar:
        _motor()
        amostra = Path(__file__).resolve().parent / "dados" / "paginas" / "p00_ruido.png"
        if amostra.exists():  # aquecimento fora do relogio (kernels, alocador)
            ocr_array(np.asarray(Image.open(amostra).convert("RGB")))


def _motor():
    if _W["m"] is None:
        from motores import MOTORES
        _W["m"] = MOTORES[_W["motor"]](_W["disp"], _W["threads"], _W["lote"])
    return _W["m"]


def ocr_array(a):
    return avaliacao.ordenar_leitura(_motor().ler(a))


def processar(item):
    """item: (nome, bytes). Devolve o JSON por pagina; se _W['saida'] existir grava <nome>.json la."""
    nome, dados = item
    t0 = time.perf_counter()
    paginas = []
    ext = nome.lower().rsplit(".", 1)[-1]
    if ext == "pdf":
        doc = pymupdf.open(stream=dados, filetype="pdf")
        for i, pg in enumerate(doc):
            t = time.perf_counter()
            if pdfs.tem_texto(pg):
                txt, via = pdfs.texto_camada(pg), "texto"
            else:
                txt, via = ocr_array(pdfs.rasterizar(pg, _W["dpi"])), "ocr"
            paginas.append({"pagina": i + 1, "via": via, "texto": txt, "ms": 1000 * (time.perf_counter() - t)})
    else:
        a = np.asarray(Image.open(io.BytesIO(dados)).convert("RGB"))
        t = time.perf_counter()
        paginas.append({"pagina": 1, "via": "ocr", "texto": ocr_array(a), "ms": 1000 * (time.perf_counter() - t)})
    out = {"arquivo": nome, "paginas": paginas, "ms_total": 1000 * (time.perf_counter() - t0), "pid": os.getpid()}
    if _W.get("saida"):
        Path(_W["saida"], nome + ".json").write_text(json.dumps(out, ensure_ascii=False))
    return {"arquivo": nome, "n": len(paginas), "vias": [p["via"] for p in paginas], "ms_total": out["ms_total"]}


def rodar_fila(itens, procs, **cfg):
    """Fila de arquivos -> pool de processos. Devolve (resultados, segundos) medindo depois de todos os workers prontos."""
    ctx = mp.get_context("spawn")
    cfg_pre = dict(cfg)
    with ctx.Pool(procs, iniciar_worker, tuple(cfg_pre.get(k) for k in ("motor", "disp", "threads", "lote", "dpi", "saida")) + (cfg.get("precarregar", True),)) as pool:
        pool.map(_ping, range(procs * 4), chunksize=1)  # garante processos vivos
        t0 = time.perf_counter()
        res = list(pool.imap_unordered(processar, itens, chunksize=1))
        return res, time.perf_counter() - t0


def _ping(_):
    time.sleep(0.05)
    return os.getpid()
