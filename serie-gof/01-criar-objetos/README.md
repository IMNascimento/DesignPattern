# 01. Criar objetos: Factory Method, Abstract Factory e Builder

Código do artigo "Criar objetos: Factory Method, Abstract Factory e Builder, três padrões e três preços".
Os três padrões usam o mesmo domínio (notificações) em Python e TypeScript.

## Python (3.12)

```bash
cd python
python3 testes.py     # testes de comportamento dos três padrões
python3 medir.py      # medições; gera resultados.json
```

`medir.py` usa o SQLAlchemy 2.1.10 se estiver instalado (`pip install sqlalchemy`); sem ele, essa parte é ignorada.

## TypeScript (Node 22.6 ou mais novo)

```bash
cd typescript
node --experimental-strip-types testes.ts
npx -p typescript@5 tsc -p .     # checagem de tipos (strict)
```

`resultados.json` traz os números citados no artigo (Python 3.12.3, Linux x86_64, máquina ociosa).
