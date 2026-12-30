"""Metricas de OCR e ordenacao de leitura.

Normalizacao declarada (igual para referencia e hipotese): Unicode NFC, quebras de linha e espacos repetidos
viram um espaco, sem tirar maiusculas nem pontuacao. CER e WER sao de corpus (soma das edicoes sobre soma dos
caracteres ou palavras de referencia), via jiwer.
"""
import re
import unicodedata

import jiwer


def normalizar(s: str) -> str:
    s = unicodedata.normalize("NFC", s)
    return re.sub(r"\s+", " ", s).strip()


def cer_wer(refs, hips):
    """CER e WER de corpus. Hipotese vazia conta como todos os caracteres deletados."""
    r = [normalizar(x) for x in refs]
    h = [normalizar(x) for x in hips]
    if not r or all(x == "" for x in r):
        raise ValueError("referencia vazia")
    return jiwer.cer(r, h), jiwer.wer(r, h)


def ordenar_leitura(caixas):
    """caixas: lista de (x0, y0, x1, y1, texto). Agrupa em linhas pela altura do centro e ordena da esquerda para a direita.

    Devolve o texto com uma linha de saida por linha da pagina. Tolerancia: metade da mediana das alturas.
    """
    if not caixas:
        return ""
    alturas = sorted(max(1.0, c[3] - c[1]) for c in caixas)
    tol = 0.5 * alturas[len(alturas) // 2]
    itens = sorted(caixas, key=lambda c: (c[1] + c[3]) / 2)
    linhas, centros = [], []
    for c in itens:
        cy = (c[1] + c[3]) / 2
        if linhas and abs(cy - centros[-1]) <= tol:
            linhas[-1].append(c)
            centros[-1] = (centros[-1] * (len(linhas[-1]) - 1) + cy) / len(linhas[-1])
        else:
            linhas.append([c])
            centros.append(cy)
    return "\n".join(" ".join(c[4] for c in sorted(l, key=lambda c: c[0])) for l in linhas)
