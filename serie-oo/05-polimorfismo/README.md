# 05. Polimorfismo

Código do artigo "Polimorfismo de verdade: subtipo, paramétrico e ad hoc, o princípio de Liskov e o custo do despacho".
Notificações em Python e TypeScript: subtipo com teste de contrato e violações de Liskov, genéricos, polimorfismo ad hoc e custo do despacho.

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
