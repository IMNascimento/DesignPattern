"""Experimentos de qualidade do artigo 1 (sem medir tempo). Rode: python qualidade.py  (gera qualidade.json)"""
import json
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

import fraude as F

df = F.load()
tr, va, te = F.time_split(df)
Xtr, ytr = F.Xy(tr); Xva, yva = F.Xy(va); Xte, yte = F.Xy(te)
amount_te = te["Amount"].to_numpy()
out = {"dados": {"transacoes": len(df), "fraudes": int(df.Class.sum()), "taxa_fraude_pct": float(df.Class.mean() * 100),
                 "horas_cobertas": float(df.Time.max() / 3600), "valor_total_fraude": float((df.Amount * df.Class).sum()),
                 "treino": {"n": len(tr), "fraudes": int(ytr.sum())}, "validacao": {"n": len(va), "fraudes": int(yva.sum())}, "teste": {"n": len(te), "fraudes": int(yte.sum())}}}

Xa, ya = F.Xy(df)
# 1) divisão aleatória (5 sementes) contra divisão no tempo, com os dois modelos de árvores
out["aleatoria_contra_tempo"] = {}
for name, mk in (("lightgbm", F.make_lgbm), ("xgboost", F.make_xgb)):
    rand = []
    for seed in range(5):
        Xr_tr, Xr_te, yr_tr, yr_te = train_test_split(Xa, ya, test_size=0.3, stratify=ya, random_state=seed)
        rand.append(F.metrics(yr_te, mk().fit(Xr_tr, yr_tr).predict_proba(Xr_te)[:, 1])["pr_auc"])
    out["aleatoria_contra_tempo"][name] = {"pr_auc_aleatoria_media": float(np.mean(rand)), "pr_auc_aleatoria_desvio": float(np.std(rand)),
                                           "pr_auc_no_tempo": F.metrics(yte, mk().fit(Xtr, ytr).predict_proba(Xte)[:, 1])["pr_auc"]}

# 2) modelos, com intervalo de 95%
scores = {}
models = {"regressao_logistica": F.make_lr(), "lightgbm": F.make_lgbm(), "xgboost": F.make_xgb()}
out["modelos"] = {}
for name, m in models.items():
    m.fit(Xtr, ytr)
    s = m.predict_proba(Xte)[:, 1]
    scores[name] = s
    met = F.metrics(yte, s)
    from sklearn.metrics import average_precision_score
    met["pr_auc_ic95"] = F.bootstrap_ci(yte, s, average_precision_score)
    met["recall_p90_ic95"] = F.bootstrap_ci(yte, s, lambda y, s: F.recall_at_precision(y, s, 0.9))
    out["modelos"][name] = met

# 3) peso da classe rara
out["peso_da_classe_lightgbm"] = {}
for w in (1, 5, 20, 50):
    m = F.make_lgbm(scale_pos_weight=w).fit(Xtr, ytr)
    out["peso_da_classe_lightgbm"][str(w)] = F.metrics(yte, m.predict_proba(Xte)[:, 1])

out["peso_da_classe_xgboost"] = {}
for w in (1, 5, 20, 50):
    m = F.make_xgb(scale_pos_weight=w).fit(Xtr, ytr)
    out["peso_da_classe_xgboost"][str(w)] = F.metrics(yte, m.predict_proba(Xte)[:, 1])

# 4) calibração e custo de negócio (limiar escolhido na validação, aplicado no teste)
lgbm = models["lightgbm"]
s_va, s_te = lgbm.predict_proba(Xva)[:, 1], scores["lightgbm"]
iso = IsotonicRegression(out_of_bounds="clip").fit(s_va, yva)
platt = LogisticRegression().fit(np.log(np.clip(s_va, 1e-6, 1 - 1e-6) / (1 - np.clip(s_va, 1e-6, 1 - 1e-6))).reshape(-1, 1), yva)
lg = lambda s: np.log(np.clip(s, 1e-6, 1 - 1e-6) / (1 - np.clip(s, 1e-6, 1 - 1e-6))).reshape(-1, 1)
out["calibracao_brier"] = {"bruto": F.metrics(yte, s_te)["brier"], "isotonica": float(np.mean((iso.predict(s_te) - yte) ** 2)),
                           "platt": float(np.mean((platt.predict_proba(lg(s_te))[:, 1] - yte) ** 2))}
amount_va = va["Amount"].to_numpy()
out["custo"] = {"valor_fraude_no_teste": float((amount_te * yte).sum())}
for rc in (1, 5, 20, 100):
    thr = F.best_threshold(yva, s_va, amount_va, rc)["limiar"]
    flagged = s_te >= thr
    cost = float(rc * flagged.sum() + (amount_te * yte * (~flagged)).sum())
    base = float((amount_te * yte).sum())
    out["custo"][f"revisao_{rc}"] = {"limiar_da_validacao": thr, "sinalizadas": int(flagged.sum()), "fraudes_pegas": int((flagged & (yte == 1)).sum()),
                                     "custo_com_modelo": cost, "custo_sem_modelo": base, "custo_revisando_tudo": float(rc * len(yte)),
                                     "reducao_pct": 100 * (1 - cost / base)}

# 5) cascata: regressão logística barata, LightGBM só nos casos duvidosos
s1_va, s1_te = models["regressao_logistica"].predict_proba(Xva)[:, 1], scores["regressao_logistica"]
fr_scores = np.sort(s1_va[yva == 1])
t1 = float(fr_scores[int(0.02 * len(fr_scores))])             # o limiar deixa passar 98% das fraudes da validação
fwd = s1_te >= t1
final = np.where(fwd, s_te, 0.0)
out["cascata"] = {"limiar_estagio1": t1, "fracao_enviada_ao_estagio2": float(fwd.mean()),
                  "fraudes_no_teste": int(yte.sum()), "fraudes_enviadas": int((fwd & (yte == 1)).sum()),
                  "pr_auc_cascata": F.metrics(yte, final)["pr_auc"], "pr_auc_so_lightgbm": F.metrics(yte, s_te)["pr_auc"],
                  "recall_p90_cascata": F.recall_at_precision(yte, final, 0.9), "recall_p90_so_lightgbm": F.recall_at_precision(yte, s_te, 0.9)}

# 6) atraso do rótulo (chargeback chega depois): o que ainda não chegou entra no treino como "legítima"
out["atraso_de_rotulo"] = {}
cut = tr["Time"].max()
for name, mk in (("lightgbm", F.make_lgbm), ("xgboost", F.make_xgb)):
    out["atraso_de_rotulo"][name] = {}
    for hours in (0, 6, 12, 24):
        d = tr.copy()
        d.loc[d["Time"] > cut - hours * 3600, "Class"] = 0
        X, y = F.Xy(d)
        out["atraso_de_rotulo"][name][f"{hours}h"] = {"fraudes_conhecidas_no_treino": int(y.sum()), **F.metrics(yte, mk().fit(X, y).predict_proba(Xte)[:, 1])}

# 7) deriva: PSI de cada feature entre treino e teste; e treinar no dia 1 e testar no dia 2
ps = {f: F.psi(tr[f].to_numpy(), te[f].to_numpy()) for f in F.FEATURES}
top = sorted(ps.items(), key=lambda kv: -kv[1])[:5]
out["deriva"] = {"psi_maximo": top[0][1], "cinco_maiores": top, "features_com_psi_acima_de_0_1": sum(v > 0.1 for v in ps.values()), "features_com_psi_acima_de_0_25": sum(v > 0.25 for v in ps.values())}
d1, d2 = df[df.Time < 86400], df[df.Time >= 86400]
out["dia1_contra_dia2"] = {"fraudes_dia1": int(d1.Class.sum()), "fraudes_dia2": int(d2.Class.sum())}
for name, mk in (("lightgbm", F.make_lgbm), ("xgboost", F.make_xgb)):
    out["dia1_contra_dia2"][name] = F.metrics(d2.Class.to_numpy(), mk().fit(*F.Xy(d1)).predict_proba(F.Xy(d2)[0])[:, 1])

# 8) importância
imp = sorted(zip(F.FEATURES, lgbm.booster_.feature_importance("gain")), key=lambda kv: -kv[1])
tot = sum(v for _, v in imp)
out["importancia_ganho_pct"] = [(k, 100 * v / tot) for k, v in imp[:8]]
json.dump(out, open("qualidade.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(out, indent=1, ensure_ascii=False))
