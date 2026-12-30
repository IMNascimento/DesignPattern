# 01. Objeto, estado e encapsulamento

Código do artigo "Encapsulamento não é getter e setter: como proteger o estado de um objeto, com o custo medido".
Uma conta de pagamentos em Python e TypeScript: saco de campos, getter e setter, e encapsulamento com invariante.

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
