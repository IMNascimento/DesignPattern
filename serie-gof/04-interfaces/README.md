# 04. Encaixar interfaces: Adapter, Facade e Bridge

Código do artigo "Encaixar interfaces diferentes: Adapter, Facade e Bridge, com o custo e o risco de cada um".
Os três padrões usam o mesmo domínio (pagamentos e pedidos) em Python e TypeScript. Os SDKs de pagamento são simulados.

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
