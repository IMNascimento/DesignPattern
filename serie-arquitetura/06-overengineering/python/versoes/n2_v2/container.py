from factory import DiscountStrategyFactory
from repository import InMemoryCouponRepository
from service import ApplyCouponRequest, DiscountService, EventBus

_service = DiscountService(InMemoryCouponRepository(), DiscountStrategyFactory(), EventBus())


def apply_coupon(total_cents, code):
    return _service.execute(ApplyCouponRequest(total_cents, code)).total_cents
