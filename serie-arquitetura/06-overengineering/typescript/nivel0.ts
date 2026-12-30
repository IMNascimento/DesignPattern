export function applyCoupon(totalCents: number, code: string): number {
  if (code === "BEMVINDO10") return totalCents - Math.floor((totalCents * 10) / 100);
  if (code === "MENOS5") return Math.max(0, totalCents - 500);
  if (code === "BLACK20") return totalCents - Math.min(Math.floor((totalCents * 20) / 100), 5000);
  return totalCents;
}
