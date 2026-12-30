# 06. Acoplamento e coesão

Código do artigo "Acoplamento e coesão com números: Lei de Demeter, Tell Don't Ask, injeção de dependência e o que SOLID pede".
Métrica LCOM4 sobre o AST, mudança de modelo que quebra consumidores, Tell Don't Ask e injeção de dependência, em Python e TypeScript.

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
