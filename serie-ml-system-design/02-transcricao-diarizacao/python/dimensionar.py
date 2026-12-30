"""Dimensionamento em servidores de referência (a máquina medida), pelo método do DIMENSIONAMENTO.md.

Fórmulas (todas explícitas):
  carga média A (horas de áudio por hora de relógio);  pico P = A * k
  capacidade útil C = T_servidor * u        (T_servidor MEDIDO; u é SUPOSIÇÃO de utilização alvo)
  servidores S = ceil(P / C) + 1            (o +1 é a redundância N+1, decisão de projeto)
  backlog: tempo = volume / (T_servidor * u * S)
Os cenários (volume por dia, tamanho do arquivo, 24 h de operação, fatores de pico) são SUPOSIÇÕES de
cenário, não dados. Escalar além de 1 servidor é EXTRAPOLAÇÃO linear que não foi medida.
"""
from __future__ import annotations

import json
import math

from comum import RESULTADOS

FATORES_PICO = (1, 2, 4)
UTILIZACOES = (0.5, 0.7, 0.9)
U_BASE = 0.7
MIN_ARQUIVO_PADRAO = 5.0  # suposição: arquivo médio de 5 minutos

# cenários: nome -> (A em horas de áudio por hora de relógio, descrição)
def cenarios(min_arquivo: float = MIN_ARQUIVO_PADRAO) -> dict[str, dict]:
    h_arq = min_arquivo / 60
    return {
        "100 h de áudio por dia": {"A": 100 / 24, "arquivos_por_hora": 100 / 24 / h_arq},
        "1.000 h de áudio por dia": {"A": 1000 / 24, "arquivos_por_hora": 1000 / 24 / h_arq},
        "10.000 h de áudio por dia": {"A": 10000 / 24, "arquivos_por_hora": 10000 / 24 / h_arq},
        "1.000 arquivos de 5 min por hora": {"A": 1000 * 5 / 60, "arquivos_por_hora": 1000.0},
        "10.000 arquivos de 5 min por hora": {"A": 10000 * 5 / 60, "arquivos_por_hora": 10000.0},
    }


def carga_pico(a: float, k: float) -> float:
    """P = A * k."""
    return a * k


def capacidade_util(t_servidor: float, u: float) -> float:
    """C = T_servidor * u."""
    if not 0 < u <= 1:
        raise ValueError("u deve estar em (0, 1]")
    return t_servidor * u


def servidores(pico: float, t_servidor: float, u: float, redundancia: int = 1) -> int:
    """S = ceil(P / C) + N+1."""
    if t_servidor <= 0:
        raise ValueError("T_servidor deve ser positivo")
    return math.ceil(pico / capacidade_util(t_servidor, u)) + redundancia


def tempo_backlog_h(volume_h_audio: float, t_servidor: float, u: float, s: int) -> float:
    """Horas de relógio para esvaziar um volume (h de áudio) com S servidores."""
    return volume_h_audio / (t_servidor * u * s)


def workers_por_servidor(ram_gb: float, rss_gb: float, vram_gb: float, vram_worker_gb: float, nucleos: int) -> int:
    """min(RAM / RSS_worker, VRAM / VRAM_worker, núcleos)."""
    return int(min(ram_gb // rss_gb, vram_gb // vram_worker_gb, nucleos))


def tabela(t_servidor: float, min_arquivo: float = MIN_ARQUIVO_PADRAO) -> list[dict]:
    """Uma linha por cenário x k x u."""
    linhas = []
    for nome, c in cenarios(min_arquivo).items():
        for k in FATORES_PICO:
            p = carga_pico(c["A"], k)
            for u in UTILIZACOES:
                linhas.append({"cenario": nome, "A": c["A"], "k": k, "P": p, "u": u, "C": capacidade_util(t_servidor, u),
                               "S": servidores(p, t_servidor, u)})
    return linhas


def calcular(res: dict) -> dict:
    """Tabelas por capacidade medida (chave de ``resultados['capacidade']``) e o desenho em dois grupos de servidores."""
    cap = res["capacidade"]
    out = {"suposicoes": {"u_base": U_BASE, "fatores_pico": list(FATORES_PICO), "utilizacoes": list(UTILIZACOES),
                          "min_arquivo": MIN_ARQUIVO_PADRAO, "operacao_h_por_dia": 24, "redundancia": "N+1"},
           "cenarios": {n: c for n, c in cenarios().items()}, "por_capacidade": {}}
    for nome, c in cap.items():
        out["por_capacidade"][nome] = {"T_servidor": c["horas_audio_por_hora"], "tabela": tabela(c["horas_audio_por_hora"])}
    if "pipeline_completo" in cap:  # backlog: quanto leva para esvaziar um acervo (suposição: u = 0,7)
        t = cap["pipeline_completo"]["horas_audio_por_hora"]
        out["backlog_u070"] = [{"volume_h_audio": v, "servidores": s, "horas_relogio": tempo_backlog_h(v, t, U_BASE, s)}
                               for v in (1000, 10000, 100000) for s in (1, 4, 10)]
    if "so_asr_gpu" in cap and "so_diar_cpu" in cap:  # dois grupos: servidores com GPU para ASR e servidores só de CPU para diarização
        ta, td = cap["so_asr_gpu"]["horas_audio_por_hora"], cap["so_diar_cpu"]["horas_audio_por_hora"]
        th = cap["pipeline_completo"]["horas_audio_por_hora"]
        g = []
        for nome, c in cenarios().items():
            for k in FATORES_PICO:
                p = carga_pico(c["A"], k)
                g.append({"cenario": nome, "k": k, "P": p, "S_asr": servidores(p, ta, U_BASE), "S_diar": servidores(p, td, U_BASE),
                          "S_homogeneo": servidores(p, th, U_BASE)})
        out["dois_grupos_u070"] = g
    return out


def main():
    r = json.loads(RESULTADOS.read_text())
    res = calcular(r)
    for nome, d in res["por_capacidade"].items():
        t = d["T_servidor"]
        print(f"\n=== {nome}: T_servidor = {t:.1f} h de áudio por hora (medido) ===")
        print("cenário | A (h/h) | k | P | S(u=0,5) | S(u=0,7) | S(u=0,9)")
        por = {}
        for l in d["tabela"]:
            por.setdefault((l["cenario"], l["k"]), {})[l["u"]] = l
        for (cen, k), us in por.items():
            print(f"{cen} | {us[0.7]['A']:.1f} | {k} | {us[0.7]['P']:.1f} | {us[0.5]['S']} | {us[0.7]['S']} | {us[0.9]['S']}")
    if "backlog_u070" in res:
        print("\n=== backlog (pipeline completo, u = 0,7) ===")
        for l in res["backlog_u070"]:
            print(f"{l['volume_h_audio']:,} h de áudio com {l['servidores']} servidores: {l['horas_relogio']:.1f} h de relógio ({l['horas_relogio'] / 24:.1f} dias)")
    if "dois_grupos_u070" in res:
        print("\n=== dois grupos (u = 0,7): servidores com GPU para ASR + servidores de CPU para diarização ===")
        for l in res["dois_grupos_u070"]:
            print(f"{l['cenario']} | k={l['k']} | P={l['P']:.1f} | ASR (GPU) {l['S_asr']} + diarização (CPU) {l['S_diar']} = {l['S_asr'] + l['S_diar']} | todos iguais: {l['S_homogeneo']}")


if __name__ == "__main__":
    main()
