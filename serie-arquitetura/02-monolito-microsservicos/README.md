# 02. Monólito e microsserviços

Código do artigo "Monólito, monólito modular e microsserviços: o que acontece quando o segundo serviço recusa ou cai depois de o primeiro já ter agido".
Checkout em SQLite com uma transação contra serviços HTTP reais em localhost com falha injetada (recusa, queda antes, queda depois de agir, lentidão), retry com e sem idempotência, saga e reconciliação, em Python e TypeScript.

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
