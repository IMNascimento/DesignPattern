# 09. Linguagens em árvore: Visitor e Interpreter

Código do artigo "Ler e operar uma linguagem em árvore: Interpreter e Visitor, medidos contra match, singledispatch e código compilado".
Os dois padrões usam uma gramática de expressões aritméticas (parser, avaliação, impressão e simplificação), em Python e TypeScript.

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
