# 04. Herança contra composição

Código do artigo "Herança ou composição: a classe base frágil, o dict que ignora seu código e o custo de cada nível".
Classe base frágil, subclasse de dict e de list contra UserDict e composição, e custo da profundidade, em Python e TypeScript.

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
