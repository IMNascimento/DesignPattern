# 05. DDD sem cerimônia

Código do artigo "DDD sem cerimônia: agregado, concorrência otimista, contextos e quando a modelagem rica é excesso".
Agregado de pedido com invariantes, repositório com e sem bloqueio otimista (atualização perdida), alternativa sem agregado, custo do agregado grande e camada anticorrupção entre contextos, em Python (SQLite) e TypeScript.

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
