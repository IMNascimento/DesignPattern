from dataclasses import dataclass


@dataclass(frozen=True)
class Coupon:
    kind: str
    value: int


COUPONS = {"BEMVINDO10": Coupon("percent", 10), "MENOS5": Coupon("fixed", 500)}
KINDS = {
    "percent": lambda total, c: total - total * c.value // 100,
    "fixed": lambda total, c: max(0, total - c.value),
}


def apply_coupon(total_cents, code):
    c = COUPONS.get(code)
    return total_cents if c is None else KINDS[c.kind](total_cents, c)
