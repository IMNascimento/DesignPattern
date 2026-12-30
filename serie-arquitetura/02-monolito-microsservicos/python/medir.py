"""Medições do artigo 2 (arquitetura). Rode: python3 medir.py  (gera resultados.json)"""
import json, platform, random, time, timeit

import servicos as s


def us(fn, number, rounds=5):
    return min(timeit.timeit(fn, number=number) / number * 1e6 for _ in range(rounds))


def custo_da_chamada():
    inv = s.Inventory({"A": 10**9})
    inv.reserve(0, "A", 1)
    srv, host = s.serve(inv)
    ka, nokeep = s.Http(host, timeout=2), s.Http(host, timeout=2, keepalive=False)
    local = s.Local(inv)
    chain_local = [s.Local(s.Inventory({"A": 10**9})) for _ in range(3)]
    srvs = [s.serve(s.Inventory({"A": 10**9})) for _ in range(3)]
    chain_http = [s.Http(h, timeout=2) for _, h in srvs]
    out = {
        "metodo_em_processo_us": us(lambda: inv.status(0), 200_000),
        "json_ida_e_volta_us": us(lambda: json_rt(), 50_000),
        "http_keepalive_us": us(lambda: ka.call("status", order_id=0), 2000),
        "http_conexao_nova_us": us(lambda: nokeep.call("status", order_id=0), 500),
        "cadeia_3_em_processo_us": us(lambda: [c.call("status", order_id=0) for c in chain_local], 100_000),
        "cadeia_3_http_us": us(lambda: [c.call("status", order_id=0) for c in chain_http], 800),
    }
    srv.shutdown()
    for sv, _ in srvs:
        sv.shutdown()
    return out


def json_rt():
    import json as j
    return j.loads(j.dumps({"order_id": 0, "sku": "A", "qty": 1}))


def tempo_ate_saber():
    """Quanto o chamador espera até saber que deu errado, por tipo de falha."""
    out = {}
    for fault in ("refuse", "crash_before", "crash_after", "slow"):
        inv = s.Inventory({"A": 100})
        inv.fault = fault
        srv, host = s.serve(inv, slow_seconds=0.5)
        c = s.Http(host, timeout=0.2)
        t0 = time.perf_counter()
        try:
            c.call("reserve", order_id=1, sku="A", qty=1)
        except (s.Refused, s.Unavailable):
            pass
        out[fault] = {"ms_ate_saber": (time.perf_counter() - t0) * 1000, "efeito_aconteceu": inv.reserve_effects == 1}
        time.sleep(0.6)
        out[fault]["efeito_depois_de_esperar"] = inv.reserve_effects == 1
        srv.shutdown()
    return out


def disponibilidade(n=200_000, p=0.01, seed=7):
    """Simulação (sem rede): cada chamada falha com probabilidade p; metade das falhas perde a resposta depois do efeito."""
    rnd = random.Random(seed)

    def call(effects, key=None, seen=None):
        if key is not None and key in seen:
            return True
        r = rnd.random()
        if r < p / 2:                       # cai antes de agir
            return False
        effects[0] += 1
        if key is not None:
            seen.add(key)
        return r >= p                       # entre p/2 e p: agiu e perdeu a resposta

    res = {}
    # monólito: um ponto de falha (o processo), com a mesma probabilidade p
    ok = sum(1 for _ in range(n) if rnd.random() >= p)
    res["monolito_sucesso"] = ok / n
    for label, tries, use_key in (("3_servicos_sem_retry", 1, False), ("3_servicos_retry_sem_chave", 3, False), ("3_servicos_retry_com_chave", 3, True)):
        success, extra_effects = 0, 0
        for i in range(n):
            all_ok = True
            for svc in range(3):
                effects, seen = [0], set()
                good = False
                for _ in range(tries):
                    if call(effects, key=(f"k{svc}" if use_key else None), seen=seen):
                        good = True
                        break
                extra_effects += max(0, effects[0] - 1)
                if not good:
                    all_ok = False
                    break
            success += all_ok
        res[label] = {"sucesso": success / n, "efeitos_duplicados_por_mil_pedidos": extra_effects / n * 1000}
    return res


def amplificacao_de_retry():
    """Três camadas, cada uma com 3 tentativas, falando com um serviço morto no fundo."""
    calls = [0]

    def leaf():
        calls[0] += 1
        raise s.Unavailable("down")

    def layer(inner, tries=3):
        def f():
            for _ in range(tries):
                try:
                    return inner()
                except s.Unavailable:
                    pass
            raise s.Unavailable("layer")
        return f

    top = layer(layer(layer(leaf)))
    try:
        top()
    except s.Unavailable:
        pass
    return {"chamadas_ao_servico_morto_por_requisicao": calls[0]}


R = {"ambiente": {"python": platform.python_version(), "so": platform.platform()},
     "chamada": custo_da_chamada(), "tempo_ate_saber": tempo_ate_saber(),
     "disponibilidade_p1pct": disponibilidade(), "amplificacao": amplificacao_de_retry()}
json.dump(R, open("resultados.json", "w"), indent=1, ensure_ascii=False)
print(json.dumps(R, indent=1, ensure_ascii=False))
