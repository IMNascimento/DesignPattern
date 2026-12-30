from dataclasses import dataclass

from factory import DiscountStrategyFactory
from interfaces import CouponRepository


@dataclass(frozen=True)
class ApplyCouponRequest:
    total_cents: int
    code: str


@dataclass(frozen=True)
class ApplyCouponResponse:
    total_cents: int


class EventBus:
    def __init__(self) -> None:
        self._subscribers = []

    def publish(self, event) -> None:
        for s in self._subscribers:
            s(event)


class DiscountService:
    def __init__(self, repository: CouponRepository, factory: DiscountStrategyFactory, bus: EventBus) -> None:
        self._repository = repository
        self._factory = factory
        self._bus = bus

    def execute(self, request: ApplyCouponRequest) -> ApplyCouponResponse:
        coupon = self._repository.find_by_code(request.code)
        strategy = self._factory.create(coupon)
        result = strategy.apply(request.total_cents)
        self._bus.publish(("CouponApplied", request.code, result))
        return ApplyCouponResponse(result)
