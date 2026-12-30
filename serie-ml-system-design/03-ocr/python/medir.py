"""Consolida os resultados parciais (parcial/*.json) em resultados.json, com maquina, versoes e load average.

As medicoes em si rodam por medir_basico.py, medir_motor.py, medir_pipeline.py e carga.ts (ver bateria*.sh e REPRODUZIR no artigo),
sempre sob `flock /tmp/claude-1000/mlsd-bench.lock`. Este arquivo so le, calcula derivados (por codigo) e escreve.
Uso: python medir.py
"""
import json
import os
import statistics
import time

from scipy import stats

import avaliacao
from comum import AQUI, PARCIAL, manifesto, maquina, versoes


def carregar():
    return {p.stem: json.loads(p.read_text()) for p in sorted(PARCIAL.glob("*.json"))}


def resumo(r):
    """Remove hipoteses e confiancas (grandes) de um resultado de medir_motor."""
    return {k: v for k, v in r.items() if k not in ("hipoteses", "confs")}


def cer_por_pagina(man, r):
    spec = r["spec"].split(":")
    if spec[0] == "img":
        refs = [p["ref"] for p in man["paginas"][:int(spec[2])]]
    else:
        refs = man["pdfs"][spec[1]]["refs"][:int(spec[3])]
    return [avaliacao.cer_wer([a], [b])[0] if a.strip() else None for a, b in zip(refs, r["hipoteses"])]


def montar():
    P = carregar()
    man = manifesto()
    out = {"gerado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "maquina": maquina(), "versoes": versoes(), "load_average_consolidacao": os.getloadavg()}
    out["dados"] = {"paginas": len(man["paginas"]), "palavras_ref": sum(p["n_palavras"] for p in man["paginas"]),
                    "chars_ref": sum(p["n_chars"] for p in man["paginas"]), "dpi": man["dpi"], "a4_px": man["a4_px"],
                    "fontes": sorted({p["fonte"] for p in man["paginas"]}), "perfis": ["limpo", "ruido", "baixa"]}
    if "basico" in P:
        b = P["basico"]
        out["decodificacao"], out["rasterizacao"], out["pdf"] = b["decodificacao"], b["rasterizacao"], b["pdf"]
        out["basico_load_inicio"] = b["_load_inicio"]
    brutos = {}
    for nome, d in P.items():
        if nome.startswith("m_"):
            brutos[nome[2:]] = [resumo(r) for r in d["resultados"]]
    out["motores_brutos"] = brutos

    # qualidade: arquivos q_<motor>_<disp>
    qual, conf = {}, {}
    for nome, d in P.items():
        if nome.startswith("m_q_"):
            for r in d["resultados"]:
                chave = f"{r['motor']}_{r['dispositivo']}"
                perfil = r["spec"].split(":")[1]
                n12 = [p["ref"] for p in man["paginas"][:12]]
                h12 = r["hipoteses"][:12]
                c12, w12 = avaliacao.cer_wer(n12, h12)
                qual.setdefault(chave, {})[perfil] = {**resumo(r), "cer_12": c12, "wer_12": w12}
                cpp = cer_por_pagina(man, r)
                pares = [(c, k) for c, k in zip(cpp, r.get("confs") or [None] * len(cpp)) if c is not None and k is not None]
                conf.setdefault(chave, {"cer": [], "conf": []})
                conf[chave]["cer"] += [p[0] for p in pares]
                conf[chave]["conf"] += [p[1] for p in pares]
    out["qualidade"] = qual
    tri = {}
    for k, v in conf.items():
        n = len(v["cer"])
        if n < 8:
            continue
        q = n // 4
        pior = set(sorted(range(n), key=lambda i: -v["cer"][i])[:q])
        baixa = set(sorted(range(n), key=lambda i: v["conf"][i])[:q])
        tri[k] = {"paginas": n, "quartil": q, "piores_capturados": len(pior & baixa),
                  "cer_medio_piores": statistics.mean(v["cer"][i] for i in pior), "cer_medio_resto": statistics.mean(v["cer"][i] for i in range(n) if i not in pior)}
    out["triagem_por_confianca"] = tri
    out["confianca_vs_cer"] = {k: {"paginas": len(v["cer"]), "spearman": stats.spearmanr(v["conf"], v["cer"]).statistic,
                                   "conf_media": statistics.mean(v["conf"])} for k, v in conf.items() if len(v["cer"]) > 3}

    # dpi: arquivos d_*
    dpi = {}
    for nome, d in P.items():
        if nome.startswith("m_d_"):
            for r in d["resultados"]:
                chave = f"{r['motor']}_{r['dispositivo']}"
                _, pdf, dp, n = r["spec"].split(":")
                item = {**resumo(r)}
                if pdf == "digital":
                    cpp = cer_por_pagina(man, r)
                    pts = man["pdfs"]["digital"]["pt_por_pagina"][:int(n)]
                    for pt in (9, 10.5, 12):
                        sel = [i for i, x in enumerate(pts) if x == pt]
                        c, w = avaliacao.cer_wer([man["pdfs"]["digital"]["refs"][i] for i in sel], [r["hipoteses"][i] for i in sel])
                        item[f"cer_{pt}pt"] = c
                dpi.setdefault(chave, {}).setdefault(pdf, {})[dp] = item
    out["dpi"] = dpi

    # lote: m_l_*
    lote = {}
    for nome, d in P.items():
        if nome.startswith("m_l_"):
            for r in d["resultados"]:
                lote.setdefault(f"{r['motor']}_{r['dispositivo']}", {})[str(r["lote"])] = resumo(r)
    out["lote"] = lote

    # escala CPU: m_e_*; processos GPU: m_g_*
    esc, gpu = {}, {}
    for nome, d in P.items():
        if nome.startswith("m_e_"):
            for r in d["resultados"]:
                esc.setdefault(f"{r['motor']}_{r['dispositivo']}", {})[f"p{r['procs']}_t{r['threads_por_proc']}"] = resumo(r)
        if nome.startswith("m_g_"):
            for r in d["resultados"]:
                gpu.setdefault(f"{r['motor']}_{r['dispositivo']}", {})[f"p{r['procs']}" + (f"_b{r['lote']}" if r["lote"] else "")] = resumo(r)
    out["escala_cpu"], out["escala_gpu_processos"] = esc, gpu

    out["pipeline"] = {n[2:]: {k: v for k, v in d.items() if not k.startswith("_")} for n, d in P.items() if n.startswith("p_")}
    out["servico"] = {n[2:]: d for n, d in P.items() if n.startswith("s_")}
    pl = out["pipeline"]
    dig = {k: v for k, v in pl.items() if k.startswith("digital_p")}
    ocr = {k: v for k, v in pl.items() if k.startswith("ocr_doctr_gpu_p")}
    if dig and ocr:
        kd = max(dig, key=lambda k: dig[k]["pag_s"])
        ko = max(ocr, key=lambda k: ocr[k]["pag_s"])
        out["dimensionamento"] = {"T_digital_pag_s": dig[kd]["pag_s"], "config_digital": kd, "T_ocr_pag_s": ocr[ko]["pag_s"], "config_ocr": ko,
                                  "rss_mb_por_worker_ocr": ocr[ko]["rss_pico_mb"] / ocr[ko]["procs"], "vram_mb_por_worker_ocr": ocr[ko]["vram_pico_mb"] / ocr[ko]["procs"],
                                  "potencia_media_w_ocr": ocr[ko]["potencia_media_w"]}
        mis = pl.get("misto70_doctr_gpu_p4")
        if mis and "digital_p4" in pl and "ocr_doctr_gpu_p4" in pl:
            f = mis["paginas_texto"] / mis["paginas"]
            prev = 1 / (f / pl["digital_p4"]["pag_s"] + (1 - f) / pl["ocr_doctr_gpu_p4"]["pag_s"])
            out["dimensionamento"]["validacao_mistura"] = {"frac_digital": f, "previsto_pag_s": prev, "medido_pag_s": mis["pag_s"],
                                                           "erro_pct": 100 * (mis["pag_s"] - prev) / prev}
    (AQUI / "resultados.json").write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("resultados.json escrito;", len(brutos), "grupos de motor,", len(out["pipeline"]), "de pipeline,", len(out["servico"]), "de servico")


if __name__ == "__main__":
    montar()
