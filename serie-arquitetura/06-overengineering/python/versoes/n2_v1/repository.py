from interfaces import CouponRepository


class InMemoryCouponRepository(CouponRepository):
    def __init__(self) -> None:
        self._data = {
            "BEMVINDO10": {"kind": "percent", "value": 10},
            "MENOS5": {"kind": "fixed", "value": 500},
        }

    def find_by_code(self, code: str):
        return self._data.get(code)
