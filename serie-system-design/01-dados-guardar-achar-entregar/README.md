# 01. Dados: guardar, achar e entregar

Código do artigo "Como um sistema guarda, encontra e entrega dados: índice, cache, partição, Bloom filter, paginação, IDs e arquivos grandes, tudo medido".
IDs (autoincremento, UUIDv4, UUIDv7, snowflake), lote, fila com limite, agregação local, consistent hashing com nós virtuais, chave quente, índice, conexões, paginação por cursor, Bloom filter, cache-aside com single-flight, réplica com atraso, streaming, upload retomável e URL assinada, em Python (SQLite e HTTP em localhost) e TypeScript.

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
