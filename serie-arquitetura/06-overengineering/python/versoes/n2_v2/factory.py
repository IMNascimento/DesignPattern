from interfaces import DiscountStrategy
from strategies import CappedPercentDiscountStrategy, FixedDiscountStrategy, NoDiscountStrategy, PercentDiscountStrategy


class DiscountStrategyFactory:
    def create(self, coupon) -> DiscountStrategy:
        if coupon is None:
            return NoDiscountStrategy()
        if coupon["kind"] == "percent":
            return PercentDiscountStrategy(coupon["value"])
        if coupon["kind"] == "percent_capped":
            return CappedPercentDiscountStrategy(coupon["value"], coupon["cap"])
        if coupon["kind"] == "fixed":
            return FixedDiscountStrategy(coupon["value"])
        raise ValueError(f"unknown coupon kind: {coupon['kind']}")
