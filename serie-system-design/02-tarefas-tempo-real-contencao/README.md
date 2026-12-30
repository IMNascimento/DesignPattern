# 02. System design, parte 2: tarefas longas, tempo real, contenção e workflow

Código do artigo "Os 7 padrões de system design, parte 2: tarefas longas, tempo real, contenção e processos de vários passos, cada passo medido".
Fila de jobs com visibility timeout, recuo e fila de mortos; polling, long polling e SSE em servidor HTTP real; pub/sub entre servidores; cinco estratégias contra a venda em excesso com threads e SQLite; e um workflow durável com retomada, em Python e TypeScript.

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
