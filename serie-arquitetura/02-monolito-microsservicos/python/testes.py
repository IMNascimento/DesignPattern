import servicos as s

STOCK = {"A": 5}

# ---------- monólito: a transação desfaz tudo
m = s.Monolith(STOCK)
assert m.checkout(1, "A", 2, 1000) == "ok" and m.count("payments") == 1
try:
    m.checkout(2, "A", 99, 1000); raise SystemExit("deveria recusar")
except s.Refused:
    pass
assert m.count("payments") == 1 and m.count("reservations") == 1      # nada ficou pela metade

# ---------- serviços separados por HTTP
pay, inv = s.Payment(), s.Inventory(STOCK)
sp, hp = s.serve(pay)
si, hi = s.serve(inv)
P, I = s.Http(hp), s.Http(hi)

# caminho feliz
assert s.checkout_ingenuo(P, I, 1, "A", 2, 1000) == "ok" and pay.net(1) == 1000 and inv.stock["A"] == 3

# 1) o segundo serviço recusa depois de o primeiro já ter cobrado
try:
    s.checkout_ingenuo(P, I, 2, "A", 99, 500); raise SystemExit("deveria recusar")
except s.Refused:
    pass
assert pay.net(2) == 500 and inv.status(2) == "none"                   # cobrado e sem pedido: inconsistência

# 2) a saga estorna
comp = []
assert s.checkout_com_compensacao(P, I, 3, "A", 99, 700, comp) == "refused"
assert pay.net(3) == 0 and comp == []

# 3) a compensação também falha: o estorno fica pendente
pay.fault = None
class RefundDown(s.Http):
    def call(self, method, **kw):
        if method == "refund":
            raise s.Unavailable("refund down")
        return super().call(method, **kw)
comp = []
assert s.checkout_com_compensacao(RefundDown(hp), I, 4, "A", 99, 900, comp) == "pending"
assert pay.net(4) == 900 and comp == [("refund", 4)]                    # dinheiro retido até alguém reconciliar

# 4) o serviço cai DEPOIS de agir (resposta perdida): estado incerto
inv.fault = "crash_after"
before = inv.reserve_effects
try:
    I.call("reserve", order_id=5, sku="A", qty=1); raise SystemExit("deveria perder a resposta")
except s.Unavailable:
    pass
assert inv.reserve_effects == before + 1 and inv.status(5) == "reserved"  # aconteceu e o chamador não sabe

# 5) retry sem idempotência: baixa o estoque duas vezes
inv.fault = None
inv.stock["A"] = 10; inv.reserve_effects = 0
inv.fault = "crash_after"
try:
    s.reserve_com_retry(I, 6, "A", 1, tries=3)
except s.Unavailable:
    pass
assert inv.reserve_effects == 3 and inv.stock["A"] == 7                  # 3 baixas para 1 pedido

# 6) retry com chave de idempotência: um efeito só
inv.stock["A"] = 10; inv.reserve_effects = 0
try:
    s.reserve_com_retry(I, 7, "A", 1, key="reserve-7", tries=3)
except s.Unavailable:
    pass
assert inv.reserve_effects == 1 and inv.stock["A"] == 9

# 7) a saga resolve o estado incerto perguntando ao serviço (reconciliação)
inv.fault = "crash_after"; inv.fault_methods = {"reserve"}; inv.stock["A"] = 10
comp = []
assert s.checkout_com_compensacao(P, I, 8, "A", 1, 300, comp) == "ok" and pay.net(8) == 300 and comp == []

# 8) se nem a consulta responde, o caso vai para a fila de reconciliação
inv.fault_methods = None
comp = []
assert s.checkout_com_compensacao(P, I, 9, "A", 1, 300, comp) == "pending" and comp == [("unknown", 9)]

# 9) timeout: o serviço demora mais que o chamador espera, e o efeito acontece mesmo assim
inv.fault = "slow"; inv.stock["A"] = 10; inv.reserve_effects = 0
try:
    s.Http(hi, timeout=0.05).call("reserve", order_id=10, sku="A", qty=1); raise SystemExit("deveria estourar o timeout")
except s.Unavailable:
    pass
import time; time.sleep(0.4)
assert inv.reserve_effects == 1 and inv.status(10) == "reserved"           # o timeout não desfaz o efeito

# 10) serviço fora do ar (processo morto): conexão recusada
sp.shutdown(); sp.server_close()
try:
    s.Http(hp).call("charge", order_id=11, cents=1); raise SystemExit("deveria falhar")
except s.Unavailable:
    pass
print("OK")
