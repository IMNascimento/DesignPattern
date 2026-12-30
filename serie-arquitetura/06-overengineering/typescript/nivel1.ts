interface Coupon { kind: "percent" | "fixed" | "percent_capped"; value: number; cap?: number }

const COUPONS = new Map<string, Coupon>([
  ["BEMVINDO10", { kind: "percent", value: 10 }],
  ["MENOS5", { kind: "fixed", value: 500 }],
  ["BLACK20", { kind: "percent_capped", value: 20, cap: 5000 }],
]);

const KINDS: Record<Coupon["kind"], (total: number, c: Coupon) => number> = {
  percent: (t, c) => t - Math.floor((t * c.value) / 100),
  fixed: (t, c) => Math.max(0, t - c.value),
  percent_capped: (t, c) => t - Math.min(Math.floor((t * c.value) / 100), c.cap ?? 0),
};

export function applyCoupon(totalCents: number, code: string): number {
  const c = COUPONS.get(code);
  return c ? KINDS[c.kind](totalCents, c) : totalCents;
}
