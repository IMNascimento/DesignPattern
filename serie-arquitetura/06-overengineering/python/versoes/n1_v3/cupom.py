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
_used = set()


def apply_coupon(total_cents, code, customer_id):
    c = COUPONS.get(code)
    if c is None or (customer_id, code) in _used:
        return total_cents
    _used.add((customer_id, code))
    return KINDS[c.kind](total_cents, c)
