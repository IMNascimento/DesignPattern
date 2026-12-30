from interfaces import DiscountStrategy
from strategies import FixedDiscountStrategy, NoDiscountStrategy, PercentDiscountStrategy


class DiscountStrategyFactory:
    def create(self, coupon) -> DiscountStrategy:
        if coupon is None:
            return NoDiscountStrategy()
        if coupon["kind"] == "percent":
            return PercentDiscountStrategy(coupon["value"])
        if coupon["kind"] == "fixed":
            return FixedDiscountStrategy(coupon["value"])
        raise ValueError(f"unknown coupon kind: {coupon['kind']}")
