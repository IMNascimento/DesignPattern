import json
import eventos as e

# ---------- 1. escrita dupla perde ou inventa eventos
db, br = e.new_db(), e.Broker()
try:
    e.place_dual_write(db, br, 1, crash_between=True)
except e.Crash:
    pass
assert db.execute("select count(*) from orders").fetchone()[0] == 1 and br.published == 0     # pedido sem evento

db, br = e.new_db(), e.Broker()
try:
    e.place_publish_first(db, br, 1, crash_between=True)
except e.Crash:
    pass
assert db.execute("select count(*) from orders").fetchone()[0] == 0 and br.published == 1     # evento sem pedido

# ---------- 2. outbox: pedido e evento são atômicos
db, br = e.new_db(), e.Broker()
e.place_outbox(db, 1)
assert db.execute("select count(*) from outbox").fetchone()[0] == 1 and br.published == 0
assert e.relay(db, br) == 1 and br.published == 1
assert e.relay(db, br) == 0                                                                    # nada novo
try:                                                                                           # pedido duplicado desfaz o outbox também
    e.place_outbox(db, 1)
except Exception:
    pass
assert db.execute("select count(*) from outbox").fetchone()[0] == 1

# ---------- 3. cair entre publicar e marcar: publica de novo (ao menos uma vez)
db, br = e.new_db(), e.Broker()
e.place_outbox(db, 7)
try:
    e.relay(db, br, crash_after_publish=True)
except e.Crash:
    pass
e.relay(db, br)
assert br.published == 2                                                                       # o mesmo evento duas vezes

# ---------- 4. consumidor sem idempotência: dois e-mails; com idempotência: um
for dedup, esperado in ((False, 2), (True, 1)):
    h = lambda d, ev, dedup=dedup: e.handle_email(d, ev, dedup)
    db2, br2 = e.new_db(), e.Broker()
    e.place_outbox(db2, 7)
    try:
        e.relay(db2, br2, crash_after_publish=True)
    except e.Crash:
        pass
    e.relay(db2, br2)
    while e.consume(db2, br2, h):
        pass
    assert e.emails_for(db2, 7) == esperado, (dedup, e.emails_for(db2, 7))

# ---------- 5. consumidor cai antes do ack: reentrega
db, br = e.new_db(), e.Broker()
e.place_outbox(db, 9); e.relay(db, br)
h = lambda d, ev: e.handle_email(d, ev, True)
try:
    e.consume(db, br, h, crash_before_ack=True)
except e.Crash:
    pass
assert br.redeliver_unacked() == 1
e.consume(db, br, h)
assert e.emails_for(db, 9) == 1                                                                 # reentregue e sem duplicar o efeito

# ---------- 6. mensagem venenosa: DLQ depois de 3 tentativas
br = e.Broker(max_attempts=3)
br.publish({"order_id": 1, "event_id": "x"})
def boom(d, ev): raise ValueError("bad payload")
n = 0
while e.consume(db, br, boom):
    n += 1
assert n == 3 and len(br.dlq) == 1 and not br.queue

# ---------- 7. fora de ordem
events = [{"order_id": 1, "version": 2, "status": "cancelled"}, {"order_id": 1, "version": 1, "status": "placed"}]
naive, safe = e.StatusProjection(False), e.StatusProjection(True)
for ev in events:
    naive.apply(ev); safe.apply(ev)
assert naive.status[1] == "placed"        # errado: o cancelamento foi sobrescrito por um evento velho
assert safe.status[1] == "cancelled"
print("OK")
