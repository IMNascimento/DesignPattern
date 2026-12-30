# 04. Pipes and filters

Código do artigo "Pipes and filters: geradores, listas e laço fundido, o que cada fronteira custa e quando paralelizar".
Pipeline de pedidos com geradores, listas e laço fundido, registro inválido com fila de rejeitados, custo por filtro, memória, paralelização com multiprocessing e comparação com grep, em Python e TypeScript.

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
