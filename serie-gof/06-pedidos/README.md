# 06. O pedido vira objeto: Chain of Responsibility, Command e Memento

Código do artigo "O pedido vira um objeto: Chain of Responsibility, Command e Memento, com custo de tempo e de memória".
A cadeia usa requisições HTTP simuladas; Command e Memento usam um editor de linhas, em Python e TypeScript.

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
