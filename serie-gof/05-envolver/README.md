# 05. Envolver um objeto: Decorator e Proxy

Código do artigo "Envolver um objeto por fora: Decorator e Proxy, com o preço de cada camada".
Os dois padrões usam o mesmo domínio (um repositório de usuários) em Python e TypeScript.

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
