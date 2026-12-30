"""Por que o LightGBM com scale_pos_weight colapsa neste conjunto? Varre hiperparâmetros um de cada vez (split por tempo, validação -> PR-AUC)."""
import json, warnings
import lightgbm as lgb
import fraude as F
from sklearn.metrics import average_precision_score as ap
warnings.filterwarnings("ignore")
df = F.load(); tr, va, te = F.time_split(df); Xtr, ytr = F.Xy(tr); Xva, yva = F.Xy(va); Xte, yte = F.Xy(te)
base = dict(n_estimators=300, learning_rate=0.05, num_leaves=31, random_state=7, n_jobs=2, verbose=-1)
def run(**kw):
    m = lgb.LGBMClassifier(**{**base, **kw}).fit(Xtr, ytr)
    return {"pr_auc_validacao": ap(yva, m.predict_proba(Xva)[:, 1]), "pr_auc_teste": ap(yte, m.predict_proba(Xte)[:, 1])}
out = {}
for name, kw in {
    "padrao_peso1": {}, "padrao_peso5": {"scale_pos_weight": 5},
    "peso5_min_child_100": {"scale_pos_weight": 5, "min_child_samples": 100},
    "peso5_min_child_samples_5": {"scale_pos_weight": 5, "min_child_samples": 5},
    "peso5_reg_lambda_10": {"scale_pos_weight": 5, "reg_lambda": 10},
    "peso5_colsample_0_5": {"scale_pos_weight": 5, "colsample_bytree": 0.5},
    "peso5_folhas_7": {"scale_pos_weight": 5, "num_leaves": 7},
    "peso5_100_arvores": {"scale_pos_weight": 5, "n_estimators": 100},
    "peso5_20_arvores": {"scale_pos_weight": 5, "n_estimators": 20},
    "peso1_20_arvores": {"n_estimators": 20},
    "peso1_100_arvores": {"n_estimators": 100},
    "peso1_1000_arvores": {"n_estimators": 1000},
    "peso1_min_child_100": {"min_child_samples": 100},
    "peso1_reg_lambda_10": {"reg_lambda": 10},
    "peso1_colsample_0_5": {"colsample_bytree": 0.5},
}.items():
    out[name] = run(**kw); print(name, {k: round(v, 3) for k, v in out[name].items()}, flush=True)
json.dump(out, open("diagnostico_lgbm.json", "w"), indent=1)
