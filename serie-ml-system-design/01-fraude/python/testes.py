import numpy as np
import fraude as F

df = F.load()
assert df.shape == (284807, 31) and int(df.Class.sum()) == 492 and df.Time.is_monotonic_increasing
tr, va, te = F.time_split(df)
assert tr.Time.max() <= va.Time.min() and va.Time.max() <= te.Time.min()          # sem vazamento do futuro
assert len(tr) + len(va) + len(te) == len(df)

# métricas em um caso conhecido
y = np.array([0, 0, 1, 1]); s = np.array([0.1, 0.4, 0.35, 0.8])
assert abs(F.metrics(y, s)["roc_auc"] - 0.75) < 1e-9
assert F.recall_at_precision(np.array([1, 1, 0, 0]), np.array([0.9, 0.8, 0.7, 0.1]), 0.9) == 1.0

# custo: com 3 transações, 1 fraude de 100 e revisão de 1 por transação
y = np.array([0, 1, 0]); amount = np.array([10.0, 100.0, 20.0]); score = np.array([0.1, 0.9, 0.2])
r = F.best_threshold(y, score, amount, review_cost=1.0)
assert r["custo_sem_modelo"] == 100.0 and r["custo_com_modelo"] == 1.0 and r["sinalizadas"] == 1 and r["custo_revisando_tudo"] == 3.0
r2 = F.best_threshold(y, score, amount, review_cost=500.0)                         # revisar custa mais que a fraude: melhor não sinalizar
assert r2["custo_com_modelo"] == 100.0 and r2["sinalizadas"] == 0

# PSI: mesma distribuição dá ~0; deslocada dá grande
rnd = np.random.default_rng(0); a = rnd.normal(size=20000)
assert F.psi(a, rnd.normal(size=20000)) < 0.02 and F.psi(a, rnd.normal(loc=1.0, size=20000)) > 0.25

# modelos treinam e ordenam melhor que o acaso
Xt, yt = F.Xy(tr); Xe, ye = F.Xy(te)
m = F.make_lgbm(n_estimators=100).fit(Xt, yt)
assert F.metrics(ye, m.predict_proba(Xe)[:, 1])["pr_auc"] > 0.5
print("OK")

# dimensionamento: 1.000 tx/s, pico 2x, servidor que aguenta 500 tx/s a 70%: ceil(2000/350)+1 = 7
import dimensionar as D
assert D.servidores(1000, 2, 500, 0.7) == 7 and D.servidores(1000, 1, 500, 1.0) == 3 and D.servidores(0, 1, 500, 0.7) == 1
print("OK dimensionamento")
