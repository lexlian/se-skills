export function lineTotal(quantity, unitPriceCents) {
  if (!Number.isInteger(quantity) || quantity <= 0) {
    throw new RangeError("quantity must be a positive integer");
  }
  if (!Number.isInteger(unitPriceCents) || unitPriceCents < 0) {
    throw new RangeError("unitPriceCents must be a non-negative integer");
  }
  const gross = quantity * unitPriceCents;
  return Math.round(quantity >= 10 ? gross * 0.9 : gross);
}
