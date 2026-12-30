# 03. Associação, agregação e composição

Código do artigo "Associação, agregação e composição: quem é dono de quem, e o que isso muda na memória".
Pedidos, itens, clientes e segmentos em Python e TypeScript: ciclo de vida, lista compartilhada e referência de volta forte contra fraca.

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
