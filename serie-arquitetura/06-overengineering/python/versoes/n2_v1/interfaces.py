from abc import ABC, abstractmethod


class DiscountStrategy(ABC):
    @abstractmethod
    def apply(self, total_cents: int) -> int: ...


class CouponRepository(ABC):
    @abstractmethod
    def find_by_code(self, code: str): ...
