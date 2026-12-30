from dataclasses import dataclass

from factory import DiscountStrategyFactory
from interfaces import CouponRepository, UsageRepository


@dataclass(frozen=True)
class ApplyCouponRequest:
    total_cents: int
    code: str
    customer_id: int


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
    def __init__(self, repository: CouponRepository, usages: UsageRepository, factory: DiscountStrategyFactory, bus: EventBus) -> None:
        self._repository = repository
        self._usages = usages
        self._factory = factory
        self._bus = bus

    def execute(self, request: ApplyCouponRequest) -> ApplyCouponResponse:
        coupon = self._repository.find_by_code(request.code)
        if coupon is not None and self._usages.was_used(request.customer_id, request.code):
            coupon = None
        strategy = self._factory.create(coupon)
        result = strategy.apply(request.total_cents)
        if coupon is not None:
            self._usages.mark_used(request.customer_id, request.code)
        self._bus.publish(("CouponApplied", request.code, result))
        return ApplyCouponResponse(result)
