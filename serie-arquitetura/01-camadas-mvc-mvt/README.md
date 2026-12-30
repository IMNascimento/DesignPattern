# 01. Camadas, MVC e MVT

Código do artigo "Camadas, MVC e MVT: o que o Django faz de verdade, quanto cada camada custa e quando ela é excesso".
Uma tela de pedidos em quatro desenhos no Django 6.1.4 (view ingênua, view otimizada, camadas e modelo gordo), custo de middleware e versão em TypeScript sem framework. Precisa de `pip install Django==6.1.4`.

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
