"""Vazao do pipeline de servico (fila de arquivos -> processos -> JSON por pagina), em paginas/s.

Cenarios: digital (so extracao de texto), ocr (PDFs escaneados e/ou imagens), misto (70% das paginas digitais por padrao).
Uso (sob flock): python medir_pipeline.py <cenario> --procs N [--motor doctr --disp gpu --threads 1 --dpi 150 --arquivos K --saida nome]
"""
import argparse
import os
import shutil
import statistics
import tempfile

from comum import DADOS, manifesto, salvar
from medir_motor import Monitor
import pipeline


def corpus(cenario, k, frac_digital):
    man = manifesto()
    dig = (DADOS / man["pdfs"]["digital"]["arquivo"]).read_bytes()
    esc = (DADOS / man["pdfs"]["escaneado"]["arquivo"]).read_bytes()
    png = [(DADOS / "paginas" / p["arquivos"]["ruido"]["png"]) for p in man["paginas"]]
    if cenario == "digital":
        return [(f"d{i}.pdf", dig) for i in range(k)]
    if cenario == "ocr":
        return [(f"e{i}.pdf", esc) for i in range(k)]
    if cenario == "imagens":
        return [(f"i{i}.png", png[i % len(png)].read_bytes()) for i in range(k * 24)]
    n_dig = round(k * frac_digital)
    d = [(f"d{i}.pdf", dig) for i in range(n_dig)]
    e = [(f"e{i}.pdf", esc) for i in range(k - n_dig)]
    itens = []
    while d or e:  # intercala para que os dois tipos cheguem misturados
        if d:
            itens.append(d.pop())
        if e:
            itens.append(e.pop())
    return itens


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cenario", choices=["digital", "ocr", "imagens", "misto"])
    ap.add_argument("--procs", type=int, default=1)
    ap.add_argument("--motor", default="doctr")
    ap.add_argument("--disp", default="gpu")
    ap.add_argument("--threads", type=int, default=1)
    ap.add_argument("--lote", type=int)
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--arquivos", type=int, default=16)
    ap.add_argument("--frac_digital", type=float, default=0.7)
    ap.add_argument("--saida")
    a = ap.parse_args()
    itens = corpus(a.cenario, a.arquivos, a.frac_digital)
    saida = tempfile.mkdtemp(prefix="ocr_saida_")
    mon = Monitor(os.getpid())
    mon.start()
    res, dur = pipeline.rodar_fila(itens, a.procs, motor=a.motor, disp=a.disp, threads=a.threads, lote=a.lote, dpi=a.dpi, saida=saida,
                                   precarregar=a.cenario != "digital")
    mon.parar.set()
    mon.join()
    paginas = sum(r["n"] for r in res)
    vias = [v for r in res for v in r["vias"]]
    tam_json = sum(os.path.getsize(os.path.join(saida, f)) for f in os.listdir(saida))
    shutil.rmtree(saida)
    out = {"cenario": a.cenario, "procs": a.procs, "motor": a.motor if a.cenario != "digital" else None, "disp": a.disp, "threads": a.threads,
           "lote": a.lote, "dpi": a.dpi, "arquivos": len(itens), "paginas": paginas, "paginas_texto": vias.count("texto"), "paginas_ocr": vias.count("ocr"),
           "duracao_s": dur, "pag_s": paginas / dur, "pag_min": 60 * paginas / dur, "pag_h": 3600 * paginas / dur,
           "lat_arquivo_medio_s": statistics.mean(r["ms_total"] for r in res) / 1000, "json_kb_por_pagina": tam_json / 1024 / paginas,
           "rss_pico_mb": mon.rss_pico / 2**20, "vram_pico_mb": mon.vram_pico,
           "potencia_media_w": statistics.mean(mon.pot) if mon.pot else None, "potencia_pico_w": max(mon.pot) if mon.pot else None,
           "gpu_util_media": statistics.mean(mon.util) if mon.util else None, "load_fim": os.getloadavg()}
    nome = a.saida or f"{a.cenario}_p{a.procs}_{a.motor}_{a.disp}"
    print(f"{nome}: {out['pag_s']:.2f} pag/s ({out['paginas_texto']} texto, {out['paginas_ocr']} ocr), VRAM {out['vram_pico_mb']}, potencia {out['potencia_media_w']}")
    salvar("p_" + nome, out)
