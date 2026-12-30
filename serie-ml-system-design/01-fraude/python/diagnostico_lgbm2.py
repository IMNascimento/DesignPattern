"""Repete atraso de rótulo e dia1->dia2 com LightGBM de reg_lambda=10 (a correção achada em diagnostico_lgbm.py), com e sem peso de classe,
e a comparação final dos três modelos no teste."""
import json, warnings
import fraude as F
warnings.filterwarnings("ignore")
df = F.load(); tr, va, te = F.time_split(df); Xte, yte = F.Xy(te)
cut = tr["Time"].max()
mk = lambda **kw: F.make_lgbm(reg_lambda=10, **kw)
out = {"atraso_de_rotulo": {}, "peso_da_classe_reg_lambda_10": {}}
for hours in (0, 6, 12, 24):
    d = tr.copy(); d.loc[d["Time"] > cut - hours * 3600, "Class"] = 0
    X, y = F.Xy(d)
    out["atraso_de_rotulo"][f"{hours}h"] = {"fraudes_conhecidas_no_treino": int(y.sum()), **F.metrics(yte, mk().fit(X, y).predict_proba(Xte)[:, 1])}
    print(hours, out["atraso_de_rotulo"][f"{hours}h"]["pr_auc"], flush=True)
Xtr, ytr = F.Xy(tr)
for w in (1, 5, 20, 50):
    out["peso_da_classe_reg_lambda_10"][str(w)] = F.metrics(yte, mk(scale_pos_weight=w).fit(Xtr, ytr).predict_proba(Xte)[:, 1]); print("peso", w, out["peso_da_classe_reg_lambda_10"][str(w)]["pr_auc"], flush=True)
d1, d2 = df[df.Time < 86400], df[df.Time >= 86400]
out["dia1_contra_dia2"] = F.metrics(d2.Class.to_numpy(), mk().fit(*F.Xy(d1)).predict_proba(F.Xy(d2)[0])[:, 1]); print("dia", out["dia1_contra_dia2"]["pr_auc"])
Xa, ya = F.Xy(df)
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import average_precision_score as ap
sc = [ap(ya[v], mk().fit(Xa.iloc[t] if hasattr(Xa, "iloc") else Xa[t], ya[t]).predict_proba(Xa.iloc[v] if hasattr(Xa, "iloc") else Xa[v])[:, 1]) for t, v in StratifiedKFold(5, shuffle=True, random_state=7).split(Xa, ya)]
out["aleatoria_5_dobras"] = {"media": sum(sc) / 5, "dobras": sc}; print("aleatoria", out["aleatoria_5_dobras"]["media"])
json.dump(out, open("diagnostico_lgbm2.json", "w"), indent=1)
