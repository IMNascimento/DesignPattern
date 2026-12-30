from factory import DiscountStrategyFactory
from repository import InMemoryCouponRepository, SqliteUsageRepository
from service import ApplyCouponRequest, DiscountService, EventBus

_service = DiscountService(InMemoryCouponRepository(), SqliteUsageRepository(), DiscountStrategyFactory(), EventBus())


def apply_coupon(total_cents, code, customer_id):
    return _service.execute(ApplyCouponRequest(total_cents, code, customer_id)).total_cents
