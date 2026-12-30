# 01. ML system design: detecção de fraude

Código do artigo "ML system design na prática: detecção de fraude em cartão, medida do dado ao servidor físico".
Conjunto público de cartões (284.807 transações, 492 fraudes), divisão por tempo, regressão logística, LightGBM e XGBoost com intervalos de confiança, decisão por custo, calibração, cascata de dois estágios, atraso de rótulo, deriva (PSI), latência por transação, lote, escala por processos, servidor HTTP com gerador de carga em TypeScript e a conta de servidores. Testes e scripts de medição.

## Python (3.12)

```bash
cd python
python3 -m venv .venv && . .venv/bin/activate
pip install numpy pandas scipy scikit-learn lightgbm xgboost psutil
python testes.py               # dados, métricas, custo, PSI, dimensionamento
python qualidade.py            # qualidade.json
python diagnostico_lgbm.py     # peso de classe no LightGBM
python diagnostico_lgbm2.py    # LightGBM com reg_lambda=10
python desempenho.py           # latência, lote, escala por processos
python desempenho2.py          # treino e HTTP (usa o gerador de carga em TypeScript)
python dimensionar.py          # dimensionamento.json
```

O conjunto de dados é baixado na primeira execução para `~/.cache/mlsd/creditcard.csv` e tem o MD5 conferido.

## TypeScript (Node 22.6 ou mais novo)

```bash
cd typescript
node --experimental-strip-types testes.ts
npx -p typescript@5 tsc -p .     # checagem de tipos (strict)
node --experimental-strip-types carga.ts <url> <conexoes> <segundos>   # gerador de carga
```

Os arquivos `*.json` da pasta `python/` trazem os números citados no artigo (Python 3.12.3, Linux x86_64, notebook compartilhado: o load average de cada medição de tempo está no JSON correspondente).
