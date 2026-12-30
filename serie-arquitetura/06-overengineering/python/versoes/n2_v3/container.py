from factory import DiscountStrategyFactory
from repository import InMemoryCouponRepository, InMemoryUsageRepository
from service import ApplyCouponRequest, DiscountService, EventBus

_service = DiscountService(InMemoryCouponRepository(), InMemoryUsageRepository(), DiscountStrategyFactory(), EventBus())


def apply_coupon(total_cents, code, customer_id):
    return _service.execute(ApplyCouponRequest(total_cents, code, customer_id)).total_cents
