# 02. System design: carga, concorrência e coordenação

Código do artigo "Como um sistema aguenta carga e coordena trabalho concorrente: rate limit, balanceamento, circuit breaker, filas, tempo real, contenção e idempotência, tudo medido".
Rate limiting (token bucket e janelas), balanceamento (round robin, menos conexões, hash), timeout, retry com recuo e circuit breaker, backpressure, fila de jobs com visibility timeout, polling, long polling e SSE, cinco estratégias contra a venda em excesso, chave de idempotência e workflow durável, em Python e TypeScript.

## Python (3.12)

```bash
cd python
python3 testes.py     # testes de comportamento
python3 medir.py      # medições; gera resultados.json
```

## TypeScript (Node 22.6 ou mais novo)

```bash
cd typescript
node --experimental-strip-types testes.ts
npx -p typescript@5 tsc -p .     # checagem de tipos (strict)
```

`resultados.json` traz os números citados no artigo (Python 3.12.3, Linux x86_64, máquina ociosa).
