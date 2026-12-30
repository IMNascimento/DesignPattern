from interfaces import DiscountStrategy


class PercentDiscountStrategy(DiscountStrategy):
    def __init__(self, percent: int) -> None:
        self._percent = percent

    def apply(self, total_cents: int) -> int:
        return total_cents - total_cents * self._percent // 100


class CappedPercentDiscountStrategy(DiscountStrategy):
    def __init__(self, percent: int, cap_cents: int) -> None:
        self._percent = percent
        self._cap = cap_cents

    def apply(self, total_cents: int) -> int:
        return total_cents - min(total_cents * self._percent // 100, self._cap)


class FixedDiscountStrategy(DiscountStrategy):
    def __init__(self, amount_cents: int) -> None:
        self._amount = amount_cents

    def apply(self, total_cents: int) -> int:
        return max(0, total_cents - self._amount)


class NoDiscountStrategy(DiscountStrategy):
    def apply(self, total_cents: int) -> int:
        return total_cents
