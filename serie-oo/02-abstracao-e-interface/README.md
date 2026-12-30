# 02. Abstração e interface

Código do artigo "Abstração e interface: o contrato que você promete, o que vaza e quanto cada camada custa".
Um gateway de pagamento (ABC, Protocol, duck typing) e um repositório de pedidos (vazamento de erro e de custo) em Python e TypeScript.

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
