# 01. System design, parte 1: leituras, escritas e arquivos grandes

Código do artigo "Os 7 padrões de system design, parte 1: escalar leituras, escalar escritas e arquivos grandes, cada passo medido".
Índice, conexões, réplica com atraso, cache-aside e single-flight; lote, fila com limite, sharding com chave quente e agregação local; URL assinada, upload em streaming e upload retomável, em Python (SQLite e HTTP em localhost) e TypeScript.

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
