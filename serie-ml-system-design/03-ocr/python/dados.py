"""Gera o conjunto sintetico com verdade conhecida: paginas A4 a 200 dpi (PNG e JPEG) em 3 perfis e PDFs digital, escaneado e misto.

Uso: python dados.py [pasta_saida]   (padrao: ./dados). Deterministico (semente fixa).
"""
import json
import random
import sys
from pathlib import Path

import pymupdf as fitz
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import textos

DPI = 200
A4_PX = (round(8.27 * DPI), round(11.69 * DPI))  # 1654 x 2339
FONTES = {
    "DejaVuSans": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "DejaVuSerif": "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
    "LiberationSans": "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
    "LiberationSerif": "/usr/share/fonts/truetype/liberation/LiberationSerif-Regular.ttf",
}
PERFIS = ("limpo", "ruido", "baixa")
N_PAGINAS = 24  # 12 em ingles, 12 em portugues
SEMENTE = 20261230


def quebrar_linhas(paragrafos, largura, medir):
    """Quebra por palavras. `medir(str)` devolve a largura. Paragrafos separados por linha vazia."""
    linhas = []
    for par in paragrafos:
        atual = ""
        for palavra in par.split():
            teste = f"{atual} {palavra}".strip()
            if medir(teste) <= largura:
                atual = teste
            else:
                linhas.append(atual)
                atual = palavra
        if atual:
            linhas.append(atual)
        linhas.append("")
    return linhas[:-1] if linhas else linhas


def renderizar_pagina(linhas, caminho_fonte, pt):
    """Desenha as linhas em A4 a 200 dpi; devolve (imagem, linhas realmente desenhadas)."""
    w, h = A4_PX
    margem = round(0.9 * DPI)
    px = round(pt * DPI / 72)
    fonte = ImageFont.truetype(caminho_fonte, px)
    entre = round(px * 1.4)
    img = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(img)
    y, usadas = margem, []
    for ln in linhas:
        if y + px > h - margem:
            break
        if ln:
            d.text((margem, y), ln, font=fonte, fill=0)
        usadas.append(ln)
        y += entre
    return img, usadas


def largura_util_px(caminho_fonte, pt):
    return A4_PX[0] - 2 * round(0.9 * DPI), ImageFont.truetype(caminho_fonte, round(pt * DPI / 72))


def perfil_ruido(img, rng):
    a = np.asarray(img, dtype=np.float32)
    ang = rng.uniform(-1.5, 1.5)
    im = Image.fromarray(a.astype(np.uint8)).rotate(ang, resample=Image.BICUBIC, fillcolor=255)
    a = np.asarray(im, dtype=np.float32)
    gx = np.linspace(0, 1, a.shape[1])[None, :] * rng.uniform(-18, 18)  # gradiente de iluminacao
    a = a + gx + np.random.default_rng(rng.randint(0, 2**31)).normal(0, 12, a.shape)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def perfil_baixa(img, rng):
    return img.filter(ImageFilter.GaussianBlur(1.2))


def salvar_perfis(base, rng, pasta, pid):
    """Salva PNG e JPEG de cada perfil. Em 'baixa' o PNG e o JPEG q=25 decodificado (mesmos pixels)."""
    out = {}
    limpo = base
    ruido = perfil_ruido(base, rng)
    baixa_src = perfil_baixa(perfil_ruido(base, rng), rng)
    for perfil, im in (("limpo", limpo), ("ruido", ruido), ("baixa", baixa_src)):
        q = 25 if perfil == "baixa" else 90
        jpg = pasta / f"{pid}_{perfil}.jpg"
        im.save(jpg, quality=q)
        png = pasta / f"{pid}_{perfil}.png"
        (Image.open(jpg).convert("L") if perfil == "baixa" else im).save(png)
        out[perfil] = {"png": png.name, "jpg": jpg.name}
    return out


def pdf_digital(paginas, caminho, rng):
    """paginas: lista de paragrafos por pagina. Texto Helvetica com camada de texto; devolve referencias."""
    doc = fitz.open()
    refs, tamanhos = [], []
    for i, pars in enumerate(paginas):
        pt = (9, 10.5, 12)[i % 3]
        pg = doc.new_page(width=595, height=842)
        larg = 595 - 2 * 56
        linhas = quebrar_linhas(pars, larg, lambda s: fitz.get_text_length(s, "helv", pt))
        y, usadas = 56 + pt, []
        for ln in linhas:
            if y > 842 - 56:
                break
            if ln:
                pg.insert_text((56, y), ln, fontname="helv", fontsize=pt)
            usadas.append(ln)
            y += pt * 1.4
        refs.append("\n".join(usadas))
        tamanhos.append(pt)
    doc.save(caminho)
    return refs, tamanhos


def pdf_de_imagens(jpgs, caminho, qualidade_dpi=DPI):
    doc = fitz.open()
    for j in jpgs:
        pg = doc.new_page(width=595, height=842)
        pg.insert_image(pg.rect, filename=str(j))
    doc.save(caminho)


def pdf_misto(pars_digitais, jpgs_escaneados, caminho):
    """Alterna paginas digitais e escaneadas. Devolve (tipos, referencias das digitais)."""
    doc = fitz.open()
    tipos, refs = [], []
    pt = 11
    for i in range(len(pars_digitais) + len(jpgs_escaneados)):
        pg = doc.new_page(width=595, height=842)
        if i % 2 == 0:
            pars = pars_digitais[i // 2]
            linhas = quebrar_linhas(pars, 595 - 112, lambda s: fitz.get_text_length(s, "helv", pt))
            y, usadas = 56 + pt, []
            for ln in linhas:
                if y > 842 - 56:
                    break
                if ln:
                    pg.insert_text((56, y), ln, fontname="helv", fontsize=pt)
                usadas.append(ln)
                y += pt * 1.4
            tipos.append("digital")
            refs.append("\n".join(usadas))
        else:
            pg.insert_image(pg.rect, filename=str(jpgs_escaneados[i // 2]))
            tipos.append("escaneada")
            refs.append(None)
    doc.save(caminho)
    return tipos, refs


def preparar_carga(saida: Path):
    """Pasta pequena para o gerador de carga em TypeScript: 1 PNG, 1 JPEG, 1 PDF digital de 24 paginas e 1 PDF escaneado de 3."""
    import shutil
    c = saida / "carga"
    c.mkdir(exist_ok=True)
    for n, src in (("a_pagina.png", "paginas/p01_ruido.png"), ("b_pagina.jpg", "paginas/p02_ruido.jpg"), ("c_digital_24p.pdf", "pdf/digital.pdf")):
        shutil.copy(saida / src, c / n)
    doc = fitz.open(saida / "pdf" / "escaneado.pdf")
    doc.select([0, 1, 2])
    doc.save(c / "d_escaneado_3p.pdf")


def gerar(saida: Path):
    saida.mkdir(parents=True, exist_ok=True)
    (saida / "paginas").mkdir(exist_ok=True)
    (saida / "pdf").mkdir(exist_ok=True)
    rng = random.Random(SEMENTE)
    nomes_fontes = list(FONTES)
    man = {"semente": SEMENTE, "dpi": DPI, "a4_px": A4_PX, "paginas": [], "pdfs": {}}
    pars_por_pagina = []
    for i in range(N_PAGINAS):
        lingua = "en" if i % 2 == 0 else "pt"
        fonte = nomes_fontes[(i // 2) % len(nomes_fontes)]
        pt = 11
        alvo = 5200
        pars = textos.montar_texto_pagina(rng, lingua, alvo)
        larg, fnt = largura_util_px(FONTES[fonte], pt)
        linhas = quebrar_linhas(pars, larg, lambda s: fnt.getlength(s))
        base, usadas = renderizar_pagina(linhas, FONTES[fonte], pt)
        # paragrafos efetivamente desenhados (para o PDF digital reaproveitar o mesmo texto)
        pars_por_pagina.append(pars)
        pid = f"p{i:02d}"
        arqs = salvar_perfis(base, rng, saida / "paginas", pid)
        ref = "\n".join(usadas)
        man["paginas"].append({"id": pid, "lingua": lingua, "fonte": fonte, "pt": pt, "ref": ref, "arquivos": arqs,
                               "n_chars": len(ref), "n_palavras": len(ref.split())})
    # PDFs
    refs_d, tam = pdf_digital(pars_por_pagina, saida / "pdf" / "digital.pdf", rng)
    man["pdfs"]["digital"] = {"arquivo": "pdf/digital.pdf", "refs": refs_d, "pt_por_pagina": tam}
    esc = [saida / "paginas" / f"p{i:02d}_ruido.jpg" for i in range(N_PAGINAS)]
    pdf_de_imagens(esc, saida / "pdf" / "escaneado.pdf")
    man["pdfs"]["escaneado"] = {"arquivo": "pdf/escaneado.pdf", "refs": [p["ref"] for p in man["paginas"]]}
    metade = N_PAGINAS // 2
    tipos, refs_m = pdf_misto(pars_por_pagina[:metade], esc[metade:], saida / "pdf" / "misto.pdf")
    refs_full = []
    k_esc = metade
    for i, t in enumerate(tipos):
        if t == "digital":
            refs_full.append(refs_m[i])
        else:
            refs_full.append(man["paginas"][k_esc]["ref"])
            k_esc += 1
    man["pdfs"]["misto"] = {"arquivo": "pdf/misto.pdf", "tipos": tipos, "refs": refs_full}
    (saida / "manifesto.json").write_text(json.dumps(man, ensure_ascii=False))
    preparar_carga(saida)
    return man


if __name__ == "__main__":
    pasta = Path(sys.argv[1] if len(sys.argv) > 1 else "dados")
    m = gerar(pasta)
    print(len(m["paginas"]), "paginas;", sum(p["n_palavras"] for p in m["paginas"]), "palavras de referencia")
