from abc import ABC, abstractmethod


class DiscountStrategy(ABC):
    @abstractmethod
    def apply(self, total_cents: int) -> int: ...


class UsageRepository(ABC):
    @abstractmethod
    def was_used(self, customer_id: int, code: str) -> bool: ...

    @abstractmethod
    def mark_used(self, customer_id: int, code: str) -> None: ...


class CouponRepository(ABC):
    @abstractmethod
    def find_by_code(self, code: str): ...
