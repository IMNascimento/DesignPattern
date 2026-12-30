def apply_coupon(total_cents, code):
    if code == "BEMVINDO10":
        return total_cents - total_cents * 10 // 100
    if code == "MENOS5":
        return max(0, total_cents - 500)
    if code == "BLACK20":
        return total_cents - min(total_cents * 20 // 100, 5000)
    return total_cents
