# 06. Overengineering com números

Código do artigo "Overengineering com números: o mesmo cupom em três níveis de estrutura e o que cada um custou".
O mesmo cupom de desconto em função, tabela de dados e camadas de livro (doze versões ao todo, com três mudanças aplicadas), medindo linhas, arquivos, caminho da chamada, tempo e custo de cada mudança, em Python e TypeScript.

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
