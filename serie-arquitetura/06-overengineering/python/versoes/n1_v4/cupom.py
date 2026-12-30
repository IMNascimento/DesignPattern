import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Coupon:
    kind: str
    value: int
    cap: int = 0


COUPONS = {"BEMVINDO10": Coupon("percent", 10), "MENOS5": Coupon("fixed", 500), "BLACK20": Coupon("percent_capped", 20, 5000)}
KINDS = {
    "percent": lambda total, c: total - total * c.value // 100,
    "fixed": lambda total, c: max(0, total - c.value),
    "percent_capped": lambda total, c: total - min(total * c.value // 100, c.cap),
}
_db = sqlite3.connect(":memory:")
_db.execute("create table used (customer_id integer, code text, primary key (customer_id, code))")


def apply_coupon(total_cents, code, customer_id):
    c = COUPONS.get(code)
    if c is None or _db.execute("select 1 from used where customer_id = ? and code = ?", (customer_id, code)).fetchone():
        return total_cents
    _db.execute("insert into used values (?, ?)", (customer_id, code))
    return KINDS[c.kind](total_cents, c)
