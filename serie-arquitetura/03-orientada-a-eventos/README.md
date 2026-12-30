# 03. Arquitetura orientada a eventos

Código do artigo "Arquitetura orientada a eventos: a escrita dupla, o outbox e o consumidor que precisa aguentar repetição".
Escrita dupla, outbox com relay, entrega ao menos uma vez, consumidor idempotente, mensagem venenosa com DLQ, eventos fora de ordem e sinais do Django, em Python (SQLite e broker em memória) e TypeScript.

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
