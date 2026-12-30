"""Dimensionamento em servidores de referencia, pelo metodo de DIMENSIONAMENTO.md.

    carga media A (paginas/s); pico P = A * k; capacidade util C = T * u; servidores S = ceil(P / C) + 1.
Com mistura de tipos (digital e escaneado) cada tipo tem sua vazao medida e o trabalho soma: rho = sum(P_i / T_i)
(servidores inteiros ocupados a 100%), e S = ceil(rho / u) + 1. Com um unico tipo isso e a formula acima.
Le resultados.json (chaves 'dimensionamento.T_digital_pag_s' e 'dimensionamento.T_ocr_pag_s').
Uso: python dimensionar.py [resultados.json]
"""
import json
import math
import sys
from pathlib import Path

CENARIOS = {  # paginas por segundo (media)
    "10 pag/s": 10.0,
    "100 pag/s": 100.0,
    "1.000 pag/s": 1000.0,
    "1 milhao de paginas por dia": 1_000_000 / 86400,
    "lote de 10 milhoes em 24 h": 10_000_000 / 86400,
}
PICOS = (1, 2, 4)
UTILIZACOES = (0.5, 0.7, 0.9)
MISTURAS = {"so escaneadas": 0.0, "30% digitais": 0.3, "70% digitais": 0.7, "so digitais": 1.0}  # suposicoes do cenario


def servidores(a: float, k: float, u: float, t_dig: float, t_ocr: float, frac_digital: float, redundancia: int = 1) -> int:
    """S = ceil(rho / u) + N+1, com rho = soma(P_i / T_i)."""
    if min(t_dig, t_ocr) <= 0 or not 0 < u <= 1 or k < 1 or not 0 <= frac_digital <= 1:
        raise ValueError("parametro invalido")
    p = a * k
    rho = p * frac_digital / t_dig + p * (1 - frac_digital) / t_ocr
    return math.ceil(rho / u - 1e-9) + redundancia


def tempo_backlog(volume: float, t: float, u: float, s: int) -> float:
    """Segundos para esvaziar um backlog: volume / (T * u * S)."""
    return volume / (t * u * s)


def paginas_no_prazo(prazo_s: float, t: float, u: float, s: int) -> float:
    return prazo_s * t * u * s


def workers_por_servidor(ram_mb: float, rss_mb: float, vram_mb: float, vram_worker_mb: float, nucleos: int) -> int:
    """min(RAM / RSS_worker, VRAM / VRAM_worker, nucleos); sem GPU use vram_worker_mb = 0."""
    lim = [int(ram_mb // rss_mb), nucleos]
    if vram_worker_mb > 0:
        lim.append(int(vram_mb // vram_worker_mb))
    return min(lim)


def tabela(t_dig: float, t_ocr: float):
    linhas = []
    for nome, a in CENARIOS.items():
        for mix, f in MISTURAS.items():
            for k in PICOS:
                linhas.append({"cenario": nome, "A_pag_s": a, "mistura": mix, "k": k,
                               "S": {u: servidores(a, k, u, t_dig, t_ocr, f) for u in UTILIZACOES}})
    return linhas


def main(caminho):
    r = json.loads(Path(caminho).read_text())["dimensionamento"]
    td, to = r["T_digital_pag_s"], r["T_ocr_pag_s"]
    print(f"T digital = {td:.1f} pag/s, T OCR = {to:.2f} pag/s por servidor de referencia (medidos)")
    print(f"{'cenario':32} {'mistura':14} {'k':>2} " + " ".join(f"u={u}".rjust(6) for u in UTILIZACOES))
    for l in tabela(td, to):
        print(f"{l['cenario']:32} {l['mistura']:14} {l['k']:>2} " + " ".join(str(l['S'][u]).rjust(6) for u in UTILIZACOES))
    a = CENARIOS["lote de 10 milhoes em 24 h"] * 86400
    for s in (1, 2, 5, 10):
        print(f"10 milhoes de paginas escaneadas, {s} servidores, u=0,7: {tempo_backlog(a, to, 0.7, s) / 3600:.1f} h")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "resultados.json")
