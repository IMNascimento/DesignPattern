"""Medições do artigo 7. Rode: python3 medir.py  (gera resultados.json)"""
import gc, json, math, platform, timeit, tracemalloc

import eventos as e


def ns(fn, number, rounds=9):
    return min(timeit.timeit(fn, number=number) / number * 1e9 for _ in range(rounds))


def slope(xs, ys):
    lx, ly = [math.log(x) for x in xs], [math.log(y) for y in ys]
    mx, my = sum(lx) / len(lx), sum(ly) / len(ly)
    return sum((a - mx) * (b - my) for a, b in zip(lx, ly)) / sum((a - mx) ** 2 for a in lx)


def notify_cost():
    sizes = [1, 10, 100, 1000]
    out = {"observadores": sizes, "ingenuo_ns": [], "copia_ns": [], "fraco_ns": []}
    noop = lambda ev: None
    for n in sizes:
        a, b, c = e.Subject(), e.SafeSubject(), e.WeakSubject()
        keep = []
        for _ in range(n):
            a.attach(noop); b.attach(noop)
            l = e.Listener()
            l.on_event = noop  # método vazio no próprio objeto, para não crescer a lista
            keep.append(l)
        # observadores fracos precisam de métodos reais; usa uma classe sem acúmulo
        class Quiet:
            def on_event(self, ev):
                return None
        objs = [Quiet() for _ in range(n)]
        for o in objs:
            c.attach(o)
        number = max(200, 200_000 // n)
        out["ingenuo_ns"].append(ns(lambda: a.notify("x"), number, 7))
        out["copia_ns"].append(ns(lambda: b.notify("x"), number, 7))
        out["fraco_ns"].append(ns(lambda: c.notify("x"), number, 7))
    for key in ("ingenuo", "copia", "fraco"):
        out[f"ns_por_observador_{key}"] = out[f"{key}_ns"][-1] / sizes[-1]
        out[f"expoente_{key}"] = slope(sizes[1:], out[f"{key}_ns"][1:])
    return out


def lapsed_memory(n=20_000, payload=2_000):
    """Observadores criados, inscritos e esquecidos: quanta memória fica depois do gc."""
    res = {"observadores": n, "payload_bytes": payload}
    for name in ("forte", "fraco"):
        gc.collect()
        tracemalloc.start()
        subject = e.Subject() if name == "forte" else e.WeakSubject()
        for _ in range(n):
            l = e.Listener(payload)
            subject.attach(l.on_event) if name == "forte" else subject.attach(l)
            del l
        gc.collect()
        cur, _ = tracemalloc.get_traced_memory()
        res[f"{name}_MB"] = cur / 1e6
        if name == "fraco":
            subject.notify("x")          # um aviso limpa as referências mortas
            gc.collect()
            res["fraco_depois_de_notify_MB"] = tracemalloc.get_traced_memory()[0] / 1e6
        tracemalloc.stop()
        del subject
    return res


def mediator():
    out = {"participantes": [5, 10, 50, 100], "referencias_diretas": [], "referencias_mediador": []}
    for n in out["participantes"]:
        out["referencias_diretas"].append(e.count_references_direct(n))
        out["referencias_mediador"].append(e.count_references_mediated(n))
    # custo de enviar uma mensagem para 9 destinatários, com e sem mediador
    names = [f"u{i}" for i in range(10)]
    direct = [e.DirectUser(n) for n in names]
    e.connect_all(direct)
    room, users = e.ChatRoom(), [e.User(n) for n in names]
    for u in users:
        room.join(u)

    def clear():
        for d in direct: d.inbox.clear()
        for u in users: u.inbox.clear()

    def d_send():
        direct[0].say("oi"); direct[0].inbox.clear()
        for d in direct[1:]: d.inbox.clear()

    def m_send():
        users[0].say("oi")
        for u in users[1:]: u.inbox.clear()

    out["enviar_para_9_ns"] = {"direto": ns(d_send, 100_000), "mediador": ns(m_send, 100_000)}
    return out


if __name__ == "__main__":
    r = {"python": platform.python_version(), "so": platform.platform(),
         "notify": notify_cost(), "esquecidos": lapsed_memory(), "mediador": mediator()}
    json.dump(r, open("resultados.json", "w"), indent=2, ensure_ascii=False)
    print(json.dumps(r, indent=2, ensure_ascii=False))
