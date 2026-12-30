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


if __name__ == "__main__":
    d = json.load(open("desempenho.json"))
    h = d["http_http_server_minimo"]
    melhor = max(h.values(), key=lambda r: r["rps"])
    print("melhor HTTP medido (transações/s por servidor de referência):", round(melhor["rps"]))
    print(json.dumps(tabela(melhor["rps"]), indent=1))
