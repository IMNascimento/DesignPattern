"""Artigo 1 de ML system design: detecção de fraude em transações de cartão.

Dados: conjunto aberto da ULB (OpenML id 1597): 284.807 transações de dois dias, 492 fraudes (0,172%).
As colunas V1 a V28 são componentes PCA anonimizados; `Time` são os segundos desde a primeira transação;
`Amount` é o valor. Os modelos são abertos: regressão logística (scikit-learn), LightGBM e XGBoost.
"""
from __future__ import annotations

import os
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_curve, roc_auc_score

CACHE = os.path.expanduser("~/.cache/mlsd/creditcard.csv")
# Espelho público do mesmo conjunto (o original da ULB está no Kaggle, que exige login).
URL = "https://storage.googleapis.com/download.tensorflow.org/data/creditcard.csv"
MD5 = "e90efcb83d69faf99fcab8b0255024de"   # do arquivo que usei: 284.807 linhas, 492 fraudes
FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]


def load() -> pd.DataFrame:
    """Baixa o conjunto (uma vez), confere o md5 e ordena por tempo."""
    if not os.path.exists(CACHE):
        import hashlib, urllib.request
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        urllib.request.urlretrieve(URL, CACHE)
        if hashlib.md5(open(CACHE, "rb").read()).hexdigest() != MD5:
            raise RuntimeError("md5 diferente do arquivo usado nas medições do artigo")
    return pd.read_csv(CACHE).sort_values("Time", kind="stable").reset_index(drop=True)


def time_split(df: pd.DataFrame, train_frac: float = 0.7, valid_frac: float = 0.15):
    """Treino no começo, validação no meio e teste no fim: nunca se treina com o futuro."""
    n = len(df)
    a, b = int(n * train_frac), int(n * (train_frac + valid_frac))
    return df.iloc[:a], df.iloc[a:b], df.iloc[b:]


def recall_at_precision(y, score, min_precision: float = 0.9) -> float:
    p, r, _ = precision_recall_curve(y, score)
    ok = p >= min_precision
    return float(r[ok].max()) if ok.any() else 0.0


def metrics(y, score) -> dict:
    return {"pr_auc": float(average_precision_score(y, score)), "roc_auc": float(roc_auc_score(y, score)),
            "recall_com_precisao_90": recall_at_precision(y, score), "brier": float(brier_score_loss(y, np.clip(score, 0, 1)))}


def cost_curve(y, score, amount, review_cost: float):
    """Custo total por limiar: fraude que passa custa o valor da transação; cada transação sinalizada custa `review_cost`
    (revisão manual ou fricção); fraude sinalizada é evitada. Devolve (limiares, custos)."""
    order = np.argsort(-score)
    s, yy, aa = score[order], y[order], amount[order]
    flagged_cost = review_cost * np.arange(1, len(s) + 1)
    missed = np.sum(aa * yy) - np.cumsum(aa * yy)
    return s, flagged_cost + missed


def best_threshold(y, score, amount, review_cost: float) -> dict:
    s, c = cost_curve(y, score, amount, review_cost)
    base = float(np.sum(amount * y))               # custo de não ter modelo: toda fraude passa
    i = int(np.argmin(c))
    cost_all = review_cost * len(s)                # custo de revisar tudo
    best = float(min(c[i], base))
    return {"limiar": float(s[i]) if c[i] < base else 1.0, "custo_com_modelo": best, "custo_sem_modelo": base,
            "custo_revisando_tudo": cost_all, "sinalizadas": int(i + 1) if c[i] < base else 0,
            "reducao_pct": 100 * (1 - best / base)}


# ---- modelos ---------------------------------------------------------------------------------------------------------------------------
def make_lr():
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    return make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))


def make_lgbm(n_jobs: int = 2, **kw):
    import lightgbm as lgb
    p = dict(n_estimators=300, learning_rate=0.05, num_leaves=31, n_jobs=n_jobs, verbose=-1, random_state=7)
    p.update(kw)
    return lgb.LGBMClassifier(**p)


def make_xgb(n_jobs: int = 2, **kw):
    import xgboost as xgb
    p = dict(n_estimators=300, learning_rate=0.05, max_depth=6, tree_method="hist", n_jobs=n_jobs, random_state=7)
    p.update(kw)
    return xgb.XGBClassifier(**p)


def Xy(d: pd.DataFrame):
    return d[FEATURES].to_numpy(dtype=np.float64), d["Class"].to_numpy()


def bootstrap_ci(y, score, fn, n: int = 1000, seed: int = 11):
    """Intervalo de 95% por reamostragem (o teste tem poucas fraudes, então o número solto engana)."""
    rnd = np.random.default_rng(seed)
    vals = []
    idx = np.arange(len(y))
    for _ in range(n):
        s = rnd.choice(idx, size=len(idx), replace=True)
        if y[s].sum() == 0:
            continue
        vals.append(fn(y[s], score[s]))
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def psi(expected: np.ndarray, actual: np.ndarray, bins: int = 10) -> float:
    """Population Stability Index entre duas amostras de uma feature (cortes pelos quantis da primeira)."""
    cuts = np.unique(np.quantile(expected, np.linspace(0, 1, bins + 1)[1:-1]))
    e = np.bincount(np.searchsorted(cuts, expected), minlength=len(cuts) + 1) / len(expected)
    a = np.bincount(np.searchsorted(cuts, actual), minlength=len(cuts) + 1) / len(actual)
    e, a = np.clip(e, 1e-6, None), np.clip(a, 1e-6, None)
    return float(np.sum((a - e) * np.log(a / e)))
