import { formatMoney } from '../billing/format'

// Hardcodes the currency instead of reading CURRENCY from src/config.ts (APP-103).
export function exportRow(amountMinor: number): string {
  return formatMoney(amountMinor, 'USD')
}
