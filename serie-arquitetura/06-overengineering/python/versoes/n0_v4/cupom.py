import sqlite3

_db = sqlite3.connect(":memory:")
_db.execute("create table used (customer_id integer, code text, primary key (customer_id, code))")


def _discount(total_cents, code):
    if code == "BEMVINDO10":
        return total_cents - total_cents * 10 // 100
    if code == "MENOS5":
        return max(0, total_cents - 500)
    if code == "BLACK20":
        return total_cents - min(total_cents * 20 // 100, 5000)
    return total_cents


def apply_coupon(total_cents, code, customer_id):
    if _db.execute("select 1 from used where customer_id = ? and code = ?", (customer_id, code)).fetchone():
        return total_cents
    result = _discount(total_cents, code)
    if result != total_cents:
        _db.execute("insert into used values (?, ?)", (customer_id, code))
    return result
