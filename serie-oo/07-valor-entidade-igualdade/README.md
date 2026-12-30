# 07. Valor, entidade e igualdade

Código do artigo "Valor, entidade e igualdade: eq, hash, imutabilidade e o custo de cada escolha".
Money (valor) e Order (entidade) em Python e TypeScript: eq e hash, quatro violações da regra, imutabilidade e custo.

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
