from carregar import carregar

CASOS_V1 = [(10000, "BEMVINDO10", 9000), (10000, "MENOS5", 9500), (300, "MENOS5", 0), (10000, "INEXISTENTE", 10000)]
for nome in ("n0_v1", "n1_v1", "n2_v1"):
    f = carregar(nome)
    for total, code, esperado in CASOS_V1:
        assert f(total, code) == esperado, (nome, total, code, f(total, code))

# v2: BLACK20 = 20% com teto de R$ 50,00
for nome in ("n0_v2", "n1_v2", "n2_v2"):
    f = carregar(nome)
    for total, code, esperado in CASOS_V1 + [(10000, "BLACK20", 8000), (100000, "BLACK20", 95000)]:
        assert f(total, code) == esperado, (nome, total, code, f(total, code))

# v3 e v4: uso único por cliente (v4 persiste os usos em SQLite)
for nome in ("n0_v3", "n1_v3", "n2_v3", "n0_v4", "n1_v4", "n2_v4"):
    f = carregar(nome)
    assert f(10000, "BEMVINDO10", 1) == 9000
    assert f(10000, "BEMVINDO10", 1) == 10000          # segunda vez, mesmo cliente: sem desconto
    assert f(10000, "BEMVINDO10", 2) == 9000           # outro cliente
    assert f(100000, "BLACK20", 3) == 95000
    assert f(10000, "INEXISTENTE", 1) == 10000
print("OK")
