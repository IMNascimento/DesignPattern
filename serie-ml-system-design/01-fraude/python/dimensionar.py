"""Dimensionamento do serviço de pontuação de fraude em servidores físicos, a partir do desempenho.json.
Método (igual nos três artigos): S = ceil(P / (T_servidor x u)) + 1, com P = A x k.
T_servidor é MEDIDO nesta máquina (servidor de referência); u, k e o +1 são parâmetros declarados do cenário."""
import json
import math

U = (0.5, 0.7, 0.9)
K = (1, 2, 4)


def servidores(carga_media: float, k: float, t_servidor: float, u: float, n_mais_1: int = 1) -> int:
    return math.ceil(carga_media * k / (t_servidor * u)) + n_mais_1


def tabela(t_servidor: float, cargas=(100, 1_000, 10_000, 50_000)):
    return {str(a): {f"k{k}": {f"u{int(u * 100)}": servidores(a, k, t_servidor, u) for u in U} for k in K} for a in cargas}


def referencia():
    """Vazão por servidor de referência, tirada das medições: HTTP mínimo (melhor número de workers) e modelo em lote (16 processos, lote 100)."""
    http = json.load(open("desempenho2_http.json"))["http"]
    melhor = max(http.items(), key=lambda kv: kv[1]["rps_total"])
    lote = json.load(open("desempenho.json"))["escala_de_processos_linhas_por_s"]["lote_100"]["16"]
    return {"http_workers": int(melhor[0]), "http_tx_por_s": melhor[1]["rps_total"], "lote_tx_por_s": lote}


if __name__ == "__main__":
    ref = referencia()
    print(json.dumps(ref, indent=1))
    out = {"referencia": ref, "http": tabela(ref["http_tx_por_s"], (100, 1_000, 10_000, 50_000, 100_000)), "lote": tabela(ref["lote_tx_por_s"], (1_000_000, 10_000_000, 100_000_000))}
    json.dump(out, open("dimensionamento.json", "w"), indent=1)
    print(json.dumps(out["http"], indent=0)[:1500])
