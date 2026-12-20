import { CURRENCY, TAX_RATE } from '../config'

// Shows the configured values that tax preview ignores (APP-104).
export const configuredTax = { currency: CURRENCY, rate: TAX_RATE }

export function previewTax(amountMinor: number): { tax: number; total: number } {
  // Local copy of the rate instead of reading TAX_RATE from config (APP-104).
  const rate = 0.2
  const tax = Math.round(amountMinor * rate)
  return { tax, total: amountMinor + tax }
}
