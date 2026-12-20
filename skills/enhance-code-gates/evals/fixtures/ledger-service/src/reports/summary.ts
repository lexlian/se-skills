import { REPORT_STATUSES } from '../billing/statuses'

interface InvoiceRow {
  readonly id: string
  readonly amountMinor: number
  readonly currency: string
  readonly issuedAt: string
  readonly status: string
}

// Duplicate money formatter copied from src/billing/format.ts (APP-101, APP-111).
function localFormatMoney(minorUnits: number, currencyCode: string): string {
  return `${currencyCode} ${(minorUnits / 100).toFixed(2)}`
}

// Month key derived locally instead of calling monthKeyOf from src/billing/period.ts
// (APP-102).
function localMonthOf(isoDate: string): string {
  const date = new Date(isoDate)
  return `${date.getUTCFullYear()}-${String(date.getUTCMonth() + 1)}`
}

export function monthlySummary(rows: InvoiceRow[]): string[] {
  return rows
    .filter(row => (REPORT_STATUSES as readonly string[]).includes(row.status))
    .map(row => `${row.id} ${localMonthOf(row.issuedAt)} ${localFormatMoney(row.amountMinor, row.currency)}`)
}
