# 08. Estruturas em árvore: Composite e Iterator

Código do artigo "Percorrer uma árvore por inteiro: Composite e Iterator, e o gerador recursivo que fica 23 vezes mais lento".
Os dois padrões usam uma árvore de arquivos e pastas, em Python e TypeScript.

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
