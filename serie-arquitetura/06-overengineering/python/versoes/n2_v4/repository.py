import sqlite3

from interfaces import CouponRepository, UsageRepository


class InMemoryCouponRepository(CouponRepository):
    def __init__(self) -> None:
        self._data = {
            "BEMVINDO10": {"kind": "percent", "value": 10},
            "MENOS5": {"kind": "fixed", "value": 500},
            "BLACK20": {"kind": "percent_capped", "value": 20, "cap": 5000},
        }

    def find_by_code(self, code: str):
        return self._data.get(code)


class InMemoryUsageRepository(UsageRepository):
    def __init__(self) -> None:
        self._used: set[tuple[int, str]] = set()

    def was_used(self, customer_id: int, code: str) -> bool:
        return (customer_id, code) in self._used

    def mark_used(self, customer_id: int, code: str) -> None:
        self._used.add((customer_id, code))


class SqliteUsageRepository(UsageRepository):
    def __init__(self) -> None:
        self._db = sqlite3.connect(":memory:")
        self._db.execute("create table used (customer_id integer, code text, primary key (customer_id, code))")

    def was_used(self, customer_id: int, code: str) -> bool:
        return self._db.execute("select 1 from used where customer_id = ? and code = ?", (customer_id, code)).fetchone() is not None

    def mark_used(self, customer_id: int, code: str) -> None:
        self._db.execute("insert into used values (?, ?)", (customer_id, code))
